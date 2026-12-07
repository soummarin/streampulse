"""Deterministic, configurable e-commerce event simulator (no external API needed)."""
from __future__ import annotations

import json
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from random import Random

from . import schema as S

CATEGORY_PRICE_RANGES = {
    "Electronics": (25.0, 900.0),
    "Fashion": (12.0, 180.0),
    "Home & Kitchen": (8.0, 250.0),
    "Beauty": (5.0, 90.0),
    "Sports": (10.0, 300.0),
    "Books": (6.0, 45.0),
    "Toys": (7.0, 120.0),
}
COUNTRIES = [("US", 30), ("IN", 10), ("GB", 12), ("DE", 10), ("FR", 8), ("BR", 7),
             ("CA", 7), ("ES", 5), ("AU", 5), ("JP", 6)]
EVENT_WEIGHTS = {S.PRODUCT_VIEW: 56, S.CUSTOMER_ACTIVITY: 14, S.ORDER_CREATED: 14,
                 S.PAYMENT_PROCESSED: 14, S.INVENTORY_UPDATE: 2}
PAYMENT_STATUS_WEIGHTS = [("success", 90), ("failed", 7), ("pending", 3)]

INVALID_KINDS = ("malformed_json", "missing_field", "negative_quantity", "bad_event_type",
                 "bad_total", "bad_country")


@dataclass(frozen=True)
class GeneratorConfig:
    seed: int = 42
    n_customers: int = 500
    n_products: int = 60
    invalid_rate: float = 0.02      # fraction of emitted messages that are deliberately broken
    late_rate: float = 0.05         # fraction of events with a back-dated event timestamp
    late_max_seconds: int = 240     # max lateness for late events


@dataclass(frozen=True)
class Message:
    """What gets published: a topic, a partition key and the exact bytes (may be invalid)."""
    topic: str
    key: str
    value: bytes
    event_type: str
    is_invalid: bool = False


def _weighted(rng: Random, pairs: list[tuple[str, int]]) -> str:
    return rng.choices([p[0] for p in pairs], weights=[p[1] for p in pairs], k=1)[0]


