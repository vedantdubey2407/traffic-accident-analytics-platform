"""Phase 7: what drives accident severity? Every number here is computed with SQL on the mart.

Outputs
  reports/results.md      - all final numbers (the ONLY source for README/resume figures)
  reports/results.json    - the same numbers, machine-readable
  reports/figures/*.png   - charts

Run:  python -m analysis.severity_drivers
"""
from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

from src import config, db  # noqa: E402

log = logging.getLogger(__name__)
MIN_N = config.MIN_GROUP_N

GROUPINGS = {
    # name: (view, label column, order by)
    "hour": ("mart.v_severity_by_hour", "hour_label", "hour"),
    "time_band": ("mart.v_severity_by_time_band", "time_band", "time_band"),
    "weekday": ("mart.v_severity_by_weekday", "weekday_name", "iso_weekday"),
    "weather_condition": ("mart.v_severity_by_weather", "weather_condition", "fatal_rate DESC"),
    "road_type": ("mart.v_severity_by_road_type", "road_type", "fatal_rate DESC"),
    "road_surface": ("mart.v_severity_by_surface", "road_surface", "fatal_rate DESC"),
    "light_condition": ("mart.v_severity_by_light", "light_condition", "fatal_rate DESC"),
    "speed_limit": ("mart.v_severity_by_speed_limit", "speed_limit", "speed_limit"),
    "urban_rural": ("mart.v_severity_by_urban_rural", "urban_or_rural", "fatal_rate DESC"),
}


