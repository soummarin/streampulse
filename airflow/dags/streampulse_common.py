"""Shared helpers for StreamPulse DAGs."""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from airflow.providers.postgres.hooks.postgres import PostgresHook

CONN_ID = "streampulse_pg"
DBT_DIR = "/opt/dbt"
DBT_BIN = "/home/airflow/dbt_venv/bin/dbt"
SQL_DIR = Path(__file__).parent / "sql"

DEFAULT_ARGS = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=1),
    "retry_exponential_backoff": True,
    "execution_timeout": timedelta(minutes=20),
}


def hook() -> PostgresHook:
    return PostgresHook(postgres_conn_id=CONN_ID)


def record_check(name: str, status: str, detail: str) -> None:
    hook().run("INSERT INTO pipeline_health_checks (check_name, status, detail) VALUES (%s,%s,%s)",
               parameters=(name, status, detail[:500]))
