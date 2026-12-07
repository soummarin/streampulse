# Build context: repository root. Shared by data-generator, kafka-init and dlq-consumer services.
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app/data-generator:/app
WORKDIR /app
COPY data-generator/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY data-generator /app/data-generator
COPY kafka /app/kafka
RUN useradd -r -u 10001 app && chown -R app /app
USER app
CMD ["python", "-m", "streampulse.cli"]
