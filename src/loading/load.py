"""Load validated records into staging, join weather, build the mart (Phases 3 and 5).

All steps drop-and-recreate their tables, so running the DAG twice gives the same
result (idempotent) instead of duplicating rows.
"""
from __future__ import annotations

import json
import logging

import pandas as pd

from src import config, db

log = logging.getLogger(__name__)

STAGING_COLUMNS = {
    "collisions": [
        "collision_index", "collision_year", "collision_date", "collision_ts", "collision_hour_utc", "hour", "weekday",
        "month", "year", "is_weekend", "latitude", "longitude", "cell_id", "cell_lat", "cell_lon", "police_force",
        "police_force_label", "local_authority_ons_district", "collision_severity", "severity_label", "is_fatal",
        "is_ksi", "number_of_vehicles", "number_of_casualties", "speed_limit", "first_road_class",
        "first_road_class_label", "road_type", "road_type_label", "junction_detail", "junction_detail_label",
        "light_conditions", "light_conditions_label", "weather_conditions", "weather_conditions_label",
        "road_surface_conditions", "road_surface_conditions_label", "urban_or_rural_area", "urban_or_rural_area_label",
    ],
    "vehicles": [
        "collision_index", "vehicle_reference", "vehicle_type", "vehicle_type_label", "sex_of_driver",
        "sex_of_driver_label", "age_of_driver", "age_band_of_driver", "age_band_of_driver_label",
    ],
    "casualties": [
        "collision_index", "vehicle_reference", "casualty_reference", "casualty_class", "casualty_class_label",
        "sex_of_casualty", "sex_of_casualty_label", "age_of_casualty", "casualty_severity", "casualty_severity_label",
        "casualty_type", "casualty_type_label",
    ],
}


def load_staging(engine=None, frames: dict[str, pd.DataFrame] | None = None) -> dict:
    """Validated parquet (or given frames) -> staging tables, then the weather join."""
    engine = engine or db.get_engine()
    db.ensure_schemas(engine)
    db.run_sql_file(config.SQL_DIR / "staging" / "01_tables.sql", engine)
    counts = {}
    for d, cols in STAGING_COLUMNS.items():
        df = frames[d] if frames else pd.read_parquet(config.INTERIM_DIR / f"{d}_valid.parquet")
        if d == "collisions":
            df = df.copy()
            df["collision_date"] = pd.to_datetime(df["collision_date"]).dt.date
        counts[d] = db.copy_df(df, f"staging.{d}", engine, cols)
        log.info("staging.%s: %d rows", d, counts[d])
    db.run_sql_file(config.SQL_DIR / "staging" / "02_collision_weather.sql", engine)
    matched = db.query_df(
        "SELECT count(*) AS total, count(*) FILTER (WHERE weather_matched) AS matched,"
        " count(visibility) AS with_visibility FROM staging.collision_weather", engine
    ).iloc[0]
    counts["weather_matched"] = int(matched["matched"])
    counts["weather_total"] = int(matched["total"])
    counts["weather_with_visibility"] = int(matched["with_visibility"])
    log.info("Weather matched for %d of %d collisions", counts["weather_matched"], counts["weather_total"])
    (config.REPORTS_DIR / "staging_counts.json").write_text(json.dumps(counts, indent=2))
    return counts


def build_mart(engine=None) -> None:
    """Create dimensions, facts and indexes (sql/dimensions, sql/facts)."""
    engine = engine or db.get_engine()
    db.run_sql_file(config.SQL_DIR / "schemas" / "01_mart_reset.sql", engine)
    db.run_sql_dir(config.SQL_DIR / "dimensions", engine)
    db.run_sql_dir(config.SQL_DIR / "facts", engine)


def refresh_kpi_views(engine=None) -> None:
    """(Re)create the KPI and hotspot views (sql/marts)."""
    db.run_sql_dir(config.SQL_DIR / "marts", engine or db.get_engine())
