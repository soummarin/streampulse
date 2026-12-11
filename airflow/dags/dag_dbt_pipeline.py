"""Batch transformation: freshness gate -> dbt run -> dbt test -> aggregate reconciliation.

Runs hourly. dbt reads the operational tables written by Spark and builds the `staging`
views and `analytics` marts. `dbt test` failures fail the DAG run.
"""
from __future__ import annotations

from datetime import datetime

from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator
from dq_checks import FRESHNESS_FAIL_S, FRESHNESS_SQL
from streampulse_common import DBT_BIN, DBT_DIR, DEFAULT_ARGS, SQL_DIR, hook

DBT = f"{DBT_BIN} --no-use-colors"
FLAGS = f"--project-dir {DBT_DIR} --profiles-dir {DBT_DIR}"


@dag(dag_id="streampulse_dbt_pipeline", schedule="@hourly", start_date=datetime(2024, 1, 1),
     catchup=False, max_active_runs=1, default_args=DEFAULT_ARGS, tags=["streampulse", "dbt"],
     doc_md=__doc__)
def dbt_pipeline():
    @task
    def check_source_has_data() -> None:
        row = hook().get_first("SELECT COUNT(*) FROM orders")
        if not row or row[0] == 0:
            raise ValueError("orders table is empty - is the streaming job running?")

    @task
    def check_source_freshness() -> None:
        lag = float(hook().get_first(FRESHNESS_SQL)[0])
        if lag > FRESHNESS_FAIL_S * 6:  # batch tolerates 30 min of staleness, then refuses to build
            raise ValueError(f"processed_events is {lag:.0f}s stale")

    dbt_run = BashOperator(task_id="dbt_run", bash_command=f"{DBT} run {FLAGS}",
                           env={"POSTGRES_HOST": "{{ conn.streampulse_pg.host }}",
                                "POSTGRES_PORT": "{{ conn.streampulse_pg.port }}",
                                "POSTGRES_USER": "{{ conn.streampulse_pg.login }}",
                                "POSTGRES_PASSWORD": "{{ conn.streampulse_pg.password }}",
                                "POSTGRES_DB": "{{ conn.streampulse_pg.schema }}"},
                           append_env=True)
    dbt_test = BashOperator(task_id="dbt_test", bash_command=f"{DBT} test {FLAGS}",
                            env=dbt_run.env, append_env=True)

    @task
    def refresh_aggregates() -> None:
        sql = (SQL_DIR / "refresh_aggregates.sql").read_text()
        hook().run(sql, parameters={"hours": 3}, autocommit=True)

    [check_source_has_data(), check_source_freshness()] >> dbt_run >> dbt_test >> refresh_aggregates()


dbt_pipeline()
