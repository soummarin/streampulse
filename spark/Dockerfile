# Build context: repository root
FROM apache/spark:3.5.3-python3
USER root
RUN pip install --no-cache-dir psycopg2-binary==2.9.9 \
    && mkdir -p /checkpoints /app /home/spark/.ivy2 \
    && chown -R spark:spark /checkpoints /app /home/spark
ENV PYTHONPATH=/app:/app/data-generator PYTHONUNBUFFERED=1
WORKDIR /app
COPY spark /app/spark
COPY data-generator/streampulse /app/data-generator/streampulse
COPY spark/entrypoint.sh /entrypoint.sh
RUN chmod 755 /entrypoint.sh
# Resolve the Kafka connector while building so the first container start does not
# depend on Maven. spark-submit still passes --packages; Ivy hits the local cache.
RUN printf '%s\n' 'print("kafka connector cached")' > /tmp/noop.py \
    && /opt/spark/bin/spark-submit \
         --driver-memory 512m \
         --conf spark.jars.ivy=/home/spark/.ivy2 \
         --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3 \
         /tmp/noop.py \
    && rm -f /tmp/noop.py \
    && chown -R spark:spark /home/spark/.ivy2
USER root
ENTRYPOINT ["/entrypoint.sh"]
