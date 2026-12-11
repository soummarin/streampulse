# Testing StreamPulse on macOS (Apple Silicon)

Every command below runs natively on arm64; all images used are multi-arch. Steps are grouped by what they actually prove —
**static checks** (no code runs), **unit tests** (pure Python/JS, no services), **integration tests** (real Postgres / Spark),
**Docker execution** (the whole stack). Only a step you ran and that exited 0 counts as passed.

## 0. One-time setup
```bash
brew install --cask docker                     # Docker Desktop for Apple Silicon; start it once
# Docker Desktop → Settings → Resources → Memory ≥ 6 GB
brew install node@20 python@3.11 openjdk@17
export PATH="/opt/homebrew/opt/node@20/bin:$PATH"
export JAVA_HOME="/opt/homebrew/opt/openjdk@17" PATH="/opt/homebrew/opt/openjdk@17/bin:$PATH"   # Spark tests only
cd streampulse
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements-dev.txt pyyaml==6.0.2 pyspark==3.5.3
```

## 1. Secrets and lockfile
```bash
./scripts/init-env.sh          # creates .env with random passwords + a valid Fernet key (never overwrites)
./scripts/lock-frontend.sh     # generates frontend/package-lock.json and proves `npm ci` accepts it
git add frontend/package-lock.json   # CI requires it
```
Manual Fernet key (no Python packages needed): `openssl rand -base64 32 | tr '+/' '-_'`.

## 2. Static checks + unit tests (no Docker needed)
```bash
ruff check .                                   # static
docker compose --env-file .env.example config -q   # static (config validation)
pytest -ra                                     # unit + contract + backend API tests (integration tests auto-skip)
cd frontend && npm ci && npm run lint && npm run typecheck && npm test && npm run build && cd ..
```
Or all of the above with a PASS/FAIL/SKIP summary: `./scripts/validate.sh`

## 3. Integration tests
```bash
./scripts/validate.sh --integration
```
This starts only Postgres, creates a throw-away database `sp_test` (your real data is never truncated), applies the migrations to it,
then runs `tests/integration/test_postgres_persistence.py`, `test_spark_validation.py` and `test_spark_streaming_plan.py`
(the last one starts the real dedup → window-aggregation query in update mode; ~25 s). Kafka round trip (optional):
publish the broker port temporarily, then `TEST_KAFKA_BOOTSTRAP=localhost:9092 pytest tests/integration/test_kafka_roundtrip.py`.

## 4. Docker execution (whole stack)
```bash
./scripts/validate.sh --docker       # builds, starts, polls /health endpoints, waits 60 s, asserts processed_total > 0
# or manually:
docker compose up -d --build
docker compose ps
docker compose logs -f spark-streaming     # first start downloads the Kafka connector (needs internet)
open http://localhost:3000                 # dashboard
open http://localhost:8080                 # Airflow (user/password from .env)
docker compose exec airflow-scheduler airflow dags unpause streampulse_dbt_pipeline
make dbt-test
```
Stop: `docker compose down` · wipe volumes: `docker compose down -v`.
If you started the stack before `airflow` DB creation existed: `docker compose down -v` once (the Airflow database is created on first Postgres init).
