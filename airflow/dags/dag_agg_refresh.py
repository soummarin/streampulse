"""Reconcile streaming aggregates every 10 minutes.

Spark closes a window once the watermark passes it; events arriving later are stored in
processed_events but missing from agg_minute_facts. This DAG recomputes the trailing 3 hours
from processed_events so dashboards converge on the exact numbers.
"""
from __future__ import annotations

from datetime import datetime

from airflow.decorators import dag, task
from streampulse_common import DEFAULT_ARGS, SQL_DIR, hook, record_check


@dag(dag_id="streampulse_agg_refresh", schedule="*/10 * * * *", start_date=datetime(2024, 1, 1),
     catchup=False, max_active_runs=1, default_args=DEFAULT_ARGS, tags=["streampulse", "aggregates"],
     doc_md=__doc__)
def agg_refresh():
    @task
    def refresh(hours: int = 3) -> int:
        hook().run((SQL_DIR / "refresh_aggregates.sql").read_text(),
                   parameters={"hours": hours}, autocommit=True)
        n = hook().get_first("SELECT COUNT(*) FROM agg_minute_facts")[0]
        record_check("agg_refresh", "ok", f"rows={n}")
        return int(n)

    refresh()


agg_refresh()
