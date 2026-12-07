"""Entry point: python -m streampulse.cli [--dry-run]"""
from __future__ import annotations

import argparse
import logging
import os
import sys

from .generator import EventGenerator, GeneratorConfig
from .publisher import EventPublisher


def env(name: str, default: str) -> str:
    return os.environ.get(name, default)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="StreamPulse e-commerce event generator")
    p.add_argument("--seed", type=int, default=int(env("GEN_SEED", "42")))
    p.add_argument("--rate", type=float, default=float(env("GEN_RATE", "5")), help="events/second")
    p.add_argument("--invalid-rate", type=float, default=float(env("GEN_INVALID_RATE", "0.02")))
    p.add_argument("--late-rate", type=float, default=float(env("GEN_LATE_RATE", "0.05")))
    p.add_argument("--late-max-seconds", type=int, default=int(env("GEN_LATE_MAX_SECONDS", "240")))
    p.add_argument("--max-events", type=int, default=None)
    p.add_argument("--bootstrap", default=env("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"))
    p.add_argument("--dry-run", action="store_true", help="print messages instead of publishing")
    return p


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    a = build_parser().parse_args(argv)
    gen = EventGenerator(GeneratorConfig(seed=a.seed, invalid_rate=a.invalid_rate,
                                         late_rate=a.late_rate, late_max_seconds=a.late_max_seconds))
    if a.dry_run:
        for m in gen.messages(a.max_events or 10):
            print(m.topic, m.key, m.value.decode(errors="replace"))
        return 0
    from confluent_kafka import Producer  # imported lazily so dry-run/tests need no broker libs

    producer = Producer({
        "bootstrap.servers": a.bootstrap, "acks": "all", "enable.idempotence": True,
        "linger.ms": 20, "compression.type": "lz4", "retries": 10,
        "client.id": "streampulse-generator",
    })
    pub = EventPublisher(gen, producer, rate=a.rate)
    pub.install_signal_handlers()
    stats = pub.run(a.max_events)
    return 1 if stats["delivery_errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
