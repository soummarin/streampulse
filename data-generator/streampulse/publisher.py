"""Rate-limited Kafka publisher with graceful shutdown."""
from __future__ import annotations

import logging
import signal
import time
from collections import Counter
from collections.abc import Callable
from typing import Any

from .generator import EventGenerator

log = logging.getLogger("streampulse.publisher")


class EventPublisher:
    """`producer` only needs produce(), poll(), flush() (confluent_kafka.Producer compatible)."""

    def __init__(self, generator: EventGenerator, producer: Any, rate: float,
                 sleep: Callable[[float], None] = time.sleep,
                 monotonic: Callable[[], float] = time.monotonic) -> None:
        if rate <= 0:
            raise ValueError("rate must be > 0 events/second")
        self.gen, self.producer, self.rate = generator, producer, rate
        self._sleep, self._mono = sleep, monotonic
        self._stop = False
        self.stats: Counter[str] = Counter()

    def stop(self, *_: Any) -> None:
        self._stop = True

    def install_signal_handlers(self) -> None:
        signal.signal(signal.SIGINT, self.stop)
        signal.signal(signal.SIGTERM, self.stop)

    def _on_delivery(self, err: Any, _msg: Any) -> None:
        self.stats["delivery_errors" if err else "delivered"] += 1
        if err:
            log.error("delivery failed: %s", err)

    def run(self, max_events: int | None = None) -> Counter[str]:
        interval = 1.0 / self.rate
        next_at = self._mono()
        while not self._stop and (max_events is None or self.stats["sent"] < max_events):
            msg = self.gen.next_message()
            try:
                self.producer.produce(msg.topic, key=msg.key, value=msg.value,
                                      on_delivery=self._on_delivery)
            except BufferError:
                self.producer.poll(0.5)  # local queue full: back off, drop nothing silently
                self.stats["queue_full_retries"] += 1
                continue
            self.stats["sent"] += 1
            self.stats["invalid_sent"] += int(msg.is_invalid)
            self.producer.poll(0)
            if self.stats["sent"] % 500 == 0:
                log.info("sent=%d invalid=%d errors=%d", self.stats["sent"],
                         self.stats["invalid_sent"], self.stats["delivery_errors"])
            next_at += interval
            delay = next_at - self._mono()
            if delay > 0:
                self._sleep(delay)
            elif delay < -1:
                next_at = self._mono()  # fell behind (e.g. broker stall): don't burst
        remaining = self.producer.flush(10)
        if remaining:
            log.warning("%s messages were not delivered before shutdown", remaining)
        log.info("shutdown complete: %s", dict(self.stats))
        return self.stats
