"""Cleaning and standardisation (Phase 3).

Plain English, for each dataset:
  * keep only the columns we use and give them stable names (columns.py)
  * trim whitespace, drop exact duplicate rows
  * convert numbers and codes to proper numeric types
  * decode coded fields to labels using the DfT data guide (lookups.py);
    -1 / blank / "unknown"-style codes all become the single label "Unknown"
  * collisions only: build a timestamp, hour, weekday, month, year and a UTC hour
    (for the weather join), and snap coordinates to a weather grid cell
The output is written to data/interim/*.parquet for the validation step.
"""
from __future__ import annotations

import json
import logging

import numpy as np
import pandas as pd

from src import config, db
from src.geospatial.grid import add_grid_columns
from src.transformation.columns import select_canonical
from src.transformation.lookups import SEVERITY_FALLBACK, UNKNOWN, Lookup, decode

log = logging.getLogger(__name__)

COLLISION_CODED = ["police_force", "road_type", "junction_detail", "light_conditions", "weather_conditions",
                   "road_surface_conditions", "urban_or_rural_area", "first_road_class", "day_of_week"]
VEHICLE_CODED = ["vehicle_type", "sex_of_driver", "age_band_of_driver"]
CASUALTY_CODED = ["casualty_class", "sex_of_casualty", "casualty_type"]


