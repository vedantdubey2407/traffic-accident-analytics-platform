"""Fetch Open-Meteo historical hourly weather once per grid cell and load raw.weather_hourly.

Plain English:
  1. Find the grid cells that actually contain collisions (src/geospatial/grid.py).
  2. For each cell, make ONE archive-API call covering the full period (e.g. 2021-2025),
     hourly, in UTC. The JSON response is cached to data/cache/open_meteo/ so a rerun
     (or a crash halfway through) never refetches a cell it already has.
  3. Be polite: sleep between calls, retry with exponential backoff on errors and
     wait longer on HTTP 429 (rate limited).
  4. Load every cached cell into raw.weather_hourly (truncate + reload = idempotent).

Note on the free tier: Open-Meteo counts a long multi-variable request as several
"calls" (it weights by number of variables and length of the period), and the free
tier has minute/hour/day limits. With many cells the first fetch can take several
hours or need more than one day; the cache means you can simply rerun until done.
"""
from __future__ import annotations

import gzip
import json
import logging
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pandas as pd
import requests

from src import config, db
from src.geospatial.grid import add_grid_columns

log = logging.getLogger(__name__)


@dataclass
class FetchStats:
    grid_deg: float
    grid_cells: int = 0
    api_calls: int = 0
    cache_hits: int = 0
    failed_cells: list[str] = field(default_factory=list)
    weather_rows: int = 0
    variables_returned: list[str] = field(default_factory=list)


def collision_cells(engine=None, cell_deg: float | None = None) -> pd.DataFrame:
    """Grid cells (centre lat/lon) that contain at least one collision with valid GB coordinates."""
    cell_deg = cell_deg or config.WEATHER_GRID_DEG
    pts = db.query_df("SELECT latitude, longitude FROM raw.collisions", engine)
    pts["latitude"] = pd.to_numeric(pts["latitude"], errors="coerce")
    pts["longitude"] = pd.to_numeric(pts["longitude"], errors="coerce")
    ok = pts["latitude"].between(config.GB_LAT_MIN, config.GB_LAT_MAX) & pts["longitude"].between(
        config.GB_LON_MIN, config.GB_LON_MAX
    )
    pts = add_grid_columns(pts[ok], cell_deg)
    cells = (
        pts.groupby(["cell_id", "cell_lat", "cell_lon"]).size().rename("n_collisions").reset_index()
        .sort_values("n_collisions", ascending=False)  # busiest cells first
    )
    return cells.reset_index(drop=True)


def _cache_path(cell: str, start: str, end: str, deg: float) -> Path:
    return config.WEATHER_CACHE_DIR / f"{cell}_{start}_{end}_g{deg}.json.gz"


def _request(params: dict, max_attempts: int = 6) -> dict:
    """GET with retries. Waits longer on 429 (rate limit) than on other transient errors."""
    delay = 10.0
    for attempt in range(1, max_attempts + 1):
        try:
            r = requests.get(config.OPEN_METEO_URL, params=params, timeout=120)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 400:
                # e.g. a variable not available for this model -> let the caller adapt
                raise ValueError(f"400 from Open-Meteo: {r.text[:300]}")
            wait = max(delay, 60.0) if r.status_code == 429 else delay
            log.warning("HTTP %s (attempt %d/%d), sleeping %.0fs: %s", r.status_code, attempt, max_attempts, wait, r.text[:200])
        except requests.RequestException as e:
            wait = delay
            log.warning("Request error (attempt %d/%d), sleeping %.0fs: %s", attempt, max_attempts, wait, e)
        time.sleep(wait)
        delay = min(delay * 2, 900)  # exponential backoff capped at 15 minutes
    raise RuntimeError("Open-Meteo request failed after retries")


def fetch_cell(cell_id: str, lat: float, lon: float, start: str, end: str, deg: float, stats: FetchStats) -> dict:
    path = _cache_path(cell_id, start, end, deg)
    if path.exists():
        stats.cache_hits += 1
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)

    variables = list(config.WEATHER_VARIABLES)
    params = {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
              "hourly": ",".join(variables), "timezone": "GMT"}
    try:
        data = _request(params)
    except ValueError as e:
        if "visibility" in str(e).lower():
            log.warning("visibility not available from the archive API - retrying without it")
            params["hourly"] = ",".join(v for v in variables if v != "visibility")
            data = _request(params)
        else:
            raise
    stats.api_calls += 1
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(data, f)
    time.sleep(config.WEATHER_SLEEP_SECONDS)
    return data


def response_to_frame(cell_id: str, data: dict) -> pd.DataFrame:
    hourly = data.get("hourly", {})
    df = pd.DataFrame(hourly)
    if df.empty:
        return df
    df = df.rename(columns={"time": "time_utc"})
    df["time_utc"] = pd.to_datetime(df["time_utc"])
    df.insert(0, "cell_id", cell_id)
    for v in config.WEATHER_VARIABLES:
        if v not in df:
            df[v] = pd.NA
    df["weather_code"] = pd.to_numeric(df["weather_code"], errors="coerce").astype("Int64")
    return df[["cell_id", "time_utc", *config.WEATHER_VARIABLES]]


def ingest_weather(engine=None, max_cells: int | None = None) -> dict:
    """Airflow entry point. Fetch (or read from cache) every cell, then reload raw.weather_hourly."""
    engine = engine or db.get_engine()
    db.ensure_schemas(engine)
    deg = config.WEATHER_GRID_DEG
    start, end = f"{config.DATA_START_YEAR}-01-01", f"{config.DATA_END_YEAR}-12-31"
    cells = collision_cells(engine, deg)
    if max_cells:
        cells = cells.head(max_cells)
    stats = FetchStats(grid_deg=deg, grid_cells=len(cells))
    log.info("%d grid cells of %.2f deg contain collisions", len(cells), deg)

    db.run_sql("TRUNCATE raw.weather_cells; TRUNCATE raw.weather_hourly;", engine)
    returned_vars: set[str] = set()
    for i, row in enumerate(cells.itertuples(index=False), start=1):
        try:
            data = fetch_cell(row.cell_id, row.cell_lat, row.cell_lon, start, end, deg, stats)
        except Exception as e:  # keep going; failed cells are reported and retried next run
            log.error("Cell %s failed: %s", row.cell_id, e)
            stats.failed_cells.append(row.cell_id)
            continue
        frame = response_to_frame(row.cell_id, data)
        returned_vars |= set(data.get("hourly", {}).keys()) - {"time"}
        stats.weather_rows += db.copy_df(frame, "raw.weather_hourly", engine)
        cell_row = pd.DataFrame([{**row._asdict(), "api_latitude": data.get("latitude"),
                                  "api_longitude": data.get("longitude"), "fetched": True}])
        db.copy_df(cell_row, "raw.weather_cells", engine,
                   ["cell_id", "cell_lat", "cell_lon", "n_collisions", "api_latitude", "api_longitude", "fetched"])
        if i % 10 == 0 or i == len(cells):
            log.info("Weather progress: %d/%d cells (api=%d, cache=%d, failed=%d, rows=%d)",
                     i, len(cells), stats.api_calls, stats.cache_hits, len(stats.failed_cells), stats.weather_rows)

    stats.variables_returned = sorted(returned_vars)
    out = asdict(stats)
    (config.REPORTS_DIR / "weather_fetch_stats.json").write_text(json.dumps(out, indent=2))
    log.info("Weather ingestion done: %s", {k: v for k, v in out.items() if k != "failed_cells"})
    if stats.failed_cells:
        log.warning("%d cells failed and have no weather; rerun the task to retry them.", len(stats.failed_cells))
    return out