# ------------------------------------------------------------------ statistics helpers
def two_proportion_test(x1: int, n1: int, x2: int, n2: int) -> dict:
    """Two-sided two-proportion z-test plus a 2x2 chi-square test (group vs rest)."""
    p1, p2 = x1 / n1, x2 / n2
    pooled = (x1 + x2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    z = (p1 - p2) / se if se > 0 else float("nan")
    p_z = 2 * stats.norm.sf(abs(z)) if se > 0 else float("nan")
    chi2, p_chi, _, _ = stats.chi2_contingency([[x1, n1 - x1], [x2, n2 - x2]], correction=False)
    return {"z": z, "p_value_z": p_z, "chi2": float(chi2), "p_value_chi2": float(p_chi)}


def compare_group(where_sql: str, label: str, overall: dict, engine=None) -> dict:
    """Fatal/KSI rate of a subgroup vs the overall average and vs everyone else."""
    q = f"""
        SELECT count(*) FILTER (WHERE {where_sql})                   AS n_g,
               count(*) FILTER (WHERE ({where_sql}) AND f.is_fatal)  AS fatal_g,
               count(*) FILTER (WHERE ({where_sql}) AND f.is_ksi)    AS ksi_g,
               count(*)                                              AS n_all,
               count(*) FILTER (WHERE f.is_fatal)                    AS fatal_all
        FROM mart.fact_collisions f
        JOIN mart.dim_time t USING (time_key)
        JOIN mart.dim_weather_condition w USING (weather_condition_key)
        JOIN mart.dim_light_condition l USING (light_condition_key)
        JOIN mart.dim_road r USING (road_key)
    """
    row = db.query_df(q, engine).iloc[0].astype(int)
    n_g, fatal_g, ksi_g = row["n_g"], row["fatal_g"], row["ksi_g"]
    n_rest, fatal_rest = row["n_all"] - n_g, row["fatal_all"] - fatal_g
    out = {
        "label": label, "where": where_sql, "n": int(n_g), "n_fatal": int(fatal_g),
        "fatal_rate": fatal_g / n_g if n_g else None, "ksi_rate": ksi_g / n_g if n_g else None,
        "overall_fatal_rate": overall["fatal_rate"],
        "rest_fatal_rate": fatal_rest / n_rest if n_rest else None,
    }
    if n_g and n_rest:
        out["ratio_vs_overall"] = out["fatal_rate"] / overall["fatal_rate"]
        out["ratio_vs_rest"] = out["fatal_rate"] / out["rest_fatal_rate"] if out["rest_fatal_rate"] else None
        out["test_vs_rest"] = two_proportion_test(int(fatal_g), int(n_g), int(fatal_rest), int(n_rest))
    return out


def grouped(view: str, label: str, order: str, engine=None) -> pd.DataFrame:
    df = db.query_df(f"SELECT * FROM {view} ORDER BY {order}", engine)
    for c in ("fatal_rate", "ksi_rate"):
        df[c] = df[c].astype(float)
    df["enough_data"] = df["n_collisions"] >= MIN_N
    return df


def weather_api_effect(engine=None) -> dict:
    """Does Open-Meteo precipitation / visibility / wind / temperature change the fatal rate?"""
    out = {}
    buckets = {
        "precipitation": """CASE WHEN precipitation_mm IS NULL THEN NULL
                                 WHEN precipitation_mm = 0 THEN '1 dry (0 mm/h)'
                                 WHEN precipitation_mm < 1 THEN '2 light (<1 mm/h)'
                                 ELSE '3 heavy (>=1 mm/h)' END""",
        "visibility": """CASE WHEN visibility_m IS NULL THEN NULL
                              WHEN visibility_m < 1000 THEN '1 <1 km'
                              WHEN visibility_m < 5000 THEN '2 1-5 km'
                              ELSE '3 >=5 km' END""",
        "wind": """CASE WHEN wind_speed_kmh IS NULL THEN NULL
                        WHEN wind_speed_kmh < 20 THEN '1 <20 km/h'
                        WHEN wind_speed_kmh < 40 THEN '2 20-40 km/h'
                        ELSE '3 >=40 km/h' END""",
        "temperature": """CASE WHEN temperature_c IS NULL THEN NULL
                               WHEN temperature_c <= 0 THEN '1 freezing (<=0 C)'
                               WHEN temperature_c < 10 THEN '2 cold (0-10 C)'
                               ELSE '3 mild/warm (>=10 C)' END""",
    }
    for name, expr in buckets.items():
        df = db.query_df(f"""
            SELECT {expr} AS bucket, count(*) AS n_collisions,
                   count(*) FILTER (WHERE is_fatal) AS n_fatal,
                   avg(is_fatal::int)::float AS fatal_rate, avg(is_ksi::int)::float AS ksi_rate
            FROM mart.fact_collisions WHERE weather_matched
            GROUP BY 1 HAVING {expr} IS NOT NULL ORDER BY 1""", engine)
        if df.empty:
            out[name] = {"available": False}
            continue
        first, last = df.iloc[0], df.iloc[-1]
        res = {"available": True, "table": df.to_dict("records")}
        if len(df) >= 2 and first["n_collisions"] and last["n_collisions"]:
            res["test_first_vs_last"] = two_proportion_test(int(first["n_fatal"]), int(first["n_collisions"]),
                                                            int(last["n_fatal"]), int(last["n_collisions"]))
        out[name] = res
    return out


# ------------------------------------------------------------------ charts
def bar_chart(df: pd.DataFrame, x: str, title: str, fname: str, overall: float) -> None:
    d = df[df["enough_data"]]
    fig, ax = plt.subplots(figsize=(10, 4.5))
    labels = ["Unknown" if pd.isna(v) else (str(int(v)) if isinstance(v, float) else str(v)) for v in d[x]]
    ax.bar(labels, d["fatal_rate"] * 100, color="#3b6ea5")
    ax.axhline(overall * 100, color="#c0392b", linestyle="--", linewidth=1.2, label=f"overall {overall:.2%}")
    ax.set_ylabel("Fatal rate (% of collisions)")
    ax.set_title(title)
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    plt.xticks(rotation=45, ha="right")
    fig.tight_layout()
    fig.savefig(config.FIGURES_DIR / fname, dpi=130)
    plt.close(fig)


def monthly_chart(engine=None) -> None:
    df = db.query_df("SELECT * FROM mart.v_monthly_trend ORDER BY month_start", engine)
    fig, ax1 = plt.subplots(figsize=(10, 4.5))
    ax1.plot(pd.to_datetime(df["month_start"]), df["n_collisions"], color="#3b6ea5")
    ax1.set_ylabel("Collisions per month")
    ax2 = ax1.twinx()
    ax2.plot(pd.to_datetime(df["month_start"]), df["fatal_rate"].astype(float) * 100, color="#c0392b")
    ax2.set_ylabel("Fatal rate (%)", color="#c0392b")
    ax1.set_title("Monthly collisions and fatal rate")
    fig.tight_layout()
    fig.savefig(config.FIGURES_DIR / "monthly_trend.png", dpi=130)
    plt.close(fig)


# ------------------------------------------------------------------ report
def pct(x) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x * 100:.2f}%"


def fmt_p(p) -> str:
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return "n/a"
    return "< 1e-300" if p == 0 else f"{p:.2e}"


