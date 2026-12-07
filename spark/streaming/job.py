"""StreamPulse Spark Structured Streaming application.

Query 1 ("events"):  Kafka -> parse -> validate -> dedupe -> Postgres (facts) | DLQ topic (invalid)
Query 2 ("windows"): Kafka -> parse -> valid only -> dedupe -> 1-minute event-time windows with
                     a watermark -> upsert into agg_minute_facts

Both queries checkpoint to CHECKPOINT_DIR and resume from their last committed offsets.
"""
from __future__ import annotations

import json
import logging
import os
import sys

import psycopg2
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql import types as T

from streampulse.schema import (ALL_FIELDS, EVENT_TOPICS, EVENT_TYPES, DLQ_TOPIC, PAYMENT_STATUSES,
                                REQUIRED_FIELDS)
from spark.streaming.sinks import persist_events, upsert_aggregates  # noqa: E402

log = logging.getLogger("streampulse.spark")

WATERMARK = os.environ.get("SPARK_WATERMARK", "10 minutes")
CHECKPOINT_DIR = os.environ.get("CHECKPOINT_DIR", "/checkpoints")
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")

EVENT_SCHEMA = T.StructType([
    T.StructField("event_id", T.StringType()), T.StructField("event_type", T.StringType()),
    T.StructField("timestamp", T.StringType()), T.StructField("customer_id", T.StringType()),
    T.StructField("product_id", T.StringType()), T.StructField("order_id", T.StringType()),
    T.StructField("quantity", T.IntegerType()), T.StructField("unit_price", T.DoubleType()),
    T.StructField("total_amount", T.DoubleType()), T.StructField("payment_status", T.StringType()),
    T.StructField("category", T.StringType()), T.StructField("country", T.StringType()),
])


def pg_connect():
    return psycopg2.connect(
        host=os.environ["POSTGRES_HOST"], port=os.environ.get("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"], user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"])


# --------------------------------------------------------------------------- parsing / validation
def validation_errors() -> F.Column:
    """Spark-expression mirror of streampulse.schema.validate_event()."""
    c = F.col
    checks = [F.when(c("p.event_type").isNull() | ~c("p.event_type").isin(*EVENT_TYPES),
                     F.lit("unknown or missing event_type"))]
    for etype, fields in REQUIRED_FIELDS.items():
        for f in fields:
            col = c("event_ts") if f == "timestamp" else c(f"p.{f}")
            checks.append(F.when((c("p.event_type") == etype) & col.isNull(),
                                 F.lit(f"missing or invalid field: {f}")))
    checks += [
        F.when((c("p.event_type") == "order_created") & (c("p.quantity") <= 0), F.lit("quantity must be > 0")),
        F.when((c("p.event_type") == "inventory_update") & (c("p.quantity") < 0), F.lit("stock must be >= 0")),
        F.when((c("p.event_type") == "order_created") & (c("p.unit_price") <= 0), F.lit("unit_price must be > 0")),
        F.when(c("p.unit_price") < 0, F.lit("unit_price must be >= 0")),
        F.when(c("p.total_amount") < 0, F.lit("total_amount must be >= 0")),
        F.when(c("p.payment_status").isNotNull() & ~c("p.payment_status").isin(*PAYMENT_STATUSES),
               F.lit("invalid payment_status")),
        F.when(c("p.country").isNotNull() & ~c("p.country").rlike("^[A-Za-z]{2}$"),
               F.lit("country must be a 2-letter code")),
        F.when((c("p.event_type") == "order_created")
               & (F.abs(c("p.quantity") * c("p.unit_price") - c("p.total_amount")) > 0.011),
               F.lit("total_amount != quantity * unit_price")),
    ]
    return F.array_compact(F.array(*checks))


def parse_stream(raw: DataFrame) -> DataFrame:
    """Kafka rows -> typed events with `errors` (empty array == valid) and a watermark column."""
    df = (raw.select(F.col("value").cast("string").alias("raw_value"), F.col("topic"),
                     F.col("partition"), F.col("offset"), F.col("timestamp").alias("kafka_ts"))
          .withColumn("p", F.from_json("raw_value", EVENT_SCHEMA))
          .withColumn("event_ts", F.to_timestamp(F.col("p.timestamp"))))
    df = df.withColumn("errors", F.when(F.col("p").isNull(), F.array(F.lit("malformed json")))
                       .otherwise(validation_errors()))
    return (df.withColumn("is_valid", F.size("errors") == 0)
              .withColumn("wm_ts", F.coalesce("event_ts", "kafka_ts"))
              .withColumn("dedup_key", F.coalesce(
                  F.col("p.event_id"),
                  F.concat_ws("-", F.lit("bad"), "topic", F.col("partition").cast("string"),
                              F.col("offset").cast("string")))))


def kafka_source(spark: SparkSession) -> DataFrame:
    return (spark.readStream.format("kafka")
            .option("kafka.bootstrap.servers", BOOTSTRAP)
            .option("subscribe", ",".join(EVENT_TOPICS))
            .option("startingOffsets", "earliest").option("failOnDataLoss", "false")
            .option("maxOffsetsPerTrigger", 20000).load())


def prepare_stream(raw: DataFrame, valid_only: bool) -> DataFrame:
    """Kafka-shaped rows (value, topic, partition, offset, timestamp) -> validated, de-duplicated stream.

    Source-agnostic on purpose so tests can drive the exact production plan from a `rate` source.
    """
    df = parse_stream(raw)
    if valid_only:
        df = df.filter("is_valid")
    # Streaming de-duplication bounded by the watermark (state is dropped after WATERMARK).
    return df.withWatermark("wm_ts", WATERMARK).dropDuplicatesWithinWatermark(["dedup_key"])


def build_stream(spark: SparkSession, valid_only: bool) -> DataFrame:
    return prepare_stream(kafka_source(spark), valid_only)


# --------------------------------------------------------------------------- query 1: facts + DLQ
def process_events_batch(batch: DataFrame, batch_id: int) -> None:
    batch.persist()
    try:
        invalid = batch.filter(~F.col("is_valid"))
        if not invalid.rdd.isEmpty():
            (invalid.select(F.lit(None).cast("string").alias("key"), F.to_json(F.struct(
                F.col("raw_value").alias("original"), "topic", "errors",
                F.current_timestamp().alias("failed_at"))).alias("value"))
             .write.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP)
             .option("topic", DLQ_TOPIC).save())
        valid_rows = [
            {**{f: r["p"][f] for f in ALL_FIELDS if f != "timestamp"}, "event_ts": r["event_ts"],
             "topic": r["topic"], "payload": r["raw_value"]}
            for r in batch.filter("is_valid").collect()
        ]
        for row in valid_rows:  # CHAR(2) column and aggregates both use upper-case codes
            if row.get("country"):
                row["country"] = row["country"].upper()
        conn = pg_connect()
        try:
            n = persist_events(conn, valid_rows)
        finally:
            conn.close()
        log.info("batch %s: valid=%d new=%d invalid=%d", batch_id, len(valid_rows), n,
                 invalid.count())
    finally:
        batch.unpersist()


