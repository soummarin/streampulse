"""Needs a broker: KAFKA_BOOTSTRAP_SERVERS=localhost:9092 (see README for exposing it temporarily)."""
import json
import os
import time
import uuid

import pytest

pytest.importorskip("confluent_kafka")
BOOT = os.environ.get("TEST_KAFKA_BOOTSTRAP")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not BOOT, reason="TEST_KAFKA_BOOTSTRAP not set")]

from confluent_kafka import Consumer, Producer  # noqa: E402

from streampulse.generator import EventGenerator, GeneratorConfig  # noqa: E402
from streampulse.publisher import EventPublisher  # noqa: E402


def test_publish_and_consume_by_consumer_group():
    from kafka.topics import create_topics

    create_topics(BOOT)
    group = f"test-{uuid.uuid4()}"
    pub = EventPublisher(EventGenerator(GeneratorConfig(seed=5, invalid_rate=0.0)),
                         Producer({"bootstrap.servers": BOOT, "enable.idempotence": True}), rate=1000)
    pub.run(max_events=50)
    c = Consumer({"bootstrap.servers": BOOT, "group.id": group, "auto.offset.reset": "earliest"})
    c.subscribe(["sp.orders", "sp.payments", "sp.product-views", "sp.customer-activity", "sp.inventory"])
    seen, deadline = 0, time.time() + 30
    while seen < 50 and time.time() < deadline:
        m = c.poll(1.0)
        if m and not m.error():
            json.loads(m.value())
            seen += 1
    c.close()
    assert seen >= 50
