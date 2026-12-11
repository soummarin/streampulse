"""Data quality checks on the operational tables. Runs every 15 minutes.

Each check records a row in pipeline_health_checks; the final task fails the DAG run (visible in
the UI, triggers retries/alerts) if any check exceeded its threshold.
"""
from __future__ import annotations

import logging
from datetime import datetime

from airflow.decorators import dag, task
from dq_checks import CHECKS
from streampulse_common import DEFAULT_ARGS, hook, record_check

log = logging.getLogger(__name__)


@dag(dag_id="streampulse_data_quality", schedule="*/15 * * * *", start_date=datetime(2024, 1, 1),
     catchup=False, max_active_runs=1, default_args=DEFAULT_ARGS, tags=["streampulse", "quality"],
     doc_md=__doc__)
def data_quality():
    @task
    def run_checks() -> list[str]:
        failures = []
        for name, sql, limit in CHECKS:
            value = int(hook().get_first(sql)[0] or 0)
            status = "ok" if value <= limit else "fail"
            log.info("check %s -> %s (value=%s, limit=%s)", name, status, value, limit)
            record_check(f"dq:{name}", status, f"value={value} limit={limit}")
            if status == "fail":
                failures.append(f"{name}={value}")
        return failures

    @task
    def assert_clean(failures: list[str]) -> None:
        if failures:
            raise ValueError(f"Data quality checks failed: {', '.join(failures)}")

    assert_clean(run_checks())


data_quality()
