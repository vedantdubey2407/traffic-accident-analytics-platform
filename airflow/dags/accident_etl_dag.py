"""accident_etl_dag - the whole pipeline as one Airflow DAG.

ingest_dft -> ingest_weather -> clean -> validate -> load_staging -> build_mart
          -> refresh_kpi_views -> data_quality_report

* Each task calls one function from src/pipeline.py (the same code you can run by hand).
* Idempotent: raw/staging/mart tables are dropped-and-rebuilt or truncated-and-reloaded,
  downloads and weather calls are cached on disk, so a rerun never duplicates data.
* Retries: transient failures (network, rate limits) are retried automatically.
* Schedule: None = run on demand (the DfT data is released once a year). Change to
  "@monthly" if you want it to refresh automatically.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

log = logging.getLogger(__name__)

default_args = {
    "owner": "vedant",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
}


def _run(step: str, **context):
    # Imported inside the task so the scheduler can parse the DAG quickly.
    from src import pipeline

    log.info("Running step %s (run_id=%s)", step, context["run_id"])
    if step == "validate":
        result = pipeline.STEPS[step](run_id=context["run_id"])
    else:
        result = pipeline.STEPS[step]()
    log.info("Step %s finished: %s", step, result)
    return result if isinstance(result, (dict, list, str, int, float, type(None))) else None


with DAG(
    dag_id="accident_etl_dag",
    description="UK road-safety + Open-Meteo weather -> PostGIS star schema",
    default_args=default_args,
    start_date=datetime(2025, 1, 1),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    tags=["road-safety", "etl", "postgis"],
) as dag:
    steps = ["ingest_dft", "ingest_weather", "clean", "validate", "load_staging", "build_mart",
             "refresh_kpi_views", "data_quality_report"]
    tasks = []
    for s in steps:
        t = PythonOperator(
            task_id=s,
            python_callable=_run,
            op_kwargs={"step": s},
            # The weather fetch can take hours on the free API tier.
            execution_timeout=timedelta(hours=12) if s == "ingest_weather" else timedelta(hours=1),
            retries=5 if s == "ingest_weather" else default_args["retries"],
        )
        tasks.append(t)
    for upstream, downstream in zip(tasks, tasks[1:]):
        upstream >> downstream
