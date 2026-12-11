# Engineering audit

## Bugs found and fixed
| # | Bug | Fix |
|---|---|---|
| 1 | Unknown routes / 405 returned FastAPI's default `{"detail": ...}` instead of the structured error. Starlette raises *its own* `HTTPException` for routing errors; the handler was registered only for the FastAPI subclass. | `backend/app/errors.py`: handler registered for `starlette.exceptions.HTTPException` (covers both), preserves headers (e.g. `Allow`). Regression tests added (404, 405, both exception classes, 500). |
| 2 | Stock updates could be silently dropped: inventory writes were guarded by `products.updated_at`, which any later view/order event advanced. | New migration `V003` adds `stock_updated_at`; sink guards on it. Postgres regression test added. |
| 3 | A `category='unknown'` event could overwrite a real product category. | Upsert keeps existing category when incoming is `unknown`. |
| 4 | Country codes were not upper-cased in the fact path while aggregates were. | Normalised in the Spark batch function. |
| 5 | DLQ consumer reconnect result was discarded (stale connection reused). | `persist()` returns the live connection. |
| 6 | `create_topics([])` could raise when all topics already exist. | Early return. |
| 7 | `.env.example` Fernet placeholder contained quotes/semicolons that break env-file parsing. | Simple placeholder + comment. |
| 8 | Airflow image was built three times; heavy default footprint (≈ 6.1 GB limits). | Shared `image:`; 1 web worker, 1 parsing process; Spark 1.5 GB, Kafka 0.75 GB, Airflow 0.75 GB each (≈ 4.9 GB total); Spark UI disabled. |
| 9 | Ruff would flag `timezone.utc` (UP017) and an ambiguous variable name in a test. | Config/test adjusted. |
| 10 | Frontend Dockerfile always used `npm install`. | Uses `npm ci` when a lockfile exists. |

## New automated checks
`tests/unit/test_contracts.py` (11 tests): migrations <-> ORM models <-> Spark sink columns <-> refresh SQL <-> generator fields <-> dbt sources/staging/refs <-> DQ SQL tables <-> frontend routes <-> TS types vs Pydantic schemas. Mutation-checked: injected inconsistencies are detected.

## Verified locally after initial authoring
- **Spark**: `tests/integration/test_spark_validation.py` and `tests/integration/test_spark_streaming_plan.py` ran and passed on `pyspark==3.5.3` + Java 17 (confirming Spark accepts `withWatermark` -> `dropDuplicatesWithinWatermark` -> single windowed aggregation in `update` mode and removes duplicates).
- **Frontend**: `frontend/package-lock.json` generated and verified via `./scripts/lock-frontend.sh`; `npm ci`, `eslint`, `tsc --noEmit`, `vitest` (15 tests), and `vite build` all passed.
- **PostgreSQL**: `backend/app/migrate.py` (`V001`–`V003` + idempotency), `tests/integration/test_postgres_persistence.py` (4 tests), Airflow `dq_checks.py` / `refresh_aggregates.sql`, and all FastAPI endpoints verified against PostgreSQL 14.

## Still needs Docker / live stack run
- Image builds (`apache/spark:3.5.3-python3`, `apache/kafka:3.8.0`, `apache/airflow:2.10.2-python3.11`, `backend`, `frontend`, `data-generator`) and `docker compose --env-file .env.example config -q`.
- Full end-to-end runtime (`docker compose up -d --build`), `tests/integration/test_kafka_roundtrip.py`, `dbt run` / `dbt test` inside Airflow, and CI workflow runs.

## Final repair pass
- **Airflow init**: logic in `airflow/init.sh` (`set -euo pipefail`) validates the Fernet key, runs `airflow db migrate`, and creates the admin only if absent (no error-swallowing `|| true`).
- **Fernet**: dependency-free generation via `openssl rand -base64 32 | tr '+/' '-_'` in `scripts/init-env.sh`.
- **CI**: least-privilege `permissions`, `concurrency`, timeouts, explicit lockfile guard (`frontend/package-lock.json` now present), shell-syntax step, per-service image build matrix, and `tsc --noEmit`.
- **Spark**: `prepare_stream()` extracted so `tests/integration/test_spark_streaming_plan.py` exercises the real `withWatermark` → `dropDuplicatesWithinWatermark` → windowed aggregation (`update` mode) on a `rate` source.
