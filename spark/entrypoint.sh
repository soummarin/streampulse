#!/bin/sh
# Runs as root so checkpoint and Ivy directories on named volumes are writable,
# then drops to the spark user. Kafka connector jars are baked into the image.
set -eu
CKPT="${CHECKPOINT_DIR:-/checkpoints}"
mkdir -p "$CKPT" /home/spark/.ivy2
chown -R spark:spark "$CKPT" /home/spark/.ivy2
exec runuser -u spark -- /opt/spark/bin/spark-submit \
  --master "${SPARK_MASTER:-local[2]}" \
  --driver-memory "${SPARK_DRIVER_MEMORY:-768m}" \
  --conf spark.jars.ivy=/home/spark/.ivy2 \
  --conf spark.ui.enabled=false \
  --conf spark.sql.shuffle.partitions="${SPARK_SHUFFLE_PARTITIONS:-2}" \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3 \
  /app/spark/streaming/job.py
