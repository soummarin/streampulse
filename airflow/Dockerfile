FROM apache/airflow:2.10.2-python3.11
USER airflow
# dbt lives in its own virtualenv to avoid dependency conflicts with Airflow's pinned packages.
RUN python -m venv /home/airflow/dbt_venv \
 && /home/airflow/dbt_venv/bin/pip install --no-cache-dir dbt-core==1.8.7 dbt-postgres==1.8.2
