#!/usr/bin/env bash
# Create .env from .env.example with freshly generated secrets.
# Safe to re-run: a non-empty .env is never overwritten.
# An empty .env (created when a previous run failed before writing) is recreated.
# Works on macOS (LibreSSL openssl) and Linux; needs only bash, openssl, awk.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f .env.example ]; then
  echo "ERROR: .env.example is missing next to docker-compose.yml." >&2
  exit 1
fi

if [ -s .env ]; then
  echo ".env already exists - not overwriting."
  exit 0
fi

if [ -e .env ]; then
  echo "Removing empty .env left by a failed initialisation."
  rm -f .env
fi

hex()    { openssl rand -hex 16; }
fernet() { openssl rand -base64 32 | tr '+/' '-_' | tr -d '\n'; }

PG="$(hex)" AF="$(hex)" FK="$(fernet)" SK="$(openssl rand -hex 32)"

decoded="$(printf '%s' "$FK" | tr '_-' '/+' | openssl base64 -d -A | wc -c | tr -d '[:space:]')"
if [ "$decoded" != "32" ] || [ "${#FK}" != "44" ]; then
  echo "ERROR: generated AIRFLOW_FERNET_KEY is invalid (len=${#FK}, decoded_bytes=${decoded})." >&2
  exit 1
fi

tmp="$(mktemp "${TMPDIR:-/tmp}/streampulse-env.XXXXXX")"
cleanup() { rm -f "$tmp"; }
trap cleanup EXIT
awk -v pg="$PG" -v af="$AF" -v fk="$FK" -v sk="$SK" '
  /^POSTGRES_PASSWORD=/       { print "POSTGRES_PASSWORD=" pg; next }
  /^AIRFLOW_ADMIN_PASSWORD=/  { print "AIRFLOW_ADMIN_PASSWORD=" af; next }
  /^AIRFLOW_FERNET_KEY=/      { print "AIRFLOW_FERNET_KEY=" fk; next }
  /^AIRFLOW_SECRET_KEY=/      { print "AIRFLOW_SECRET_KEY=" sk; next }
  { print }' .env.example > "$tmp"
mv "$tmp" .env
trap - EXIT
chmod 600 .env
echo "Created .env (Airflow admin password: $AF). Keep it private - .env is git-ignored."
