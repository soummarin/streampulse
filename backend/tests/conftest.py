from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app import models as m  # noqa: E402
from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402

NOW = datetime.now(timezone.utc).replace(second=0, microsecond=0)


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    m.Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    seed(s)
    yield s
    s.close()


@pytest.fixture
def client(session):
    def _db():
        yield session
    app.dependency_overrides[get_db] = _db
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def seed(s):
    t0 = NOW - timedelta(minutes=30)
    for cid, c in (("C1", "US"), ("C2", "GB"), ("C3", "US")):
        s.add(m.Customer(customer_id=cid, country=c, first_seen_at=t0, last_seen_at=NOW))
    s.add(m.Product(product_id="P1", category="Books", unit_price=10, stock_level=5, updated_at=NOW))
    s.add(m.Product(product_id="P2", category="Toys", unit_price=30, stock_level=9, updated_at=NOW))
    orders = [("O1", "C1", "paid", 20, "US", 10, "P1"), ("O2", "C2", "payment_failed", 30, "GB", 8, "P2"),
              ("O3", "C1", "paid", 60, "US", 5, "P2"), ("O4", "C3", "created", 10, "US", 2, "P1")]
    for oid, cid, st, amt, ctry, mins_ago, pid in orders:
        ts = NOW - timedelta(minutes=mins_ago)
        s.add(m.Order(order_id=oid, customer_id=cid, status=st, total_amount=amt, country=ctry,
                      created_at=ts, updated_at=ts))
        s.add(m.OrderItem(order_id=oid, product_id=pid, quantity=1 if amt < 30 else 2, unit_price=amt,
                          line_total=amt))
        s.add(m.AggMinuteFact(window_start=ts.replace(second=0), product_id=pid,
                              category="Books" if pid == "P1" else "Toys", country=ctry, orders=1,
                              units=1, revenue=amt, views=10, payments_total=1,
                              payments_success=1 if st == "paid" else 0,
                              paid_revenue=amt if st == "paid" else 0, activities=2, events_total=20))
        s.add(m.ProcessedEvent(event_id=f"ev-{oid}", event_type="order_created", event_ts=ts,
                               customer_id=cid, product_id=pid, order_id=oid, total_amount=amt,
                               category="Books", country=ctry, processed_at=NOW))
    s.add(m.Payment(payment_id="pay1", order_id="O1", customer_id="C1", amount=20, status="success",
                    processed_at=NOW - timedelta(minutes=9)))
    s.add(m.Payment(payment_id="pay2", order_id="O2", customer_id="C2", amount=30, status="failed",
                    processed_at=NOW - timedelta(minutes=7)))
    s.add(m.InvalidEvent(id=1, source_topic="sp.orders", raw_payload="{", errors="malformed json",
                         received_at=NOW - timedelta(minutes=3)))
    s.commit()
