"""Topic definitions + idempotent creation. `python -m kafka.topics`"""
from __future__ import annotations

import logging
import os
import sys
import time
from dataclasses import dataclass

from streampulse.schema import DLQ_TOPIC, TOPIC_BY_EVENT

DAY_MS = 24 * 3600 * 1000


@dataclass(frozen=True)
class TopicSpec:
    name: str
    partitions: int
    retention_ms: int
    description: str

    def config(self) -> dict[str, str]:
        return {"retention.ms": str(self.retention_ms), "cleanup.policy": "delete",
                "min.insync.replicas": "1"}


TOPICS: tuple[TopicSpec, ...] = (
    TopicSpec(TOPIC_BY_EVENT["order_created"], 3, 7 * DAY_MS, "Order creation events (key=order_id)"),
    TopicSpec(TOPIC_BY_EVENT["payment_processed"], 3, 7 * DAY_MS, "Payment results (key=order_id)"),
    TopicSpec(TOPIC_BY_EVENT["product_view"], 3, 2 * DAY_MS, "High-volume product views (key=customer_id)"),
    TopicSpec(TOPIC_BY_EVENT["customer_activity"], 3, 2 * DAY_MS, "Customer sessions (key=customer_id)"),
    TopicSpec(TOPIC_BY_EVENT["inventory_update"], 1, 7 * DAY_MS, "Stock level updates (key=product_id)"),
    TopicSpec(DLQ_TOPIC, 1, 30 * DAY_MS, "Invalid or repeatedly failing messages"),
)


def create_topics(bootstrap: str, replication: int = 1) -> list[str]:
    from confluent_kafka.admin import AdminClient, NewTopic

    admin = AdminClient({"bootstrap.servers": bootstrap})
    existing = set(admin.list_topics(timeout=15).topics)
    wanted = [NewTopic(t.name, t.partitions, replication, config=t.config())
              for t in TOPICS if t.name not in existing]
    created: list[str] = []
    if not wanted:
        return created
    for name, fut in admin.create_topics(wanted).items():
        fut.result()
        created.append(name)
    return created


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    bootstrap = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    for attempt in range(1, 16):
        try:
            logging.info("created topics: %s", create_topics(bootstrap) or "none (already exist)")
            return 0
        except Exception as exc:  # broker still starting
            logging.warning("kafka not ready (%s/15): %s", attempt, exc)
            time.sleep(3)
    return 1


if __name__ == "__main__":
    sys.exit(main())
