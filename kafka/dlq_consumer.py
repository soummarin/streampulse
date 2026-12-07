"""Consumes the dead-letter topic and persists records to invalid_events.

Consumer group: streampulse-dlq-sink.  Offsets are committed only after the DB
transaction succeeds; duplicates are impossible thanks to UNIQUE(dlq_offset).
A record that cannot be persisted after retries is logged and skipped so one poison
message never blocks the partition.
"""
from __future__ import annotations

import logging
import os
import signal
import sys
import time
from typing import Any

import psycopg2
from confluent_kafka import Consumer, KafkaError

from streampulse.dlq import decode_dlq_record
from streampulse.schema import DLQ_TOPIC

log = logging.getLogger("dlq-consumer")
MAX_RETRIES = 5

INSERT_SQL = """
INSERT INTO invalid_events (source_topic, raw_payload, errors, dlq_offset)
VALUES (%s, %s, %s, %s) ON CONFLICT (dlq_offset) DO NOTHING
"""


def connect() -> Any:
    return psycopg2.connect(
        host=os.environ["POSTGRES_HOST"], port=os.environ.get("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"], user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"])


def persist(conn: Any, row: tuple) -> Any:
    """Insert one DLQ row with retries. Returns the (possibly re-created) connection."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with conn, conn.cursor() as cur:
                cur.execute(INSERT_SQL, row)
            return conn
        except psycopg2.Error as exc:
            log.warning("db write failed (%s/%s): %s", attempt, MAX_RETRIES, exc)
            time.sleep(min(2 ** attempt, 10))
            if conn.closed:
                try:
                    conn = connect()
                except psycopg2.Error:
                    log.warning("reconnect failed")
    log.error("giving up on record %s", row[3])
    return conn


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    consumer = Consumer({
        "bootstrap.servers": os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
        "group.id": "streampulse-dlq-sink", "enable.auto.commit": False,
        "auto.offset.reset": "earliest",
    })
    consumer.subscribe([DLQ_TOPIC])
    running = {"on": True}
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: running.update(on=False))
    conn = None
    while conn is None and running["on"]:
        try:
            conn = connect()
        except psycopg2.OperationalError as exc:
            log.warning("waiting for postgres: %s", exc)
            time.sleep(3)
    try:
        while running["on"]:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    log.error("consumer error: %s", msg.error())
                continue
            row = decode_dlq_record(msg.value(), f"{msg.partition()}:{msg.offset()}")
            conn = persist(conn, row)
            consumer.commit(message=msg, asynchronous=False)
    finally:
        consumer.close()
        if conn:
            conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
