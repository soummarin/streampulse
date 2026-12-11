# Architecture

## Data flow
1. `data-generator` emits seeded events; ~2% are deliberately corrupted, ~5% are back-dated (late).
2. Events are routed to per-type topics; keys keep an order's events on one partition.
3. Spark job, two queries (each checkpointed under `/checkpoints`):
   - **events**: parse → validate (`errors[]`) → `dropDuplicatesWithinWatermark(event_id)` → `foreachBatch`: invalid rows → `sp.dead-letter`; valid rows → one Postgres transaction (`raw_events` gate → customers/products → `processed_events` → orders/items/payments → inventory).
   - **windows**: valid only → 1-min event-time windows by (product, category, country) with a 10-min watermark, update mode → `agg_minute_facts` upsert (overwrite).
4. `dlq-consumer` (group `streampulse-dlq-sink`) commits offsets after persisting to `invalid_events`.
5. Airflow reconciles aggregates from `processed_events` (late events past the watermark), runs dbt, quality checks and health checks.
6. FastAPI reads only Postgres; React polls the API.

## Key decisions
- **Idempotency**: `raw_events.event_id` insert with `ON CONFLICT DO NOTHING RETURNING` gates all downstream writes, so checkpoint replays never double count (at-least-once Kafka + idempotent sink = effectively-once).
- **foreachBatch with psycopg2** instead of plain JDBC append: allows upserts and one transaction per micro-batch. Rows are collected to the driver — fine at laptop scale; for high volume use JDBC staging tables + `MERGE`.
- **Out-of-order payments**: a payment arriving before its order creates a placeholder order, completed when `order_created` arrives.
- **Metric definitions**: *revenue* = booked order value (`order_created`); *paid revenue* = successful payments; payment success rate = successful / all payment events.
- **Spark local mode** (`local[2]`) keeps the stack laptop-friendly; the same job runs on a cluster via `SPARK_MASTER`.
- **Late data**: within 10 minutes handled by the watermark; beyond that stored in `processed_events` and repaired by `streampulse_agg_refresh`.
- **Security**: secrets only via `.env`; Kafka not published; other ports bound to 127.0.0.1; containers run as non-root where images permit; API is read-only with bound-parameter SQL.
