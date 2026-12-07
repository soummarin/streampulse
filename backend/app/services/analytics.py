"""Read-side query services. All SQL is built with SQLAlchemy expressions (bound parameters)."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import Select, case, distinct, func, select
from sqlalchemy.orm import Session

from ..deps import DateRange
from ..models import AggMinuteFact as A
from ..models import Customer, InvalidEvent, Order, Payment, ProcessedEvent
from ..timeutil import as_utc, floor_bucket, resolve_granularity


def _f(v) -> float:
    return float(v or 0)


def _agg_in_range(stmt: Select, r: DateRange) -> Select:
    return stmt.where(A.window_start >= floor_bucket(r.start, "minute"), A.window_start < r.end)


def overview(db: Session, r: DateRange) -> dict:
    row = db.execute(_agg_in_range(select(
        func.coalesce(func.sum(A.revenue), 0), func.coalesce(func.sum(A.paid_revenue), 0),
        func.coalesce(func.sum(A.orders), 0), func.coalesce(func.sum(A.payments_total), 0),
        func.coalesce(func.sum(A.payments_success), 0)), r)).one()
    revenue, paid, orders, pay_total, pay_ok = _f(row[0]), _f(row[1]), int(row[2]), int(row[3]), int(row[4])
    active = db.scalar(select(func.count(distinct(ProcessedEvent.customer_id))).where(
        ProcessedEvent.event_ts >= r.start, ProcessedEvent.event_ts < r.end)) or 0
    return {
        "range": {"start": r.start, "end": r.end},
        "total_revenue": revenue, "paid_revenue": paid, "total_orders": orders,
        "average_order_value": round(revenue / orders, 2) if orders else 0.0,
        "active_customers": int(active),
        "payment_success_rate": round(pay_ok / pay_total, 4) if pay_total else None,
        "recent_transactions": list_orders(db, r, page=1, page_size=10)["items"],
    }


def revenue_series(db: Session, r: DateRange, granularity: str) -> dict:
    g = resolve_granularity(granularity, r.start, r.end)
    rows = db.execute(_agg_in_range(select(
        A.window_start, func.sum(A.revenue), func.sum(A.paid_revenue), func.sum(A.orders)), r)
        .group_by(A.window_start)).all()
    buckets: dict[datetime, list[float]] = defaultdict(lambda: [0.0, 0.0, 0])
    for ws, rev, paid, n in rows:
        b = buckets[floor_bucket(ws, g)]
        b[0] += _f(rev); b[1] += _f(paid); b[2] += int(n or 0)  # noqa: E702
    points = [{"bucket": k, "revenue": round(v[0], 2), "paid_revenue": round(v[1], 2), "orders": v[2]}
              for k, v in sorted(buckets.items())]
    return {"granularity": g, "points": points}


def list_orders(db: Session, r: DateRange, page: int, page_size: int,
                status: str | None = None, country: str | None = None) -> dict:
    conds = [Order.created_at >= r.start, Order.created_at < r.end]
    if status:
        conds.append(Order.status == status)
    if country:
        conds.append(Order.country == country.upper())
    total = db.scalar(select(func.count()).select_from(Order).where(*conds)) or 0
    rows = db.scalars(select(Order).where(*conds).order_by(Order.created_at.desc(), Order.order_id)
                      .offset((page - 1) * page_size).limit(page_size)).all()
    items = [{"order_id": o.order_id, "customer_id": o.customer_id, "total_amount": _f(o.total_amount),
              "status": o.status, "country": o.country, "created_at": as_utc(o.created_at)} for o in rows]
    return {"items": items, "total": int(total), "page": page, "page_size": page_size}


def top_products(db: Session, r: DateRange, limit: int, metric: str, category: str | None) -> dict:
    sort_col = {"revenue": func.sum(A.revenue), "units": func.sum(A.units),
                "views": func.sum(A.views)}[metric]
    stmt = _agg_in_range(select(A.product_id, A.category, func.sum(A.units), func.sum(A.revenue),
                                func.sum(A.views), func.sum(A.orders)), r).where(A.product_id != "n/a")
    if category:
        stmt = stmt.where(A.category == category)
    rows = db.execute(stmt.group_by(A.product_id, A.category).order_by(sort_col.desc(), A.product_id)
                      .limit(limit)).all()
    return {"items": [{"product_id": p, "category": c, "units": int(u or 0), "revenue": _f(rev),
                       "views": int(v or 0),
                       "conversion_rate": round(int(o or 0) / int(v), 4) if v else None}
                      for p, c, u, rev, v, o in rows]}


def categories(db: Session, r: DateRange) -> dict:
    rows = db.execute(_agg_in_range(select(A.category, func.sum(A.orders), func.sum(A.units),
                                           func.sum(A.revenue)), r)
                      .where(A.category != "unknown").group_by(A.category)
                      .order_by(func.sum(A.revenue).desc())).all()
    total = sum(_f(x[3]) for x in rows)
    return {"items": [{"category": c, "orders": int(o or 0), "units": int(u or 0), "revenue": _f(rev),
                       "share": round(_f(rev) / total, 4) if total else 0.0} for c, o, u, rev in rows]}


def countries(db: Session, r: DateRange) -> dict:
    rows = db.execute(_agg_in_range(select(A.country, func.sum(A.orders), func.sum(A.revenue)), r)
                      .where(A.country != "XX").group_by(A.country)
                      .order_by(func.sum(A.revenue).desc())).all()
    total = sum(_f(x[2]) for x in rows)
    return {"items": [{"country": c, "orders": int(o or 0), "revenue": _f(rev),
                       "share": round(_f(rev) / total, 4) if total else 0.0} for c, o, rev in rows]}


def payments(db: Session, r: DateRange, granularity: str) -> dict:
    row = db.execute(select(
        func.count(), func.coalesce(func.sum(case((Payment.status == "success", 1), else_=0)), 0),
        func.coalesce(func.sum(case((Payment.status == "failed", 1), else_=0)), 0),
        func.coalesce(func.sum(case((Payment.status == "pending", 1), else_=0)), 0),
        func.coalesce(func.sum(case((Payment.status == "success", Payment.amount), else_=0)), 0),
    ).where(Payment.processed_at >= r.start, Payment.processed_at < r.end)).one()
    total, ok, failed, pending = (int(x) for x in row[:4])
    g = resolve_granularity(granularity, r.start, r.end)
    series_rows = db.execute(_agg_in_range(select(A.window_start, func.sum(A.payments_total),
                                                  func.sum(A.payments_success)), r)
                             .group_by(A.window_start)).all()
    buckets: dict[datetime, list[int]] = defaultdict(lambda: [0, 0])
    for ws, t, s in series_rows:
        b = buckets[floor_bucket(ws, g)]
        b[0] += int(t or 0); b[1] += int(s or 0)  # noqa: E702
    return {"summary": {"total": total, "success": ok, "failed": failed, "pending": pending,
                        "success_rate": round(ok / total, 4) if total else None,
                        "paid_amount": _f(row[4])},
            "series": [{"bucket": k, "total": v[0], "success": v[1]} for k, v in sorted(buckets.items())]}


def customers(db: Session, r: DateRange, granularity: str, top: int = 10) -> dict:
    g = resolve_granularity(granularity, r.start, r.end)
    first = select(Order.customer_id.label("cid"), func.min(Order.created_at).label("first_at")
                   ).group_by(Order.customer_id).subquery()
    rows = db.execute(select(Order.customer_id, Order.created_at, first.c.first_at)
                      .join(first, first.c.cid == Order.customer_id)
                      .where(Order.created_at >= r.start, Order.created_at < r.end)).all()
    buyers: dict[datetime, set[str]] = defaultdict(set)
    new: dict[datetime, set[str]] = defaultdict(set)
    all_buyers: set[str] = set()
    all_new: set[str] = set()
    for cid, created, first_at in rows:
        b = floor_bucket(created, g)
        buyers[b].add(cid)
        all_buyers.add(cid)
        if floor_bucket(first_at, g) == b:
            new[b].add(cid)
        if r.start <= as_utc(first_at) < r.end:
            all_new.add(cid)
    act = defaultdict(lambda: [0, 0])
    for ws, a, v in db.execute(_agg_in_range(select(A.window_start, func.sum(A.activities),
                                                    func.sum(A.views)), r).group_by(A.window_start)).all():
        x = act[floor_bucket(ws, g)]
        x[0] += int(a or 0); x[1] += int(v or 0)  # noqa: E702
    keys = sorted(set(buyers) | set(act))
    series = [{"bucket": k, "buyers": len(buyers[k]), "new": len(new[k]),
               "returning": len(buyers[k]) - len(new[k]), "activities": act[k][0], "views": act[k][1]}
              for k in keys]
    active = db.scalar(select(func.count(distinct(ProcessedEvent.customer_id))).where(
        ProcessedEvent.event_ts >= r.start, ProcessedEvent.event_ts < r.end)) or 0
    top_rows = db.execute(select(Order.customer_id, Customer.country, func.count(), func.sum(Order.total_amount))
                          .join(Customer, Customer.customer_id == Order.customer_id)
                          .where(Order.created_at >= r.start, Order.created_at < r.end)
                          .group_by(Order.customer_id, Customer.country)
                          .order_by(func.sum(Order.total_amount).desc(), Order.customer_id).limit(top)).all()
    return {"active_customers": int(active), "new_customers": len(all_new),
            "returning_customers": len(all_buyers) - len(all_new), "series": series,
            "top_customers": [{"customer_id": c, "country": co, "orders": int(n), "revenue": _f(t)}
                              for c, co, n, t in top_rows]}


def recent_events(db: Session, limit: int, event_type: str | None) -> dict:
    stmt = select(ProcessedEvent).order_by(ProcessedEvent.event_ts.desc(), ProcessedEvent.event_id).limit(limit)
    if event_type:
        stmt = stmt.where(ProcessedEvent.event_type == event_type)
    return {"items": [{"event_id": e.event_id, "event_type": e.event_type, "event_ts": as_utc(e.event_ts),
                       "customer_id": e.customer_id, "product_id": e.product_id, "order_id": e.order_id,
                       "total_amount": None if e.total_amount is None else _f(e.total_amount),
                       "payment_status": e.payment_status, "category": e.category, "country": e.country}
                      for e in db.scalars(stmt).all()]}


def stream_status(db: Session, now: datetime | None = None, window_minutes: int = 60) -> dict:
    now = as_utc(now) if now else datetime.now(timezone.utc)
    last = db.scalar(select(func.max(ProcessedEvent.processed_at)))
    last = as_utc(last) if last else None
    lag = (now - last).total_seconds() if last else None
    status = ("idle" if lag is None else "healthy" if lag <= 30 else "degraded" if lag <= 120 else "down")
    processed = db.scalar(select(func.count()).select_from(ProcessedEvent)) or 0
    invalid = db.scalar(select(func.count()).select_from(InvalidEvent)) or 0
    recent = db.scalar(select(func.count()).select_from(ProcessedEvent)
                       .where(ProcessedEvent.processed_at >= now - timedelta(seconds=60))) or 0
    since = floor_bucket(now - timedelta(minutes=window_minutes), "minute")
    ev = {floor_bucket(ws, "minute"): int(n or 0) for ws, n in db.execute(
        select(A.window_start, func.sum(A.events_total)).where(A.window_start >= since)
        .group_by(A.window_start)).all()}
    inv: dict[datetime, int] = defaultdict(int)
    for (ts,) in db.execute(select(InvalidEvent.received_at).where(InvalidEvent.received_at >= since)).all():
        inv[floor_bucket(ts, "minute")] += 1
    series = [{"bucket": k, "events": ev.get(k, 0), "invalid": inv.get(k, 0)}
              for k in sorted(set(ev) | set(inv))]
    return {"status": status, "last_event_at": last, "lag_seconds": lag, "processed_total": int(processed),
            "invalid_total": int(invalid), "events_per_second": round(recent / 60, 2), "series": series}