def collect(engine=None) -> dict:
    engine = engine or db.get_engine()
    res: dict = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "min_group_n": MIN_N}

    res["raw_counts"] = {t: int(db.scalar(f"SELECT count(*) FROM raw.{t}", engine))
                         for t in ("collisions", "vehicles", "casualties")}
    res["raw_counts"]["total"] = sum(res["raw_counts"].values())
    yr = db.query_df("SELECT min(year) AS y0, max(year) AS y1 FROM mart.dim_date d "
                     "JOIN mart.fact_collisions f USING (date_key)", engine).iloc[0]
    res["years"] = [int(yr["y0"]), int(yr["y1"])]
    res["mart_counts"] = {t: int(db.scalar(f"SELECT count(*) FROM mart.{t}", engine))
                          for t in ("fact_collisions", "fact_vehicles", "fact_casualties")}

    dq = json.loads((config.REPORTS_DIR / "data_quality_summary.json").read_text())
    res["data_quality"] = dq
    wstats_path = config.REPORTS_DIR / "weather_fetch_stats.json"
    res["weather_fetch"] = json.loads(wstats_path.read_text()) if wstats_path.exists() else {}
    res["weather_fetch"].pop("failed_cells", None)

    ov = db.query_df("SELECT * FROM mart.v_kpi_overall", engine).iloc[0]
    overall = {k: (float(ov[k]) if "rate" in k else int(ov[k])) for k in ov.index}
    overall["weather_match_rate"] = overall["n_weather_matched"] / overall["n_collisions"]
    res["overall"] = overall

    tables = {}
    for name, (view, label, order) in GROUPINGS.items():
        df = grouped(view, label, order, engine)
        tables[name] = df
        res.setdefault("groups", {})[name] = df.to_dict("records")

    res["late_night"] = compare_group("t.hour BETWEEN 0 AND 4", "Late night 00:00-04:59", overall, engine)
    res["late_night_incl_05"] = compare_group("t.hour BETWEEN 0 AND 5", "Late night 00:00-05:59 (sensitivity)",
                                              overall, engine)
    res["fog_mist"] = compare_group("w.is_fog_or_mist", "Fog or mist (police-recorded)", overall, engine)
    res["dark_no_lighting"] = compare_group("l.light_condition ILIKE 'Darkness - no lighting%'",
                                            "Darkness, no street lighting", overall, engine)
    res["high_speed_roads"] = compare_group("r.speed_limit >= 60", "Speed limit 60-70 mph", overall, engine)
    res["low_speed_roads"] = compare_group("r.speed_limit <= 30", "Speed limit 20-30 mph", overall, engine)
    res["weather_api"] = weather_api_effect(engine)

    hs = db.query_df("SELECT * FROM mart.v_hotspots_density LIMIT 10", engine)
    res["top_hotspots"] = hs.to_dict("records")

    # charts
    bar_chart(tables["hour"], "hour_label", "Fatal rate by hour of day", "fatal_rate_by_hour.png", overall["fatal_rate"])
    bar_chart(tables["time_band"], "time_band", "Fatal rate by time band", "fatal_rate_by_time_band.png", overall["fatal_rate"])
    bar_chart(tables["weather_condition"], "weather_condition", "Fatal rate by weather condition",
              "fatal_rate_by_weather.png", overall["fatal_rate"])
    bar_chart(tables["light_condition"], "light_condition", "Fatal rate by light condition",
              "fatal_rate_by_light.png", overall["fatal_rate"])
    bar_chart(tables["speed_limit"], "speed_limit", "Fatal rate by speed limit (mph)",
              "fatal_rate_by_speed_limit.png", overall["fatal_rate"])
    monthly_chart(engine)
    return res


def finding_line(g: dict) -> str:
    t = g.get("test_vs_rest", {})
    return (f"**{g['label']}**: fatal rate {pct(g['fatal_rate'])} vs overall {pct(g['overall_fatal_rate'])} "
            f"-> **{g.get('ratio_vs_overall', float('nan')):.2f}x** the average "
            f"({(g.get('ratio_vs_rest') or float('nan')):.2f}x all other collisions); n = {g['n']:,}, "
            f"fatal = {g['n_fatal']:,}; two-proportion z = {t.get('z', float('nan')):.2f}, "
            f"p = {fmt_p(t.get('p_value_z'))}; chi-square p = {fmt_p(t.get('p_value_chi2'))}.")


