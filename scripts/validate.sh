#!/usr/bin/env bash
# Staged local validation. Each stage is labelled with its category and reports PASS / FAIL / SKIP.
# Nothing is reported as PASS unless its command actually ran and exited 0.
#   ./scripts/validate.sh                  static + unit + frontend + compose config
#   ./scripts/validate.sh --integration    + Postgres/Spark integration tests (needs Docker, pyspark, Java 17)
#   ./scripts/validate.sh --docker         + build and start the full stack, probe the API/UI
set -uo pipefail
cd "$(dirname "$0")/.."
if [ -x .venv/bin/python ]; then
  PY="$PWD/.venv/bin/python"
  export PATH="$PWD/.venv/bin:$PATH"
elif command -v python3.11 >/dev/null 2>&1; then
  PY="$(command -v python3.11)"
else
  PY="$(command -v python3)"
fi
RUN_INT=0; RUN_DOCKER=0
for a in "$@"; do case "$a" in --integration) RUN_INT=1;; --docker) RUN_DOCKER=1;; *) echo "unknown flag $a"; exit 2;; esac; done

RESULTS=(); FAILED=0
have() { command -v "$1" >/dev/null 2>&1; }
stage() {  # stage <category> <name> <command...>
  local cat="$1" name="$2"; shift 2
  echo; echo "=== [$cat] $name"
  if "$@"; then RESULTS+=("PASS  [$cat] $name"); else RESULTS+=("FAIL  [$cat] $name"); FAILED=1; fi
}
skip() { RESULTS+=("SKIP  [$1] $2 ($3)"); echo; echo "=== [$1] $2 -> SKIPPED: $3"; }
wait_http() {  # wait_http <url> <timeout_s>
  local t=0; until curl -fsS -o /dev/null "$1" 2>/dev/null; do t=$((t+5)); [ $t -ge "$2" ] && { echo "timeout waiting for $1"; return 1; }; sleep 5; done
}

# ---------------------------------------------------------------- static checks
stage static "python compileall" "$PY" -m compileall -q backend data-generator kafka spark airflow tests infrastructure
stage static "shell syntax" bash -c 'for f in scripts/*.sh airflow/init.sh spark/entrypoint.sh infrastructure/postgres/*.sh; do bash -n "$f" || exit 1; done'
if "$PY" -c "import yaml" 2>/dev/null; then
  stage static "YAML parses (compose, CI, dbt)" "$PY" -c "
import yaml,glob
for f in ['docker-compose.yml','.github/workflows/ci.yml','dbt/dbt_project.yml','dbt/profiles.yml']+glob.glob('dbt/models/**/*.yml',recursive=True): yaml.safe_load(open(f))"
else skip static "YAML parses" "pyyaml not installed"; fi
if have ruff; then stage static "ruff" ruff check .; else skip static "ruff" "ruff not installed (pip install ruff)"; fi

# ---------------------------------------------------------------- unit tests
export PYTHONPATH="$PWD:$PWD/data-generator:$PWD/backend:$PWD/airflow/dags"
if "$PY" -c "import pytest" 2>/dev/null; then
  stage unit "pytest (unit + contract + backend API; integration auto-skips)" "$PY" -m pytest -ra -q
else
  stage unit "unittest fallback: tests/unit (stdlib only; backend API tests NOT run)" bash -c "for f in tests/unit/test_*.py; do \"$PY\" -m unittest -q \"\$f\" || exit 1; done"
  skip unit "backend API tests (backend/tests)" "pytest/fastapi not installed"
fi

# ---------------------------------------------------------------- frontend
if have npm && [ -f frontend/package-lock.json ]; then
  stage frontend "npm ci"            bash -c 'cd frontend && npm ci --no-audit --no-fund'
  stage frontend "eslint"            bash -c 'cd frontend && npm run -s lint'
  stage frontend "tsc typecheck"     bash -c 'cd frontend && npm run -s typecheck'
  stage frontend "vitest"            bash -c 'cd frontend && npm test --silent'
  stage frontend "vite build"        bash -c 'cd frontend && npm run -s build'
else skip frontend "npm ci / lint / typecheck / test / build" "npm missing or frontend/package-lock.json missing (run ./scripts/lock-frontend.sh)"; fi

# ---------------------------------------------------------------- docker config
if have docker && docker compose version >/dev/null 2>&1; then
  stage compose "docker compose config" docker compose --env-file .env.example config -q
else skip compose "docker compose config" "docker CLI or daemon not available"; fi

# ---------------------------------------------------------------- integration
if [ "$RUN_INT" = 1 ]; then
  if have docker && docker compose version >/dev/null 2>&1 && "$PY" -c "import pytest,psycopg2" 2>/dev/null; then
    [ -f .env ] || ./scripts/init-env.sh >/dev/null
    set -a; . ./.env; set +a
    stage integration "start postgres" docker compose up -d --wait postgres
    stage integration "create throwaway DB sp_test" bash -c 'docker compose exec -T postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "DROP DATABASE IF EXISTS sp_test" -c "CREATE DATABASE sp_test"'
    stage integration "migrate sp_test" docker compose run --rm -e POSTGRES_DB=sp_test db-migrate
    export TEST_DATABASE_DSN="host=localhost port=$POSTGRES_PORT dbname=sp_test user=$POSTGRES_USER password=$POSTGRES_PASSWORD"
    stage integration "pytest postgres persistence" "$PY" -m pytest -ra -q tests/integration/test_postgres_persistence.py
  else skip integration "postgres persistence" "needs a running docker daemon + pytest + psycopg2"; fi
  if "$PY" -c "import pyspark" 2>/dev/null && have java; then
    stage integration "pytest spark validation + streaming plan" "$PY" -m pytest -ra -q tests/integration/test_spark_validation.py tests/integration/test_spark_streaming_plan.py
  else skip integration "spark tests" "needs pyspark==3.5.3 and Java 17"; fi
fi

# ---------------------------------------------------------------- full stack
if [ "$RUN_DOCKER" = 1 ]; then
  if have docker; then
    [ -f .env ] || ./scripts/init-env.sh >/dev/null
    set -a; . ./.env; set +a
    stage docker "build + start stack" docker compose up -d --build
    stage docker "API /health (waits up to 10 min)" bash -c "$(declare -f wait_http); wait_http http://localhost:${API_PORT}/health 600 && curl -fsS http://localhost:${API_PORT}/health"
    stage docker "UI serves index" bash -c "$(declare -f wait_http); wait_http http://localhost:${FRONTEND_PORT}/ 120"
    stage docker "Airflow /health (waits up to 5 min)" bash -c "$(declare -f wait_http); wait_http http://localhost:${AIRFLOW_PORT}/health 300"
    stage docker "airflow-init exited 0" bash -c 'test "$(docker inspect -f "{{.State.ExitCode}}" "$(docker compose ps -aq airflow-init)")" = 0'
    echo "waiting 60s for events to flow..."; sleep 60
    stage docker "API sees streamed data (processed_total > 0)" bash -c "curl -fsS http://localhost:${API_PORT}/api/stream/status | \"$PY\" -c 'import sys,json; d=json.load(sys.stdin); print(d[\"status\"], d[\"processed_total\"]); sys.exit(0 if d[\"processed_total\"]>0 else 1)'"
  else skip docker "full stack" "docker not available"; fi
fi

echo; echo "================ SUMMARY ================"
printf '%s\n' "${RESULTS[@]}"
echo "(SKIP = NOT executed. Only PASS lines were actually run and succeeded.)"
exit $FAILED
