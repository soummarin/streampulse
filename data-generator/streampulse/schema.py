"""Single source of truth for event types, topics and validation rules.

Used by the generator, the DLQ consumer, and (field lists only) the Spark job.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

ORDER_CREATED = "order_created"
PAYMENT_PROCESSED = "payment_processed"
PRODUCT_VIEW = "product_view"
CUSTOMER_ACTIVITY = "customer_activity"
INVENTORY_UPDATE = "inventory_update"

EVENT_TYPES = (ORDER_CREATED, PAYMENT_PROCESSED, PRODUCT_VIEW, CUSTOMER_ACTIVITY, INVENTORY_UPDATE)

TOPIC_BY_EVENT = {
    ORDER_CREATED: "sp.orders",
    PAYMENT_PROCESSED: "sp.payments",
    PRODUCT_VIEW: "sp.product-views",
    CUSTOMER_ACTIVITY: "sp.customer-activity",
    INVENTORY_UPDATE: "sp.inventory",
}
DLQ_TOPIC = "sp.dead-letter"
EVENT_TOPICS = tuple(TOPIC_BY_EVENT.values())

PAYMENT_STATUSES = ("success", "failed", "pending")

_BASE = ("event_id", "event_type", "timestamp")
REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    ORDER_CREATED: _BASE + ("customer_id", "product_id", "order_id", "quantity", "unit_price",
                            "total_amount", "category", "country"),
    PAYMENT_PROCESSED: _BASE + ("customer_id", "product_id", "order_id", "total_amount",
                                "payment_status", "category", "country"),
    PRODUCT_VIEW: _BASE + ("customer_id", "product_id", "category", "country"),
    CUSTOMER_ACTIVITY: _BASE + ("customer_id", "country"),
    INVENTORY_UPDATE: _BASE + ("product_id", "category", "quantity", "unit_price"),
}
ALL_FIELDS = ("event_id", "event_type", "timestamp", "customer_id", "product_id", "order_id",
              "quantity", "unit_price", "total_amount", "payment_status", "category", "country")


def parse_timestamp(value: Any) -> datetime | None:
    """Parse an ISO-8601 string into an aware UTC datetime, or None if invalid."""
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_timestamp(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _is_number(v: Any) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool)


def validate_event(event: Any) -> list[str]:
    """Return a list of validation errors (empty list means valid)."""
    if not isinstance(event, dict):
        return ["payload is not a JSON object"]
    etype = event.get("event_type")
    if etype not in EVENT_TYPES:
        return [f"unknown event_type: {etype!r}"]
    errors = [f"missing field: {f}" for f in REQUIRED_FIELDS[etype] if event.get(f) is None]
    if errors:
        return errors
    if parse_timestamp(event["timestamp"]) is None:
        errors.append("timestamp is not ISO-8601")
    if "quantity" in event and event["quantity"] is not None:
        q = event["quantity"]
        if not isinstance(q, int) or isinstance(q, bool):
            errors.append("quantity must be an integer")
        elif etype == ORDER_CREATED and q <= 0:
            errors.append("quantity must be > 0")
        elif etype == INVENTORY_UPDATE and q < 0:
            errors.append("stock quantity must be >= 0")
    for f in ("unit_price", "total_amount"):
        v = event.get(f)
        if v is not None and (not _is_number(v) or v < 0):
            errors.append(f"{f} must be a non-negative number")
    if event.get("unit_price") == 0 and etype == ORDER_CREATED:
        errors.append("unit_price must be > 0")
    if etype == ORDER_CREATED and not errors:
        if abs(event["quantity"] * event["unit_price"] - event["total_amount"]) > 0.011:
            errors.append("total_amount != quantity * unit_price")
    ps = event.get("payment_status")
    if ps is not None and ps not in PAYMENT_STATUSES:
        errors.append(f"invalid payment_status: {ps!r}")
    c = event.get("country")
    if c is not None and not (isinstance(c, str) and len(c) == 2 and c.isalpha()):
        errors.append("country must be a 2-letter code")
    return errors
