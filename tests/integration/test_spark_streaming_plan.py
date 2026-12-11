"""Starts the REAL windowed query (dedup -> 1-min window agg, update mode) on a `rate` source.

Proves Spark accepts the plan (dropDuplicatesWithinWatermark + aggregation in update mode) and that
duplicates are removed. Needs pyspark 3.5 + Java 17. Runs ~25 s.
"""
import tempfile
import time

import pytest

pytest.importorskip("pyspark")
from pyspark.sql import SparkSession  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

from spark.streaming.job import aggregate_windows, prepare_stream  # noqa: E402


@pytest.fixture(scope="module")
def spark():
    s = (SparkSession.builder.master("local[2]").appName("plan-test")
         .config("spark.sql.session.timeZone", "UTC").config("spark.sql.shuffle.partitions", "2")
         .config("spark.ui.enabled", "false").getOrCreate())
    yield s
    s.stop()


def kafka_shaped_rate_source(spark, rows_per_second=20):
    """Each logical event is emitted TWICE (same event_id) to exercise de-duplication."""
    rate = spark.readStream.format("rate").option("rowsPerSecond", rows_per_second).load()
    ev = F.struct(
        F.concat(F.lit("ev-"), (F.col("value") / 2).cast("long").cast("string")).alias("event_id"),
        F.lit("order_created").alias("event_type"),
        F.date_format(F.col("timestamp"), "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'").alias("timestamp"),
        F.lit("C1").alias("customer_id"), F.lit("P1").alias("product_id"),
        F.concat(F.lit("O"), (F.col("value") / 2).cast("long").cast("string")).alias("order_id"),
        F.lit(1).alias("quantity"), F.lit(10.0).alias("unit_price"), F.lit(10.0).alias("total_amount"),
        F.lit("Books").alias("category"), F.lit("US").alias("country"))
    return rate.select(F.to_json(ev).alias("value"), F.lit("sp.orders").alias("topic"),
                       F.lit(0).alias("partition"), F.col("value").alias("offset"), F.col("timestamp"))


def test_windowed_update_query_with_dedup_runs_and_deduplicates(spark):
    latest, batches = {}, []

    def sink(df, batch_id):
        batches.append(batch_id)
        for r in df.collect():
            latest[r["w"]["start"]] = (r["events_total"], r["orders"])

    with tempfile.TemporaryDirectory() as ckpt:
        q = (aggregate_windows(prepare_stream(kafka_shaped_rate_source(spark), valid_only=True))
             .writeStream.outputMode("update").foreachBatch(sink)
             .option("checkpointLocation", ckpt).trigger(processingTime="2 seconds").start())
        time.sleep(20)
        assert q.exception() is None, q.exception()
        q.stop()
        input_rows = sum(p["numInputRows"] for p in q.recentProgress)

    assert batches, "query produced no micro-batches"
    total_events = sum(v[0] for v in latest.values())
    assert total_events > 0
    assert all(events == orders for events, orders in latest.values())
    # every id was sent twice: with working de-dup the counted events are about half the input
    assert total_events <= 0.6 * input_rows, (total_events, input_rows)
