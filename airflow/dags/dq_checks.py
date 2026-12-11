"""Pure data-quality check definitions (kept separate so they are unit-testable)."""
from __future__ import annotations

# (name, SQL returning a single integer "violations" count, max allowed)
CHECKS: list[tuple[str, str, int]] = [
    ("no_negative_amounts",
     "SELECT COUNT(*) FROM orders WHERE total_amount < 0", 0),
    # Orders whose order_created event was invalid exist only as payment-created placeholders.
    # Some are expected (invalid-event simulation); alert when they exceed 5% of orders.
    ("placeholder_orders_pct_le_5",
     "SELECT CASE WHEN COUNT(*) = 0 THEN 0 ELSE (100.0 * COUNT(*) FILTER (WHERE NOT EXISTS "
     "(SELECT 1 FROM order_items i WHERE i.order_id = o.order_id)) / COUNT(*))::int END "
     "FROM orders o WHERE o.created_at < now() - interval '10 minutes'", 5),
    ("paid_orders_have_success_payment",
     "SELECT COUNT(*) FROM orders o WHERE o.status='paid' AND NOT EXISTS "
     "(SELECT 1 FROM payments p WHERE p.order_id=o.order_id AND p.status='success')", 0),
    ("order_total_matches_items",
     "SELECT COUNT(*) FROM orders o JOIN order_items i USING (order_id) "
     "WHERE ABS(o.total_amount - i.line_total) > 0.01", 0),
    ("processed_events_have_raw",
     "SELECT COUNT(*) FROM processed_events e LEFT JOIN raw_events r USING (event_id) "
     "WHERE r.event_id IS NULL", 0),
    ("invalid_ratio_last_hour_pct_le_10",
     "SELECT CASE WHEN v.n + i.n = 0 THEN 0 ELSE (100 * i.n / (v.n + i.n))::int END "
     "FROM (SELECT COUNT(*) n FROM processed_events WHERE processed_at > now() - interval '1 hour') v, "
     "(SELECT COUNT(*) n FROM invalid_events WHERE received_at > now() - interval '1 hour') i", 10),
]
FRESHNESS_SQL = "SELECT COALESCE(EXTRACT(EPOCH FROM now() - MAX(processed_at)), 1e9) FROM processed_events"
FRESHNESS_WARN_S, FRESHNESS_FAIL_S = 60, 300


def classify_freshness(lag_seconds: float) -> str:
    if lag_seconds <= FRESHNESS_WARN_S:
        return "ok"
    return "warn" if lag_seconds <= FRESHNESS_FAIL_S else "fail"
