# StreamPulse — Real-Time Data Intelligence Platform

End-to-end real-time e-commerce analytics: a deterministic event simulator publishes to **Kafka**, **Spark Structured Streaming** validates / de-duplicates / aggregates into **PostgreSQL**, **dbt** builds marts, **Airflow** orchestrates quality checks and batch work, **FastAPI** serves the data and a **React** dashboard visualizes it live.

> **Status:** GitHub Actions runs lint, unit, API, Spark and PostgreSQL integration tests, and builds the Docker images. The full multi-container stack has not been run end to end yet, including the live Kafka round trip and dbt inside Airflow (see [Verification status](#verification-status)).

## Demo

![StreamPulse overview, sales, products and customers pages](docs/demo/demo.gif)

Dashboard and API running on data from the project's own event generator. For this recording the events were written directly to PostgreSQL, without Kafka or Spark.

## Features
- Reproducible generator (seeded), configurable rate, invalid-event and late-event simulation, graceful shutdown
- 5 event topics + dead-letter topic; DLQ consumer persists failures idempotently
- Spark: JSON parsing, schema/business validation, streaming de-duplication, 1-minute event-time windows with a 10-minute watermark, checkpointed recovery, idempotent Postgres sinks
- PostgreSQL: normalized schema, FKs, checks, indexes, versioned migrations, pooled SQLAlchemy access
- dbt: sources → staging → intermediate → marts, generic + singular tests
- Airflow: data quality, hourly dbt, aggregate reconciliation (fixes late data), pipeline health
- FastAPI: validated, paginated, date-filtered endpoints with structured errors and OpenAPI docs
- React dashboard: Overview, Sales, Products, Customers, Streaming Monitor; loading/error/empty states, auto-refresh, date filters

## Architecture
```mermaid
flowchart LR
  G[Event generator] -->|JSON| K[(Kafka<br/>sp.orders / payments / product-views / customer-activity / inventory)]
  K --> S[Spark Structured Streaming]
  S -->|valid| P[(PostgreSQL)]
  S -->|invalid| D[(sp.dead-letter)]
  D --> C[DLQ consumer] --> P
  P --> DBT[dbt marts] --> P
  A[Airflow] -. orchestrates .-> DBT
  A -. quality / reconcile .-> P
  P --> API[FastAPI] --> UI[React dashboard]
```
Details: [docs/architecture.md](docs/architecture.md), [docs/database.md](docs/database.md), [docs/api.md](docs/api.md).

## Repository structure
```
backend/         FastAPI app, SQLAlchemy models, migration runner, tests
frontend/        React + TS + Vite + Tailwind + Recharts, vitest tests
data-generator/  streampulse package: schema, generator, publisher, CLI (shared by kafka/ and spark/)
kafka/           topic definitions/creation, DLQ consumer
spark/           Structured Streaming job + Postgres sinks
airflow/         Dockerfile, DAGs, SQL
dbt/             dbt project (models, tests, macros)
infrastructure/  SQL migrations, postgres init, nginx config
tests/           unit + integration tests
docs/            architecture, database, API, event payloads
.github/         CI workflow
```

## Prerequisites
Docker Engine + Compose v2 (≈6 GB RAM free). For local development: Python 3.11+, Node 20+.

## Quick start (single command)
```bash
./scripts/init-env.sh    # creates .env with generated passwords + a valid Airflow Fernet key
docker compose up -d --build
```
First start downloads images and the Spark Kafka connector (a few minutes). Then open:

| Service | URL |
|---|---|
| Dashboard | http://localhost:3000 |
| API docs (Swagger) | http://localhost:3000/docs or http://localhost:8000/docs |
| Airflow | http://localhost:8080 (AIRFLOW_ADMIN_USER / AIRFLOW_ADMIN_PASSWORD) |
| PostgreSQL | localhost:5432 (loopback only) |

`./scripts/init-env.sh` generates every secret. Manually: `AIRFLOW_FERNET_KEY=$(openssl rand -base64 32 | tr '+/' '-_')` (a Fernet key is 32 url-safe-base64 bytes; no Python packages needed). `airflow-init` validates the key and aborts with a clear message if it is wrong. Passwords must be URL-safe (letters/digits) because they are embedded in connection URLs.
Stop: `docker compose down` · wipe data: `docker compose down -v`.

## Environment configuration
All settings live in `.env` (see `.env.example`). Notable: `GEN_RATE` (events/s), `GEN_SEED`, `GEN_INVALID_RATE`, `GEN_LATE_RATE`, `GEN_LATE_MAX_SECONDS`. Kafka is not published to the host; only loopback ports are exposed.

## Database setup
Automatic: the `db-migrate` service applies `infrastructure/migrations/V*.sql` once, in order, tracked in `schema_migrations`. Manual: `docker compose run --rm db-migrate`.

## Kafka topics
| Topic | Partitions | Retention | Key |
|---|---|---|---|
| sp.orders | 3 | 7d | order_id |
| sp.payments | 3 | 7d | order_id |
| sp.product-views | 3 | 2d | customer_id |
| sp.customer-activity | 3 | 2d | customer_id |
| sp.inventory | 1 | 7d | product_id |
| sp.dead-letter | 1 | 30d | – |

Inspect: `docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic sp.orders --from-beginning --max-messages 3`

Example payloads: [docs/events.md](docs/events.md).

## Airflow
DAGs (unpause in the UI): `streampulse_data_quality` (15 min), `streampulse_dbt_pipeline` (hourly), `streampulse_agg_refresh` (10 min), `streampulse_pipeline_health` (5 min). Trigger now: `docker compose exec airflow-scheduler airflow dags trigger streampulse_dbt_pipeline`.

## dbt
```bash
make dbt-test     # or:
docker compose exec airflow-scheduler /home/airflow/dbt_venv/bin/dbt run  --project-dir /opt/dbt --profiles-dir /opt/dbt
docker compose exec airflow-scheduler /home/airflow/dbt_venv/bin/dbt test --project-dir /opt/dbt --profiles-dir /opt/dbt
```
Marts land in schema `analytics`, views in `staging`.

## API
Swagger at `/docs`. Endpoints: `/health`, `/api/overview`, `/api/revenue`, `/api/orders`, `/api/products/top`, `/api/categories`, `/api/countries`, `/api/payments`, `/api/customers`, `/api/events/recent`, `/api/stream/status`. Date filters: `start`, `end` (ISO-8601; default last 24h). Errors: `{"error": {"code", "message", "details"}}`.

## Testing
Full macOS Apple Silicon walkthrough (static / unit / integration / Docker, with exact commands): [docs/testing-macos.md](docs/testing-macos.md).
Quick version: `./scripts/validate.sh` (add `--integration` and/or `--docker`). It prints PASS / FAIL / SKIP per stage; SKIP means *not executed*.

## Verification status
See [docs/audit.md](docs/audit.md) for the full audit and exact verification scope.
- **Verified locally**: Python `compileall`, shell syntax (`bash -n`), YAML parsing, `ruff check .`, unit/contract/API/Spark `pytest` suite (`tests/unit`, `backend/tests`, `tests/integration/test_spark_validation.py`, `tests/integration/test_spark_streaming_plan.py`), `frontend/package-lock.json` (`./scripts/lock-frontend.sh`, `npm ci`, `eslint`, `tsc --noEmit`, `vitest`, `vite build`), and PostgreSQL 14 checks (`app.migrate`, `tests/integration/test_postgres_persistence.py`, Airflow DQ/reconciliation SQL, and FastAPI endpoints against live Postgres).
- **Verified in GitHub Actions**: lint, unit and API tests, Spark plan and PostgreSQL integration tests, frontend checks, and Docker image builds.
- **Not executed yet**: the full multi-container stack (`docker compose up -d --build`), the live Kafka round trip (`tests/integration/test_kafka_roundtrip.py`) and dbt inside Airflow.

## Resource usage (laptop / MacBook Air M2)
Container memory limits total ≈ 4.9 GB (Spark 1.5 GB, Kafka 0.75 GB, Airflow 2 × 0.75 GB, Postgres 0.5 GB, rest small). Give Docker Desktop ≥ 6 GB. To run without Airflow (saves ≈ 1.5 GB): `docker compose up -d --build $(docker compose config --services | grep -v airflow)`. All images are multi-arch (arm64 native). Lower `GEN_RATE` for less load.

## Troubleshooting
- **Spark container restarts**: first start needs internet for the Kafka connector; check `docker compose logs spark-streaming`.
- **Dashboard empty**: wait ~30 s after start; check Streaming Monitor and `docker compose logs data-generator`.
- **Airflow login fails**: re-run `docker compose up airflow-init`.
- **Port in use**: change `*_PORT` in `.env`.
- **Reset everything**: `make reset`.

## Future improvements
Spark on a real cluster (`SPARK_MASTER`), Schema Registry/Avro, Alembic, auth on the API, dbt-backed API endpoints, Great Expectations, Prometheus/Grafana, Kubernetes manifests.