def write_markdown(res: dict) -> str:
    o, dq, rc, wf = res["overall"], res["data_quality"], res["raw_counts"], res["weather_fetch"]
    L = ["# Results", "", f"_Generated {res['generated_at']} by `python -m analysis.severity_drivers`. "
         "Every number below is computed from the database; nothing is typed in by hand._", ""]
    L += ["## Data volume", "",
          f"- Raw DfT records: **{rc['total']:,}** = {rc['collisions']:,} collisions + {rc['vehicles']:,} vehicles "
          f"+ {rc['casualties']:,} casualties",
          f"- Years covered: {res['years'][0]}-{res['years'][1]}",
          f"- In the mart after validation: {res['mart_counts']['fact_collisions']:,} collisions, "
          f"{res['mart_counts']['fact_vehicles']:,} vehicles, {res['mart_counts']['fact_casualties']:,} casualties", ""]
    L += ["## Data quality", "",
          f"- Rules: {dq['rules']}; overall pass rate = {dq['passed_checks']:,} / {dq['total_checks']:,} = "
          f"**{dq['overall_pass_rate'] * 100:.4f}%**",
          f"- Collisions isolated for invalid geo-coordinates: **{dq['geo_invalid_isolated']:,}**",
          "- Full table: `reports/data_quality.md`", ""]
    L += ["## Weather enrichment (Open-Meteo)", ""]
    if wf:
        L += [f"- Grid: {wf.get('grid_deg')} deg cells; cells with collisions: {wf.get('grid_cells', 0):,}; "
              f"API calls this run: {wf.get('api_calls', 0):,}; cache hits: {wf.get('cache_hits', 0):,}; "
              f"hourly weather rows: {wf.get('weather_rows', 0):,}",
              f"- Variables returned by the API: {', '.join(wf.get('variables_returned', [])) or 'n/a'}"]
    L += [f"- Collisions matched to weather: **{o['n_weather_matched']:,} of {o['n_collisions']:,} "
          f"({pct(o['weather_match_rate'])})**", ""]
    L += ["## Overall severity", "",
          f"- Fatal rate: **{pct(o['fatal_rate'])}** ({o['n_fatal']:,} fatal collisions)",
          f"- KSI rate (killed or seriously injured): **{pct(o['ksi_rate'])}** ({o['n_ksi']:,})",
          f"- Casualties in mart collisions: {o['n_casualties']:,}", ""]

    findings = [res["late_night"], res["fog_mist"], res["dark_no_lighting"], res["high_speed_roads"]]
    L += ["## Top 5 findings", ""]
    for i, g in enumerate(findings, 1):
        L.append(f"{i}. {finding_line(g)}")
    wa = res["weather_api"]
    precip, vis = wa.get("precipitation", {}), wa.get("visibility", {})
    parts = []
    for name, d in (("precipitation", precip), ("visibility", vis)):
        if d.get("available") and len(d["table"]) >= 2:
            a, b = d["table"][0], d["table"][-1]
            t = d.get("test_first_vs_last", {})
            parts.append(f"{name}: {a['bucket'][2:]} {pct(a['fatal_rate'])} (n={a['n_collisions']:,}) vs "
                         f"{b['bucket'][2:]} {pct(b['fatal_rate'])} (n={b['n_collisions']:,}), p = {fmt_p(t.get('p_value_z'))}")
        else:
            parts.append(f"{name}: not available from the API for this period")
    L.append(f"5. **Open-Meteo weather at the collision hour** - " + "; ".join(parts) + ".")
    L += ["", f"Sensitivity: defining late night as 00:00-05:59 gives {pct(res['late_night_incl_05']['fatal_rate'])} "
          f"({res['late_night_incl_05'].get('ratio_vs_overall', float('nan')):.2f}x average).",
          f"Low-speed roads (20-30 mph) for contrast: {pct(res['low_speed_roads']['fatal_rate'])}.", ""]

    L += ["## Rates by group", "", f"Groups with fewer than {MIN_N:,} collisions are marked `*` and excluded from charts.", ""]
    for name, rows in res["groups"].items():
        label = GROUPINGS[name][1]
        L += [f"### {name.replace('_', ' ').title()}", "", "| Group | Collisions | Fatal rate | KSI rate |", "|---|---:|---:|---:|"]
        for r in rows:
            star = "" if r["enough_data"] else " *"
            L.append(f"| {r[label]}{star} | {int(r['n_collisions']):,} | {pct(r['fatal_rate'])} | {pct(r['ksi_rate'])} |")
        L.append("")
    L += ["## Open-Meteo weather buckets (matched collisions only)", ""]
    for name, d in wa.items():
        if not d.get("available"):
            L.append(f"- {name}: not available\n")
            continue
        L += [f"### {name}", "", "| Bucket | Collisions | Fatal rate | KSI rate |", "|---|---:|---:|---:|"]
        L += [f"| {r['bucket'][2:]} | {int(r['n_collisions']):,} | {pct(r['fatal_rate'])} | {pct(r['ksi_rate'])} |"
              for r in d["table"]]
        L.append("")
    L += ["## Top 10 density hotspots (0.05 deg cells)", "", "| Lat | Lon | Collisions | Fatal rate | KSI rate | Police force |",
          "|---:|---:|---:|---:|---:|---|"]
    L += [f"| {h['cell_lat']:.2f} | {h['cell_lon']:.2f} | {int(h['n_collisions']):,} | {pct(float(h['fatal_rate']))} | "
          f"{pct(float(h['ksi_rate']))} | {h['top_police_force']} |" for h in res["top_hotspots"]]
    L += ["", "Charts: `reports/figures/`.", ""]
    return "\n".join(L)


def main(engine=None) -> dict:
    res = collect(engine)
    (config.REPORTS_DIR / "results.json").write_text(json.dumps(res, indent=2, default=str))
    md = write_markdown(res)
    (config.REPORTS_DIR / "results.md").write_text(md, encoding="utf-8")
    print(md[:2500])
    return res


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