class EventGenerator:
    def __init__(self, config: GeneratorConfig | None = None,
                 clock: Callable[[], datetime] | None = None) -> None:
        self.cfg = config or GeneratorConfig()
        self._rng = Random(self.cfg.seed)
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._seq = 0
        crng = Random(self.cfg.seed + 1)  # catalog is independent of event stream consumption
        cats = list(CATEGORY_PRICE_RANGES)
        self.products: list[dict] = []
        for i in range(self.cfg.n_products):
            cat = cats[i % len(cats)]
            lo, hi = CATEGORY_PRICE_RANGES[cat]
            self.products.append({"product_id": f"P{i + 1:04d}", "category": cat,
                                  "unit_price": round(crng.uniform(lo, hi), 2)})
        self.customers = [{"customer_id": f"C{i + 1:05d}", "country": _weighted(crng, COUNTRIES)}
                          for i in range(self.cfg.n_customers)]
        self._pending: list[dict] = []  # orders awaiting a payment event

    # -- helpers -----------------------------------------------------------
    def _event_id(self) -> str:
        return str(uuid.UUID(int=self._rng.getrandbits(128), version=4))

    def _timestamp(self) -> str:
        now = self._clock()
        if self._rng.random() < self.cfg.late_rate:
            now -= timedelta(seconds=self._rng.randint(5, self.cfg.late_max_seconds))
        return S.format_timestamp(now)

    def _pick_customer(self) -> dict:
        # Zipf-like skew: a minority of customers generates most activity.
        idx = int(self._rng.paretovariate(1.2)) - 1
        return self.customers[idx % len(self.customers)]

    def _pick_product(self) -> dict:
        idx = int(self._rng.paretovariate(1.0)) - 1
        return self.products[idx % len(self.products)]

    def _base(self, etype: str) -> dict:
        return {"event_id": self._event_id(), "event_type": etype, "timestamp": self._timestamp()}

    # -- event builders ----------------------------------------------------
    def _product_view(self) -> dict:
        c, p = self._pick_customer(), self._pick_product()
        return {**self._base(S.PRODUCT_VIEW), "customer_id": c["customer_id"],
                "product_id": p["product_id"], "category": p["category"], "country": c["country"]}

    def _customer_activity(self) -> dict:
        c = self._pick_customer()
        return {**self._base(S.CUSTOMER_ACTIVITY), "customer_id": c["customer_id"],
                "country": c["country"]}

    def _order(self) -> dict:
        c, p = self._pick_customer(), self._pick_product()
        qty = self._rng.choices([1, 2, 3, 4, 5], weights=[60, 22, 10, 5, 3])[0]
        self._seq += 1
        order_id = f"O{self.cfg.seed:03d}{self._seq:08d}"
        total = round(qty * p["unit_price"], 2)
        ev = {**self._base(S.ORDER_CREATED), "customer_id": c["customer_id"],
              "product_id": p["product_id"], "order_id": order_id, "quantity": qty,
              "unit_price": p["unit_price"], "total_amount": total,
              "category": p["category"], "country": c["country"]}
        self._pending.append(ev)
        return ev

    def _payment(self) -> dict:
        order = self._pending.pop(self._rng.randrange(len(self._pending)))
        return {**self._base(S.PAYMENT_PROCESSED), "customer_id": order["customer_id"],
                "product_id": order["product_id"], "order_id": order["order_id"],
                "total_amount": order["total_amount"],
                "payment_status": _weighted(self._rng, PAYMENT_STATUS_WEIGHTS),
                "category": order["category"], "country": order["country"]}

    def _inventory(self) -> dict:
        p = self._pick_product()
        return {**self._base(S.INVENTORY_UPDATE), "product_id": p["product_id"],
                "category": p["category"], "quantity": self._rng.randint(0, 500),
                "unit_price": p["unit_price"]}

    def next_event(self) -> dict:
        types = [t for t in EVENT_WEIGHTS if t != S.PAYMENT_PROCESSED or self._pending]
        etype = self._rng.choices(types, weights=[EVENT_WEIGHTS[t] for t in types], k=1)[0]
        return {S.PRODUCT_VIEW: self._product_view, S.CUSTOMER_ACTIVITY: self._customer_activity,
                S.ORDER_CREATED: self._order, S.PAYMENT_PROCESSED: self._payment,
                S.INVENTORY_UPDATE: self._inventory}[etype]()

    # -- invalid event simulation -----------------------------------------
    def corrupt(self, event: dict) -> tuple[bytes, str]:
        """Break a valid event in one of several realistic ways. Returns (bytes, kind)."""
        kind = self._rng.choice(INVALID_KINDS)
        bad = dict(event)
        if kind == "malformed_json":
            return json.dumps(event)[:-5].encode(), kind
        if kind == "missing_field":
            bad.pop("event_id" if self._rng.random() < 0.5 else "timestamp", None)
        elif kind == "negative_quantity":
            bad["event_type"] = S.ORDER_CREATED
            bad["quantity"] = -abs(bad.get("quantity", 1) or 1)
            bad.setdefault("unit_price", 10.0)
            bad.setdefault("total_amount", 10.0)
        elif kind == "bad_event_type":
            bad["event_type"] = "refund_requested"
        elif kind == "bad_total":
            bad["event_type"] = S.ORDER_CREATED
            bad.update(quantity=2, unit_price=10.0, total_amount=999.0)
        elif kind == "bad_country":
            bad["country"] = "USA"
            bad.setdefault("customer_id", "C00001")
        return json.dumps(bad).encode(), kind

    # -- public iteration --------------------------------------------------
    def next_message(self) -> Message:
        event = self.next_event()
        topic = S.TOPIC_BY_EVENT[event["event_type"]]
        key = event.get("order_id") or event.get("customer_id") or event["product_id"]
        if self._rng.random() < self.cfg.invalid_rate:
            value, _ = self.corrupt(event)
            return Message(topic, key, value, event["event_type"], is_invalid=True)
        return Message(topic, key, json.dumps(event, separators=(",", ":")).encode(),
                       event["event_type"])

    def messages(self, limit: int | None = None) -> Iterator[Message]:
        n = 0
        while limit is None or n < limit:
            yield self.next_message()
            n += 1
