"""Run the 15 rules, log rejected records and write the data-quality report (Phase 4).

Plain English:
  * Every rule is evaluated on every record of its dataset.
  * A record that fails ANY rule of its dataset is rejected: it is written to
    dq.rejected_records and data/rejected/<dataset>_rejected.csv (one line per
    failed rule, with the reason) and does NOT go to staging or the mart.
    This is how invalid geo-coordinates are isolated before reporting.
  * Overall pass rate = sum of passed checks / sum of checks over all 15 rules
                      = sum(passed_r) / sum(total_r)   for r = 1..15
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

import pandas as pd

from src import config, db
from src.validation.rules import GEO_RULE_IDS, RULES, Rule

log = logging.getLogger(__name__)

KEY_COLUMNS = {
    "collisions": ["collision_index"],
    "vehicles": ["collision_index", "vehicle_reference"],
    "casualties": ["collision_index", "vehicle_reference", "casualty_reference"],
}


def evaluate(df: pd.DataFrame, rules: list[Rule], ctx: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (results_per_rule, pass_matrix) where pass_matrix has one bool column per rule."""
    matrix = pd.DataFrame(index=df.index)
    rows = []
    for r in rules:
        ok = r.check(df, ctx).reindex(df.index).fillna(False).astype(bool)
        matrix[r.rule_id] = ok
        total, passed = len(ok), int(ok.sum())
        rows.append({"rule_id": r.rule_id, "dataset": r.dataset, "rule_name": r.name, "description": r.description,
                     "total_records": total, "passed": passed, "failed": total - passed,
                     "pass_rate": round(passed / total, 6) if total else None})
    return pd.DataFrame(rows), matrix


def overall_pass_rate(results: pd.DataFrame) -> float:
    return float(results["passed"].sum() / results["total_records"].sum())


def rejected_rows(df: pd.DataFrame, matrix: pd.DataFrame, rules: list[Rule], dataset: str, run_id: str) -> pd.DataFrame:
    out = []
    keys = KEY_COLUMNS[dataset]
    for r in rules:
        bad = df[~matrix[r.rule_id]]
        if bad.empty:
            continue
        key = bad[keys].astype("string").fillna("NULL").agg("|".join, axis=1)
        record_json = bad.astype("string").apply(lambda row: json.dumps(row.dropna().to_dict()), axis=1)
        out.append(pd.DataFrame({"run_id": run_id, "dataset": dataset, "record_key": key, "rule_id": r.rule_id,
                                 "rule_name": r.name, "reason": f"Failed: {r.description}",
                                 "record_json": record_json}))
    cols = ["run_id", "dataset", "record_key", "rule_id", "rule_name", "reason", "record_json"]
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=cols)


def validate_frames(frames: dict[str, pd.DataFrame], run_id: str, ctx: dict | None = None):
    """Pure (no DB) validation of the three cleaned frames. Used by the pipeline and tests."""
    ctx = dict(ctx or {})
    ctx.setdefault("collision_ids", set(frames["collisions"]["collision_index"].dropna()))
    all_results, valid, rejected = [], {}, []
    for dataset in ("collisions", "vehicles", "casualties"):
        df = frames[dataset]
        rules = [r for r in RULES if r.dataset == dataset]
        results, matrix = evaluate(df, rules, ctx)
        all_results.append(results)
        keep = matrix.all(axis=1)
        valid[dataset] = df[keep].reset_index(drop=True)
        rejected.append(rejected_rows(df, matrix, rules, dataset, run_id))
        if dataset == "collisions":
            geo_bad = int((~matrix[list(GEO_RULE_IDS)].all(axis=1)).sum())
            ctx["geo_invalid_isolated"] = geo_bad
        log.info("%s: %d valid, %d rejected", dataset, int(keep.sum()), int((~keep).sum()))
    results = pd.concat(all_results, ignore_index=True)
    results.insert(0, "run_id", run_id)
    summary = {
        "run_id": run_id,
        "rules": len(results),
        "total_checks": int(results["total_records"].sum()),
        "passed_checks": int(results["passed"].sum()),
        "failed_checks": int(results["failed"].sum()),
        "overall_pass_rate": overall_pass_rate(results),
        "records_in": {d: len(frames[d]) for d in frames},
        "records_valid": {d: len(valid[d]) for d in valid},
        "geo_invalid_isolated": ctx.get("geo_invalid_isolated", 0),
    }
    return results, valid, pd.concat(rejected, ignore_index=True), summary


