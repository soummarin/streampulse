import unittest
from datetime import datetime, timezone

from streampulse.generator import EventGenerator, GeneratorConfig
from streampulse.publisher import EventPublisher


class FakeProducer:
    def __init__(self, fail_every=0):
        self.sent, self.flushed, self.fail_every = [], False, fail_every

    def produce(self, topic, key, value, on_delivery):
        self.sent.append((topic, key, value))
        err = "boom" if self.fail_every and len(self.sent) % self.fail_every == 0 else None
        on_delivery(err, None)

    def poll(self, t):
        return 0

    def flush(self, t):
        self.flushed = True
        return 0


def make(rate=100.0, producer=None, sleeps=None):
    g = EventGenerator(GeneratorConfig(seed=1), clock=lambda: datetime(2025, 1, 1, tzinfo=timezone.utc))
    clock = {"t": 0.0}
    sleeps = sleeps if sleeps is not None else []

    def sleep(d):
        sleeps.append(d)
        clock["t"] += d

    return EventPublisher(g, producer or FakeProducer(), rate, sleep=sleep, monotonic=lambda: clock["t"]), sleeps


class PublisherTests(unittest.TestCase):
    def test_sends_exactly_max_events_and_flushes(self):
        pub, _ = make()
        stats = pub.run(max_events=50)
        self.assertEqual(stats["sent"], 50)
        self.assertEqual(stats["delivered"], 50)
        self.assertTrue(pub.producer.flushed)

    def test_rate_limit_paces_messages(self):
        pub, sleeps = make(rate=10.0)
        pub.run(max_events=20)
        self.assertAlmostEqual(sum(sleeps), 2.0, delta=0.2)

    def test_delivery_errors_counted(self):
        pub, _ = make(producer=FakeProducer(fail_every=5))
        stats = pub.run(max_events=20)
        self.assertEqual(stats["delivery_errors"], 4)

    def test_stop_signal_stops_loop(self):
        pub, _ = make()
        pub.stop()
        self.assertEqual(pub.run(max_events=1000)["sent"], 0)
        self.assertTrue(pub.producer.flushed)

    def test_rejects_non_positive_rate(self):
        with self.assertRaises(ValueError):
            make(rate=0)


if __name__ == "__main__":
    unittest.main()
