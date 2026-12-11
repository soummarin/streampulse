import json
import unittest
from collections import Counter
from datetime import datetime, timezone

from streampulse import schema as S
from streampulse.generator import EventGenerator, GeneratorConfig

FIXED = datetime(2025, 1, 1, 12, 0, tzinfo=timezone.utc)


def gen(**kw):
    return EventGenerator(GeneratorConfig(**kw), clock=lambda: FIXED)


class GeneratorTests(unittest.TestCase):
    def test_reproducible_for_same_seed(self):
        a = [m.value for m in gen(seed=7).messages(300)]
        b = [m.value for m in gen(seed=7).messages(300)]
        self.assertEqual(a, b)

    def test_different_seed_differs(self):
        self.assertNotEqual([m.value for m in gen(seed=1).messages(50)],
                            [m.value for m in gen(seed=2).messages(50)])

    def test_valid_events_pass_validation_and_are_unique(self):
        g = gen(seed=3, invalid_rate=0.0, late_rate=0.0)
        ids = set()
        for m in g.messages(2000):
            ev = json.loads(m.value)
            self.assertEqual(S.validate_event(ev), [], ev)
            self.assertEqual(m.topic, S.TOPIC_BY_EVENT[ev["event_type"]])
            ids.add(ev["event_id"])
        self.assertEqual(len(ids), 2000)

    def test_invalid_events_are_actually_invalid(self):
        g = gen(seed=5, invalid_rate=1.0)
        for m in g.messages(300):
            self.assertTrue(m.is_invalid)
            try:
                errs = S.validate_event(json.loads(m.value))
            except ValueError:
                continue  # malformed JSON is invalid by construction
            self.assertTrue(errs, m.value)

    def test_invalid_rate_is_respected_roughly(self):
        n = sum(m.is_invalid for m in gen(seed=9, invalid_rate=0.1).messages(5000))
        self.assertTrue(350 < n < 650, n)

    def test_payments_reference_existing_orders_once(self):
        g = gen(seed=11, invalid_rate=0.0)
        orders, paid = set(), []
        for m in g.messages(3000):
            ev = json.loads(m.value)
            if ev["event_type"] == "order_created":
                orders.add(ev["order_id"])
            elif ev["event_type"] == "payment_processed":
                self.assertIn(ev["order_id"], orders)
                paid.append(ev["order_id"])
        self.assertEqual(len(paid), len(set(paid)))

    def test_late_events_are_back_dated(self):
        g = gen(seed=13, invalid_rate=0.0, late_rate=1.0, late_max_seconds=60)
        ts = [S.parse_timestamp(json.loads(m.value)["timestamp"]) for m in g.messages(100)]
        self.assertTrue(all(t < FIXED for t in ts))

    def test_event_mix_contains_all_types(self):
        types = Counter(m.event_type for m in gen(seed=21).messages(3000))
        self.assertEqual(set(types), set(S.EVENT_TYPES))

    def test_catalog_is_deterministic(self):
        self.assertEqual(gen(seed=4).products, gen(seed=4).products)


if __name__ == "__main__":
    unittest.main()
