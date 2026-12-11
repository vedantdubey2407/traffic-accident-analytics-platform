"""Phase 9: turn reports/results.json into resume bullets and interview answers.

Only numbers from results.json are used, so the resume can never drift from the data.

Run (after analysis.severity_drivers):  python -m analysis.resume_and_interview
Outputs: reports/resume_bullets.md, reports/interview_prep.md
"""
from __future__ import annotations

import json

from src import config


def k(n: int) -> str:
    """513801 -> '514K', 2103887 -> '2.1M'."""
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{round(n / 1e3):,}K"


def p(x: float, nd: int = 1) -> str:
    return f"{x * 100:.{nd}f}%"


def build(res: dict) -> tuple[str, str]:
    rc, dq, o = res["raw_counts"], res["data_quality"], res["overall"]
    ln, fog = res["late_night"], res["fog_mist"]
    y0, y1 = res["years"]
    pass_rate = dq["overall_pass_rate"] * 100
    pass_txt = f"{pass_rate:.2f}%" if pass_rate < 99.99 else f"{pass_rate:.4f}".rstrip("0").rstrip(".") + "%"

    bullets = [
        f"Built an end-to-end analytics platform integrating **{k(rc['total'])}+ UK road-safety records "
        f"({k(rc['collisions'])} collisions, {k(rc['vehicles'])} vehicles, {k(rc['casualties'])} casualties, {y0}-{y1})** "
        f"with **Open-Meteo historical weather** ({p(o['weather_match_rate'])} of collisions matched) to analyze what drives accident severity.",
        "Designed a **star-schema data mart in PostgreSQL/PostGIS** and orchestrated **multi-stage ETL (ingestion, "
        "cleaning, validation, loading) with Apache Airflow** for automated, idempotent, repeatable reporting.",
        f"Enforced **{dq['rules']} data-quality rules** with a validation report and rejected-record logging, achieving a "
        f"**{pass_txt} pass rate** and isolating {dq['geo_invalid_isolated']:,} collisions with invalid geo-coordinates before reporting.",
        f"Built a **Streamlit dashboard with severity KPIs and hotspot maps**; found **late-night crashes (00:00-05:00) are "
        f"{ln['ratio_vs_overall']:.1f}x more likely to be fatal** than average ({p(ln['fatal_rate'])} vs {p(o['fatal_rate'])}) "
        f"and **fog/mist crashes {fog['ratio_vs_overall']:.1f}x** (both p < 0.001)"
        if ln["test_vs_rest"]["p_value_z"] < 0.001 and fog["test_vs_rest"]["p_value_z"] < 0.001 else
        f"Built a **Streamlit dashboard with severity KPIs and hotspot maps**; found late-night crashes (00:00-05:00) "
        f"{ln['ratio_vs_overall']:.1f}x and fog/mist crashes {fog['ratio_vs_overall']:.1f}x the average fatal rate "
        f"(late-night p = {ln['test_vs_rest']['p_value_z']:.2g}, fog p = {fog['test_vs_rest']['p_value_z']:.2g}).",
    ]
    resume = "\n".join(["# Resume bullets (generated from reports/results.json)", "",
                        *[f"- {b}" for b in bullets], "",
                        "Tech stack: Python, Pandas, SQL, PostgreSQL, PostGIS, Apache Airflow, Streamlit, Plotly, Pytest, Docker, Git", "",
                        "## Old resume vs rebuilt pipeline", "",
                        "| Claim | Old resume | Rebuilt value |", "|---|---|---|",
                        f"| Total records | 2.1M+ | {rc['total']:,} |",
                        f"| Collisions | 513K | {rc['collisions']:,} |",
                        f"| Vehicles | 937K | {rc['vehicles']:,} |",
                        f"| Casualties | 652K | {rc['casualties']:,} |",
                        f"| DQ pass rate | 99.99% | {pass_rate:.4f}% |",
                        f"| Overall fatal rate | 1.5% | {p(o['fatal_rate'], 2)} |",
                        f"| Late-night fatal rate | 3.5% | {p(ln['fatal_rate'], 2)} |",
                        f"| Late-night ratio | 2.4x | {ln['ratio_vs_overall']:.2f}x |",
                        f"| Fog/mist ratio | 1.9x | {fog['ratio_vs_overall']:.2f}x |", ""])

    qa = [
        ("Why a star schema instead of querying the raw CSV tables?",
         f"Analysis questions are 'rate of fatal collisions by X'. One fact table at collision grain "
         f"({res['mart_counts']['fact_collisions']:,} rows) with small dimensions (date, time, weather, light, road, location) "
         "makes every KPI a single join + GROUP BY, keeps labels in one place, and lets the dashboard filter fast."),
        ("What is the grain of fact_collisions and why?",
         "One row per collision. Severity is recorded per collision, so fatal and KSI rates are 'collisions with a fatal "
         "outcome / all collisions'. Casualties and vehicles have their own facts that share the same dimension keys."),
        ("Why snap coordinates to a grid for weather?",
         f"Calling the API per collision would mean {rc['collisions']:,} calls. Weather varies slowly over tens of km, so I "
         f"snap to {res['weather_fetch'].get('grid_deg', 'n/a')} deg cells and fetch each cell's full hourly history once: "
         f"{res['weather_fetch'].get('grid_cells', 'n/a')} cells, cached to disk, then join on (cell, UTC hour). "
         f"{p(o['weather_match_rate'])} of collisions matched."),
        ("How does idempotency work in the DAG?",
         "Raw, staging and mart tables are dropped-and-rebuilt or truncated-and-reloaded each run, downloads and API "
         "responses are cached, and the DQ results are keyed by run id. Running the DAG twice gives identical tables."),
        ("How is the pass rate calculated?",
         f"Sum of passed checks over all {dq['rules']} rules divided by the sum of checks: "
         f"{dq['passed_checks']:,} / {dq['total_checks']:,} = {pass_rate:.4f}%. Each rule is evaluated on every record "
         "of its dataset."),
        ("What happens to bad records?",
         f"Any record failing a rule goes to dq.rejected_records and data/rejected/*.csv with the rule and reason, and is "
         f"excluded from staging and the mart. {dq['geo_invalid_isolated']:,} collisions were isolated for invalid coordinates."),
        ("What does the late-night finding actually mean?",
         f"Of collisions between 00:00 and 04:59, {p(ln['fatal_rate'], 2)} were fatal vs {p(o['fatal_rate'], 2)} overall "
         f"({ln['ratio_vs_overall']:.2f}x; n = {ln['n']:,}). It is about severity given a crash happened, not crash "
         "frequency - fewer crashes happen at night, but they are more often fatal (higher speeds, darkness, fatigue, alcohol "
         "are plausible explanations; this data alone does not prove which)."),
        ("Is the difference statistically significant?",
         f"Two-proportion z-test of the group vs all other collisions: late night z = {ln['test_vs_rest']['z']:.1f}, "
         f"p = {ln['test_vs_rest']['p_value_z']:.2g}; fog/mist z = {fog['test_vs_rest']['z']:.1f}, "
         f"p = {fog['test_vs_rest']['p_value_z']:.2g}. A chi-square test on the 2x2 table agrees. Significance is not causation."),
        ("Why PostGIS?",
         "Geometry columns with a GiST index allow spatial hotspot aggregation (ST_SnapToGrid) and fast map queries "
         "directly in the database, instead of pulling every point into Python."),
        ("What would you improve next?",
         "Use exposure data (traffic volumes) to estimate risk per vehicle-km, add a logistic regression to separate "
         "correlated factors (darkness, speed limit, rural roads), and add incremental loads keyed on collision year."),
    ]
    interview = "\n".join(["# Interview prep (numbers from reports/results.json)", "",
                           *[f"**{i}. {q}**\n\n{a}\n" for i, (q, a) in enumerate(qa, 1)]])
    return resume, interview


def main() -> None:
    res = json.loads((config.REPORTS_DIR / "results.json").read_text())
    resume, interview = build(res)
    (config.REPORTS_DIR / "resume_bullets.md").write_text(resume, encoding="utf-8")
    (config.REPORTS_DIR / "interview_prep.md").write_text(interview, encoding="utf-8")
    print(resume)


if __name__ == "__main__":
    main()
