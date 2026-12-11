"""Runs the real Spark parse/validate logic on a static DataFrame shaped like Kafka output."""
import json

import pytest

pytest.importorskip("pyspark")
from pyspark.sql import SparkSession  # noqa: E402

from spark.streaming.job import parse_stream  # noqa: E402
from streampulse.generator import EventGenerator, GeneratorConfig  # noqa: E402
from streampulse.schema import validate_event  # noqa: E402


@pytest.fixture(scope="module")
def spark():
    s = (SparkSession.builder.master("local[1]").appName("tests")
         .config("spark.sql.session.timeZone", "UTC").getOrCreate())
    yield s
    s.stop()


def test_spark_validation_agrees_with_python_validation(spark):
    gen = EventGenerator(GeneratorConfig(seed=99, invalid_rate=0.3))
    msgs = list(gen.messages(400))
    rows = [(m.value, m.topic, 0, i, None) for i, m in enumerate(msgs)]
    raw = spark.createDataFrame(rows, "value binary, topic string, partition int, offset long, timestamp timestamp")
    out = {r["offset"]: r["is_valid"] for r in parse_stream(raw).select("offset", "is_valid").collect()}
    mismatches = []
    for i, m in enumerate(msgs):
        try:
            py_valid = not validate_event(json.loads(m.value))
        except ValueError:
            py_valid = False
        if py_valid != out[i]:
            mismatches.append((m.value, py_valid, out[i]))
    assert not mismatches, mismatches[:3]
