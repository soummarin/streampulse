import copy
import unittest

from streampulse import schema as S

VALID_ORDER = {"event_id": "e1", "event_type": "order_created", "timestamp": "2025-01-01T10:00:00.000Z",
               "customer_id": "C1", "product_id": "P1", "order_id": "O1", "quantity": 2,
               "unit_price": 10.0, "total_amount": 20.0, "category": "Books", "country": "US"}


class ValidateEventTests(unittest.TestCase):
    def test_valid_order(self):
        self.assertEqual(S.validate_event(VALID_ORDER), [])

    def test_non_object(self):
        self.assertEqual(S.validate_event([1]), ["payload is not a JSON object"])

    def test_unknown_type(self):
        e = {**VALID_ORDER, "event_type": "refund"}
        self.assertIn("unknown event_type", S.validate_event(e)[0])

    def test_missing_field(self):
        e = copy.deepcopy(VALID_ORDER); del e["customer_id"]
        self.assertIn("missing field: customer_id", S.validate_event(e))

    def test_negative_quantity(self):
        self.assertIn("quantity must be > 0", S.validate_event({**VALID_ORDER, "quantity": -1}))

    def test_total_mismatch(self):
        self.assertIn("total_amount != quantity * unit_price",
                      S.validate_event({**VALID_ORDER, "total_amount": 99.0}))

    def test_bad_country_and_status(self):
        e = {"event_id": "e", "event_type": "payment_processed", "timestamp": "2025-01-01T10:00:00Z",
             "customer_id": "C", "product_id": "P", "order_id": "O", "total_amount": 5.0,
             "payment_status": "maybe", "category": "Books", "country": "USA"}
        errs = S.validate_event(e)
        self.assertTrue(any("payment_status" in x for x in errs))
        self.assertTrue(any("country" in x for x in errs))

    def test_bad_timestamp(self):
        self.assertIn("timestamp is not ISO-8601", S.validate_event({**VALID_ORDER, "timestamp": "yesterday"}))

    def test_bool_is_not_number(self):
        self.assertTrue(S.validate_event({**VALID_ORDER, "unit_price": True}))

    def test_timestamp_roundtrip(self):
        dt = S.parse_timestamp("2025-01-01T10:00:00.123Z")
        self.assertEqual(S.format_timestamp(dt), "2025-01-01T10:00:00.123Z")

    def test_every_event_type_has_topic_and_required_fields(self):
        for t in S.EVENT_TYPES:
            self.assertIn(t, S.TOPIC_BY_EVENT)
            self.assertIn(t, S.REQUIRED_FIELDS)


if __name__ == "__main__":
    unittest.main()
