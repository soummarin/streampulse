"""PostgreSQL sinks for micro-batches.  Plain psycopg2 so each batch is ONE transaction.

Idempotency: raw_events.event_id is the gate. Only events newly inserted there flow on to the
other tables, so replaying a batch after checkpoint recovery cannot double count anything.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from psycopg2.extras import execute_values

EVENT_COLS = ("event_id", "event_type", "event_ts", "customer_id", "product_id", "order_id",
              "quantity", "unit_price", "total_amount", "payment_status", "category", "country")


def _earliest(a: Any, b: Any) -> Any:
    return b if a is None or b < a else a


def _latest(a: Any, b: Any) -> Any:
    return b if a is None or b > a else a


def persist_events(conn: Any, events: Sequence[dict]) -> int:
    """Persist validated events. Returns the number of new (non-duplicate) events."""
    if not events:
        return 0
    with conn:  # commit on success, rollback on exception
        with conn.cursor() as cur:
            new_ids = {r[0] for r in execute_values(
                cur,
                "INSERT INTO raw_events (event_id, topic, payload) VALUES %s "
                "ON CONFLICT (event_id) DO NOTHING RETURNING event_id",
                [(e["event_id"], e["topic"], e["payload"]) for e in events],
                template="(%s, %s, %s::jsonb)", fetch=True)}
            fresh = sorted((e for e in events if e["event_id"] in new_ids),
                           key=lambda e: e["event_ts"])
            if not fresh:
                return 0
            _upsert_dimensions(cur, fresh)
            execute_values(
                cur,
                f"INSERT INTO processed_events ({', '.join(EVENT_COLS)}) VALUES %s "
                "ON CONFLICT (event_id) DO NOTHING",
                [tuple(e.get(c) for c in EVENT_COLS) for e in fresh])
            _upsert_orders_and_payments(cur, fresh)
            _apply_inventory(cur, fresh)
            return len(fresh)


def _upsert_dimensions(cur: Any, events: Iterable[dict]) -> None:
    customers: dict[str, dict] = {}
    products: dict[str, dict] = {}
    for e in events:
        if e.get("customer_id"):
            c = customers.setdefault(e["customer_id"], {"country": None, "first": None, "last": None})
            c["country"] = e.get("country") or c["country"]
            c["first"], c["last"] = _earliest(c["first"], e["event_ts"]), _latest(c["last"], e["event_ts"])
        if e.get("product_id"):
            p = products.setdefault(e["product_id"], {"category": None, "price": 0, "ts": None})
            p["category"] = e.get("category") or p["category"] or "unknown"
            if e.get("unit_price"):
                p["price"] = e["unit_price"]
            p["ts"] = _latest(p["ts"], e["event_ts"])
    if customers:
        execute_values(cur, """
            INSERT INTO customers (customer_id, country, first_seen_at, last_seen_at) VALUES %s
            ON CONFLICT (customer_id) DO UPDATE SET
              country = COALESCE(EXCLUDED.country, customers.country),
              first_seen_at = LEAST(customers.first_seen_at, EXCLUDED.first_seen_at),
              last_seen_at = GREATEST(customers.last_seen_at, EXCLUDED.last_seen_at)""",
            [(k, v["country"], v["first"], v["last"]) for k, v in customers.items()])
    if products:
        execute_values(cur, """
            INSERT INTO products (product_id, category, unit_price, updated_at) VALUES %s
            ON CONFLICT (product_id) DO UPDATE SET
              category = CASE WHEN EXCLUDED.category = 'unknown' THEN products.category
                              ELSE EXCLUDED.category END,
              unit_price = CASE WHEN EXCLUDED.unit_price > 0 THEN EXCLUDED.unit_price
                                ELSE products.unit_price END""",
            [(k, v["category"], v["price"], v["ts"]) for k, v in products.items()])


def _upsert_orders_and_payments(cur: Any, events: Sequence[dict]) -> None:
    orders = {e["order_id"]: e for e in events if e["event_type"] == "order_created"}
    if orders:
        execute_values(cur, """
            INSERT INTO orders (order_id, customer_id, total_amount, country, created_at) VALUES %s
            ON CONFLICT (order_id) DO UPDATE SET
              customer_id = EXCLUDED.customer_id, total_amount = EXCLUDED.total_amount,
              country = EXCLUDED.country, created_at = EXCLUDED.created_at, updated_at = now()""",
            [(o["order_id"], o["customer_id"], o["total_amount"], o["country"], o["event_ts"])
             for o in orders.values()])
        execute_values(cur, """
            INSERT INTO order_items (order_id, product_id, quantity, unit_price, line_total) VALUES %s
            ON CONFLICT (order_id, product_id) DO UPDATE SET
              quantity = EXCLUDED.quantity, unit_price = EXCLUDED.unit_price,
              line_total = EXCLUDED.line_total""",
            [(o["order_id"], o["product_id"], o["quantity"], o["unit_price"], o["total_amount"])
             for o in orders.values()])
    payments = [e for e in events if e["event_type"] == "payment_processed"]
    if not payments:
        return
    # A payment can overtake its order (different partitions): create a placeholder that the
    # order_created upsert above will complete when it arrives.
    placeholders = {p["order_id"]: p for p in payments if p["order_id"] not in orders}
    if placeholders:
        execute_values(cur, """
            INSERT INTO orders (order_id, customer_id, total_amount, country, created_at) VALUES %s
            ON CONFLICT (order_id) DO NOTHING""",
            [(p["order_id"], p["customer_id"], p["total_amount"], p.get("country"), p["event_ts"])
             for p in placeholders.values()])
    execute_values(cur, """
        INSERT INTO payments (payment_id, order_id, customer_id, amount, status, processed_at)
        VALUES %s ON CONFLICT (payment_id) DO NOTHING""",
        [(p["event_id"], p["order_id"], p["customer_id"], p["total_amount"],
          p["payment_status"], p["event_ts"]) for p in payments])
    final: dict[str, str] = {}  # latest decisive payment per order within this batch
    for p in payments:  # events are time-sorted
        if p["payment_status"] == "success":
            final[p["order_id"]] = "paid"
        elif p["payment_status"] == "failed":
            final.setdefault(p["order_id"], "payment_failed")
    if final:
        execute_values(cur, """
            UPDATE orders o SET status = v.status, updated_at = now()
            FROM (VALUES %s) AS v(order_id, status)
            WHERE o.order_id = v.order_id AND o.status <> 'paid'""", list(final.items()))


def _apply_inventory(cur: Any, events: Sequence[dict]) -> None:
    latest: dict[str, dict] = {}
    for e in events:
        if e["event_type"] == "inventory_update":
            latest[e["product_id"]] = e  # time-sorted: last one wins
    if latest:
        execute_values(cur, """
            UPDATE products p SET stock_level = v.stock::int, stock_updated_at = v.ts::timestamptz
            FROM (VALUES %s) AS v(product_id, stock, ts)
            WHERE p.product_id = v.product_id
              AND (p.stock_updated_at IS NULL OR p.stock_updated_at <= v.ts::timestamptz)""",
            [(k, e["quantity"], e["event_ts"]) for k, e in latest.items()])


AGG_COLS = ("window_start", "product_id", "category", "country", "orders", "units", "revenue",
            "views", "payments_total", "payments_success", "paid_revenue", "activities",
            "events_total")


def upsert_aggregates(conn: Any, rows: Sequence[tuple]) -> int:
    """Spark update-mode emits the full current value of changed windows -> overwrite."""
    if not rows:
        return 0
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in AGG_COLS[4:])
    with conn, conn.cursor() as cur:
        execute_values(
            cur,
            f"INSERT INTO agg_minute_facts ({', '.join(AGG_COLS)}) VALUES %s "
            f"ON CONFLICT (window_start, product_id, category, country) "
            f"DO UPDATE SET {updates}, updated_at = now()",
            list(rows))
    return len(rows)