def write_reports(results: pd.DataFrame, summary: dict) -> None:
    config.REPORTS_DIR.mkdir(exist_ok=True)
    results.to_csv(config.REPORTS_DIR / "data_quality_report.csv", index=False)
    (config.REPORTS_DIR / "data_quality_summary.json").write_text(json.dumps(summary, indent=2))
    lines = [
        "# Data Quality Report",
        "",
        f"Run id: `{summary['run_id']}`",
        "",
        "| Rule | Dataset | Name | Total | Passed | Failed | Pass rate |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for r in results.itertuples():
        rate = f"{r.pass_rate * 100:.4f}%" if r.pass_rate is not None else "n/a"
        lines.append(f"| {r.rule_id} | {r.dataset} | {r.rule_name} | {r.total_records:,} | {r.passed:,} | {r.failed:,} | {rate} |")
    lines += [
        "",
        "## Overall pass rate",
        "",
        "```",
        "overall pass rate = sum(passed checks over all 15 rules) / sum(total checks over all 15 rules)",
        f"                  = {summary['passed_checks']:,} / {summary['total_checks']:,}",
        f"                  = {summary['overall_pass_rate'] * 100:.4f}%",
        "```",
        "",
        "## Records kept vs rejected",
        "",
        "| Dataset | Records in | Valid (to staging) | Rejected |",
        "|---|---:|---:|---:|",
    ]
    for d, n in summary["records_in"].items():
        v = summary["records_valid"][d]
        lines.append(f"| {d} | {n:,} | {v:,} | {n - v:,} |")
    lines += ["", f"Collisions isolated for invalid geo-coordinates (rules C03/C04): "
                  f"**{summary['geo_invalid_isolated']:,}**. They are kept in `dq.rejected_records` and never reach the mart.", ""]
    (config.REPORTS_DIR / "data_quality.md").write_text("\n".join(lines), encoding="utf-8")


def run_validation(engine=None, run_id: str | None = None) -> dict:
    """Airflow entry point: interim *_clean.parquet -> *_valid.parquet + dq tables + reports."""
    engine = engine or db.get_engine()
    run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    frames = {d: pd.read_parquet(config.INTERIM_DIR / f"{d}_clean.parquet") for d in ("collisions", "vehicles", "casualties")}
    results, valid, rejected, summary = validate_frames(frames, run_id)

    for d, df in valid.items():
        df.to_parquet(config.INTERIM_DIR / f"{d}_valid.parquet", index=False)
    for d in ("collisions", "vehicles", "casualties"):
        rejected[rejected["dataset"] == d].drop(columns=["record_json"]).to_csv(
            config.REJECTED_DIR / f"{d}_rejected.csv", index=False)

    db.ensure_schemas(engine)
    safe_id = run_id.replace("'", "''")
    db.run_sql(f"DELETE FROM dq.rule_results WHERE run_id = '{safe_id}'; TRUNCATE dq.rejected_records;", engine)
    db.copy_df(results[["run_id", "rule_id", "dataset", "rule_name", "description", "total_records", "passed", "failed",
                        "pass_rate"]], "dq.rule_results", engine)
    db.copy_df(rejected, "dq.rejected_records", engine)
    write_reports(results, summary)
    log.info("Overall pass rate %.4f%% (%d/%d checks)", summary["overall_pass_rate"] * 100,
             summary["passed_checks"], summary["total_checks"])
    return summary
