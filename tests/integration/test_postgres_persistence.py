"""Needs a migrated Postgres: TEST_DATABASE_DSN='host=... dbname=... user=... password=...'"""
import os
from datetime import datetime, timezone

import pytest

psycopg2 = pytest.importorskip("psycopg2")
DSN = os.environ.get("TEST_DATABASE_DSN")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not DSN, reason="TEST_DATABASE_DSN not set")]

from spark.streaming.sinks import persist_events, upsert_aggregates  # noqa: E402


@pytest.fixture
def conn():
    c = psycopg2.connect(DSN)
    yield c
    with c, c.cursor() as cur:
        cur.execute("TRUNCATE payments, order_items, orders, processed_events, raw_events, "
                    "agg_minute_facts, products, customers CASCADE")
    c.close()


def ev(eid, etype, **kw):
    base = dict(event_id=eid, event_type=etype, event_ts=datetime(2025, 1, 1, 10, 0, tzinfo=timezone.utc),
                customer_id="C1", product_id="P1", order_id="O1", quantity=None, unit_price=None,
                total_amount=None, payment_status=None, category="Books", country="US",
                topic="sp.test", payload="{}")
    return {**base, **kw}


ORDER = dict(quantity=2, unit_price=10.0, total_amount=20.0)


def test_order_then_payment_and_idempotent_replay(conn):
    batch = [ev("e1", "order_created", **ORDER), ev("e2", "payment_processed", total_amount=20.0,
                                                    payment_status="success")]
    assert persist_events(conn, batch) == 2
    assert persist_events(conn, batch) == 0  # replay after recovery: nothing double-counted
    with conn.cursor() as cur:
        cur.execute("SELECT status, total_amount FROM orders WHERE order_id='O1'")
        assert cur.fetchone() == ("paid", 20)
        cur.execute("SELECT count(*) FROM payments")
        assert cur.fetchone()[0] == 1


def test_payment_before_order_is_completed_later(conn):
    persist_events(conn, [ev("e2", "payment_processed", total_amount=20.0, payment_status="success")])
    persist_events(conn, [ev("e1", "order_created", **ORDER)])
    with conn.cursor() as cur:
        cur.execute("SELECT status FROM orders WHERE order_id='O1'")
        assert cur.fetchone()[0] == "paid"
        cur.execute("SELECT count(*) FROM order_items WHERE order_id='O1'")
        assert cur.fetchone()[0] == 1


def test_aggregate_upsert_overwrites(conn):
    w = datetime(2025, 1, 1, 10, 0, tzinfo=timezone.utc)
    upsert_aggregates(conn, [(w, "P1", "Books", "US", 1, 2, 20.0, 5, 1, 1, 20.0, 0, 7)])
    upsert_aggregates(conn, [(w, "P1", "Books", "US", 2, 4, 40.0, 6, 2, 2, 40.0, 0, 9)])
    with conn.cursor() as cur:
        cur.execute("SELECT orders, events_total FROM agg_minute_facts")
        assert cur.fetchall() == [(2, 9)]


def test_stock_update_survives_later_events_in_same_batch(conn):
    """Regression: a view event after an inventory event used to block the stock write."""
    t0 = datetime(2025, 1, 1, 10, 0, tzinfo=timezone.utc)
    t1 = datetime(2025, 1, 1, 10, 1, tzinfo=timezone.utc)
    persist_events(conn, [ev("e1", "inventory_update", quantity=42, unit_price=5.0, event_ts=t0),
                          ev("e2", "product_view", event_ts=t1)])
    with conn.cursor() as cur:
        cur.execute("SELECT stock_level FROM products WHERE product_id='P1'")
        assert cur.fetchone()[0] == 42