def _to_int(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").round().astype("Int64")


def _strip(df: pd.DataFrame) -> pd.DataFrame:
    for c in df.columns:
        if df[c].dtype == object or str(df[c].dtype) == "string":
            df[c] = df[c].astype("string").str.strip().replace("", pd.NA)
    return df


def _decode_all(df: pd.DataFrame, mapping: dict, fields: list[str], lookup: Lookup, dataset: str) -> pd.DataFrame:
    for f in fields:
        df[f] = _to_int(df[f])
        labels = lookup.labels(dataset, mapping.get(f) or f, f)
        if not labels:
            log.warning("[%s] no data-guide labels found for %s", dataset, f)
        df[f"{f}_label"] = decode(df[f], labels)
    return df


def parse_date(s: pd.Series) -> pd.Series:
    """DfT uses dd/mm/yyyy; some extracts use ISO yyyy-mm-dd. Unparseable -> NaT."""
    d = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    return d.fillna(iso)


def parse_hour(s: pd.Series) -> pd.Series:
    """'17:42' -> 17. Invalid or missing times -> <NA>."""
    t = pd.to_datetime(s, format="%H:%M", errors="coerce")
    return t.dt.hour.astype("Int64")


def clean_collisions(raw: pd.DataFrame, lookup: Lookup, cell_deg: float | None = None) -> tuple[pd.DataFrame, dict]:
    cell_deg = cell_deg or config.WEATHER_GRID_DEG
    df, mapping = select_canonical(raw, "collisions")
    df = _strip(df)
    n_in = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    stats = {"rows_in": n_in, "exact_duplicates_removed": n_in - len(df), "column_mapping": mapping}

    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    for c in ["collision_year", "collision_severity", "number_of_vehicles", "number_of_casualties"]:
        df[c] = _to_int(df[c])

    sev_labels = lookup.labels("collisions", mapping["collision_severity"], "collision_severity",
                               "accident_severity") or SEVERITY_FALLBACK
    df["severity_label"] = decode(df["collision_severity"], sev_labels)
    df["is_fatal"] = (df["collision_severity"] == 1).astype("boolean")
    df["is_ksi"] = df["collision_severity"].isin([1, 2]).astype("boolean")

    # Speed limit is a number, not a code; -1 and 99 mean missing.
    df["speed_limit"] = _to_int(df["speed_limit"])
    df.loc[~df["speed_limit"].isin([20, 30, 40, 50, 60, 70]), "speed_limit"] = pd.NA

    df = _decode_all(df, mapping, COLLISION_CODED, lookup, "collisions")
    df["local_authority_ons_district"] = df["local_authority_ons_district"].astype("string")

    # ---- dates and times
    df["collision_date"] = parse_date(df["date"])
    df["hour"] = parse_hour(df["time"])
    ts = df["collision_date"] + pd.to_timedelta(df["hour"].astype("float"), unit="h")
    df["collision_ts"] = ts  # local (UK) time, hour precision
    df["year"] = df["collision_date"].dt.year.astype("Int64")
    df["month"] = df["collision_date"].dt.month.astype("Int64")
    df["weekday"] = df["collision_date"].dt.day_name().astype("string")
    df["is_weekend"] = df["collision_date"].dt.dayofweek.isin([5, 6]).astype("boolean")
    df.loc[df["collision_date"].isna(), "is_weekend"] = pd.NA
    # UTC hour for the weather join (DfT times are UK local time).
    # Clock-change edge cases: the repeated autumn hour is read as GMT; a time inside the skipped
    # spring hour (01:xx on the BST start day) is also read as GMT, i.e. the same UTC hour.
    local = ts.dt.tz_localize("Europe/London", ambiguous=np.zeros(len(ts), dtype=bool), nonexistent="NaT")
    utc = local.dt.tz_convert("UTC").dt.tz_localize(None)
    gap = utc.isna() & ts.notna()
    utc = utc.where(~gap, ts)
    df["collision_hour_utc"] = utc.dt.floor("h")

    # ---- weather grid cell (only meaningful for valid coordinates; validation isolates the rest)
    df = add_grid_columns(df, cell_deg)
    df = df.drop(columns=["date"]).rename(columns={"time": "time_text"})
    stats["rows_out"] = len(df)
    return df, stats


def clean_vehicles(raw: pd.DataFrame, lookup: Lookup) -> tuple[pd.DataFrame, dict]:
    df, mapping = select_canonical(raw, "vehicles")
    df = _strip(df)
    n_in = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    df["vehicle_reference"] = _to_int(df["vehicle_reference"])
    df["age_of_driver"] = _to_int(df["age_of_driver"])
    df = _decode_all(df, mapping, VEHICLE_CODED, lookup, "vehicles")
    return df, {"rows_in": n_in, "exact_duplicates_removed": n_in - len(df), "rows_out": len(df), "column_mapping": mapping}


def clean_casualties(raw: pd.DataFrame, lookup: Lookup) -> tuple[pd.DataFrame, dict]:
    df, mapping = select_canonical(raw, "casualties")
    df = _strip(df)
    n_in = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    for c in ["vehicle_reference", "casualty_reference", "age_of_casualty", "casualty_severity"]:
        df[c] = _to_int(df[c])
    sev = lookup.labels("casualties", mapping["casualty_severity"], "casualty_severity") or SEVERITY_FALLBACK
    df["casualty_severity_label"] = decode(df["casualty_severity"], sev)
    df = _decode_all(df, mapping, CASUALTY_CODED, lookup, "casualties")
    return df, {"rows_in": n_in, "exact_duplicates_removed": n_in - len(df), "rows_out": len(df), "column_mapping": mapping}


def run_clean(engine=None) -> dict:
    """Airflow entry point: raw.* tables -> data/interim/*_clean.parquet."""
    engine = engine or db.get_engine()
    lookup = Lookup(db.query_df("SELECT table_name, field_name, code, label FROM raw.data_guide", engine))
    results = {}
    for name, fn in [("collisions", clean_collisions), ("vehicles", clean_vehicles), ("casualties", clean_casualties)]:
        raw = db.query_df(f"SELECT * FROM raw.{name}", engine)
        log.info("Cleaning %s (%d rows)", name, len(raw))
        clean, stats = fn(raw, lookup)
        clean.to_parquet(config.INTERIM_DIR / f"{name}_clean.parquet", index=False)
        results[name] = stats
        log.info("%s: %s", name, {k: v for k, v in stats.items() if k != "column_mapping"})
    (config.REPORTS_DIR / "cleaning_stats.json").write_text(json.dumps(results, indent=2, default=str))
    return results