# --------------------------------------------------------------------------- query 2: windows
def aggregate_windows(valid: DataFrame) -> DataFrame:
    def when_type(t: str, col: F.Column | int = 1) -> F.Column:
        return F.sum(F.when(F.col("p.event_type") == t, col).otherwise(0))

    paid = F.when((F.col("p.event_type") == "payment_processed")
                  & (F.col("p.payment_status") == "success"), F.col("p.total_amount")).otherwise(0.0)
    return (valid
            .withColumn("g_product", F.coalesce("p.product_id", F.lit("n/a")))
            .withColumn("g_category", F.coalesce("p.category", F.lit("unknown")))
            .withColumn("g_country", F.upper(F.coalesce("p.country", F.lit("XX"))))
            .groupBy(F.window("wm_ts", "1 minute").alias("w"), "g_product", "g_category", "g_country")
            .agg(when_type("order_created").alias("orders"),
                 when_type("order_created", F.col("p.quantity")).alias("units"),
                 F.sum(F.when(F.col("p.event_type") == "order_created", F.col("p.total_amount"))
                       .otherwise(0.0)).alias("revenue"),
                 when_type("product_view").alias("views"),
                 when_type("payment_processed").alias("payments_total"),
                 F.sum(F.when((F.col("p.event_type") == "payment_processed")
                              & (F.col("p.payment_status") == "success"), 1).otherwise(0)
                       ).alias("payments_success"),
                 F.sum(paid).alias("paid_revenue"),
                 when_type("customer_activity").alias("activities"),
                 F.count(F.lit(1)).alias("events_total")))


def process_window_batch(batch: DataFrame, batch_id: int) -> None:
    rows = [(r["w"]["start"], r["g_product"], r["g_category"], r["g_country"], int(r["orders"]),
             int(r["units"] or 0), round(float(r["revenue"] or 0), 2), int(r["views"]),
             int(r["payments_total"]), int(r["payments_success"]),
             round(float(r["paid_revenue"] or 0), 2), int(r["activities"]), int(r["events_total"]))
            for r in batch.collect()]
    conn = pg_connect()
    try:
        upsert_aggregates(conn, rows)
    finally:
        conn.close()
    log.info("window batch %s: upserted %d aggregate rows", batch_id, len(rows))


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    spark = (SparkSession.builder.appName("streampulse")
             .config("spark.sql.shuffle.partitions", os.environ.get("SPARK_SHUFFLE_PARTITIONS", "2"))
             .config("spark.sql.session.timeZone", "UTC")
             .config("spark.ui.enabled", "false")
             .getOrCreate())
    spark.sparkContext.setLogLevel("WARN")

    events_q = (build_stream(spark, valid_only=False).writeStream
                .foreachBatch(process_events_batch).queryName("events")
                .option("checkpointLocation", f"{CHECKPOINT_DIR}/events")
                .trigger(processingTime="5 seconds").start())
    # Plan note: Deduplicate -> single windowed Aggregate in UPDATE mode. Spark's multiple-stateful-operator
    # restriction targets *aggregations*; dedup is not counted. This exact plan is exercised by
    # tests/integration/test_spark_streaming_plan.py (needs pyspark + Java 17).
    windows_q = (aggregate_windows(build_stream(spark, valid_only=True)).writeStream
                 .outputMode("update").foreachBatch(process_window_batch).queryName("windows")
                 .option("checkpointLocation", f"{CHECKPOINT_DIR}/windows")
                 .trigger(processingTime="10 seconds").start())
    log.info("queries started: %s", json.dumps([events_q.name, windows_q.name]))
    spark.streams.awaitAnyTermination()
    return 0


if __name__ == "__main__":
    sys.exit(main())
