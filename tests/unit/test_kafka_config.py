import json
import unittest

from kafka.topics import TOPICS
from streampulse.dlq import decode_dlq_record
from streampulse.schema import DLQ_TOPIC, EVENT_TOPICS


class TopicTests(unittest.TestCase):
    def test_all_event_topics_and_dlq_defined_once(self):
        names = [t.name for t in TOPICS]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(set(names), set(EVENT_TOPICS) | {DLQ_TOPIC})

    def test_retention_and_partitions_sane(self):
        for t in TOPICS:
            self.assertGreaterEqual(t.partitions, 1)
            self.assertGreater(t.retention_ms, 0)
            self.assertEqual(t.config()["cleanup.policy"], "delete")


class DlqDecodeTests(unittest.TestCase):
    def test_decodes_spark_record(self):
        v = json.dumps({"original": "{bad", "topic": "sp.orders", "errors": ["a", "b"]}).encode()
        self.assertEqual(decode_dlq_record(v, "0:5"), ("sp.orders", "{bad", "a; b", "0:5"))

    def test_garbage_does_not_raise(self):
        topic, raw, err, off = decode_dlq_record(b"\xff\xfe not json", "1:9")
        self.assertIsNone(topic)
        self.assertEqual(err, "dlq record not valid json")

    def test_none_value(self):
        self.assertEqual(decode_dlq_record(None, "0:0")[2], "dlq record not valid json")


if __name__ == "__main__":
    unittest.main()
