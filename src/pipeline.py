"""Every pipeline step as a plain function, runnable without Airflow.

The Airflow DAG calls exactly these functions. Running them by hand is handy while
developing on Windows:

    python -m src.pipeline all                # whole pipeline
    python -m src.pipeline ingest_weather     # a single step
    python -m src.pipeline ingest_weather --max-cells 5   # quick weather smoke test
"""
from __future__ import annotations

import argparse
import json
import logging

from src import config, db
from src.ingestion.dft import ingest_dft
from src.ingestion.weather import ingest_weather
from src.loading.load import build_mart, load_staging, refresh_kpi_views
from src.transformation.clean import run_clean
from src.validation.validate import run_validation, write_reports

log = logging.getLogger(__name__)


def data_quality_report(engine=None) -> dict:
    """Rebuild the DQ report from the latest run stored in dq.rule_results (source of truth)."""
    engine = engine or db.get_engine()
    results = db.query_df(
        "SELECT * FROM dq.rule_results WHERE run_id = (SELECT run_id FROM dq.rule_results ORDER BY run_ts DESC LIMIT 1)"
        " ORDER BY rule_id", engine)
    results["pass_rate"] = results["pass_rate"].astype(float)
    summary = json.loads((config.REPORTS_DIR / "data_quality_summary.json").read_text())
    summary.update({
        "run_id": results["run_id"].iloc[0],
        "total_checks": int(results["total_records"].sum()),
        "passed_checks": int(results["passed"].sum()),
        "failed_checks": int(results["failed"].sum()),
        "overall_pass_rate": float(results["passed"].sum() / results["total_records"].sum()),
    })
    order = {"collisions": 0, "vehicles": 1, "casualties": 2}
    results = results.sort_values(["dataset", "rule_id"], key=lambda s: s.map(order) if s.name == "dataset" else s)
    write_reports(results, summary)
    return summary


STEPS = {
    "ingest_dft": ingest_dft,
    "ingest_weather": ingest_weather,
    "clean": run_clean,
    "validate": run_validation,
    "load_staging": load_staging,
    "build_mart": build_mart,
    "refresh_kpi_views": refresh_kpi_views,
    "data_quality_report": data_quality_report,
}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("step", choices=[*STEPS, "all"])
    p.add_argument("--max-cells", type=int, default=None, help="limit weather cells (smoke test only)")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    steps = list(STEPS) if args.step == "all" else [args.step]
    for s in steps:
        log.info("=== %s ===", s)
        if s == "ingest_weather":
            STEPS[s](max_cells=args.max_cells)
        else:
            STEPS[s]()


if __name__ == "__main__":
    main()
