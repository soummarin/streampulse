"""Pipeline health: freshness of the streaming job and DLQ growth. Runs every 5 minutes.

Results land in pipeline_health_checks (history) and are surfaced by the API's streaming status.
"""
from __future__ import annotations

from datetime import datetime

from airflow.decorators import dag, task
from dq_checks import FRESHNESS_SQL, classify_freshness
from streampulse_common import DEFAULT_ARGS, hook, record_check


@dag(dag_id="streampulse_pipeline_health", schedule="*/5 * * * *", start_date=datetime(2024, 1, 1),
     catchup=False, max_active_runs=1, default_args=DEFAULT_ARGS, tags=["streampulse", "health"],
     doc_md=__doc__)
def pipeline_health():
    @task
    def streaming_freshness() -> str:
        lag = float(hook().get_first(FRESHNESS_SQL)[0])
        status = classify_freshness(lag)
        record_check("streaming_freshness", status, f"lag_seconds={lag:.0f}")
        return status

    @task
    def dlq_growth() -> None:
        n = int(hook().get_first(
            "SELECT COUNT(*) FROM invalid_events WHERE received_at > now() - interval '5 minutes'")[0])
        record_check("dlq_growth", "warn" if n > 500 else "ok", f"invalid_last_5m={n}")

    @task(trigger_rule="all_done")
    def fail_if_stalled(status: str) -> None:
        if status == "fail":
            raise RuntimeError("Streaming pipeline is stalled (no events processed for >5 minutes)")

    fail_if_stalled(streaming_freshness())
    dlq_growth()


pipeline_health()
