#!/bin/sh
# Runs once on first container start: separate metadata database for Airflow.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-SQL
  SELECT 'CREATE DATABASE ${AIRFLOW_DB:-airflow}'
  WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${AIRFLOW_DB:-airflow}')\gexec
SQL
