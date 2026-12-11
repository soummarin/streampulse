#!/usr/bin/env bash
# One-shot Airflow initialisation. Every failure is fatal: no `|| true` anywhere.
set -euo pipefail

: "${AIRFLOW_ADMIN_USER:?AIRFLOW_ADMIN_USER is not set}"
: "${AIRFLOW_ADMIN_PASSWORD:?AIRFLOW_ADMIN_PASSWORD is not set}"

# Fail early and clearly on a bad Fernet key (placeholder, wrong length, bad encoding).
python - <<'PY'
import os, sys
from cryptography.fernet import Fernet
key = os.environ.get("AIRFLOW__CORE__FERNET_KEY", "")
try:
    Fernet(key.encode())
except Exception as exc:
    sys.exit(f"ERROR: AIRFLOW_FERNET_KEY in .env is not a valid Fernet key ({exc}).\n"
             "Run ./scripts/init-env.sh or see README 'Environment configuration'.")
PY

echo "Applying Airflow metadata migrations..."
airflow db migrate            # a failure here aborts the script (set -e)

# Idempotent admin creation: ask Airflow which users exist instead of ignoring errors.
# (Command substitution under `set -e` aborts if the listing itself fails.)
users="$(airflow users list -o plain)"
if printf '%s\n' "$users" | awk -v u="$AIRFLOW_ADMIN_USER" '$2 == u { found = 1 } END { exit !found }'; then
  echo "Admin user '$AIRFLOW_ADMIN_USER' already exists - leaving it unchanged."
else
  echo "Creating admin user '$AIRFLOW_ADMIN_USER'..."
  airflow users create --username "$AIRFLOW_ADMIN_USER" --password "$AIRFLOW_ADMIN_PASSWORD" \
    --firstname Admin --lastname User --role Admin --email admin@example.com
fi
echo "Airflow initialisation complete."
