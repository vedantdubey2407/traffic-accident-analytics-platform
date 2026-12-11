"""Download the DfT road safety CSVs + data guide and load them into the `raw` schema.

Plain English:
  1. download()  - fetch each file once into data/raw/ (skipped if already there).
  2. load_raw()  - copy each CSV into raw.<dataset> with every column stored as TEXT.
     Keeping raw data untyped means a bad value can never make the load fail;
     typing and checking happen later in cleaning/validation.
  Loading is chunked (100k rows at a time) because the vehicle file is ~100 MB.
  Each run drops and recreates the raw tables, so re-running is safe (idempotent).
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd
import requests

from src import config, db
from src.ingestion.data_guide import parse_data_guide

log = logging.getLogger(__name__)
CHUNK_ROWS = 100_000


def _download(url: str, dest: Path, force: bool = False) -> Path:
    if dest.exists() and dest.stat().st_size > 0 and not force:
        log.info("Already downloaded: %s (%.1f MB)", dest.name, dest.stat().st_size / 1e6)
        return dest
    log.info("Downloading %s", url)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    tmp.replace(dest)  # atomic: a half-finished download never looks complete
    log.info("Saved %s (%.1f MB)", dest.name, dest.stat().st_size / 1e6)
    return dest


def download(force: bool = False) -> dict[str, Path]:
    paths = {name: _download(f"{config.DFT_BASE_URL}/{fname}", config.RAW_DIR / fname, force)
             for name, fname in config.DFT_FILES.items()}
    paths["guide"] = _download(config.DFT_GUIDE_URL, config.RAW_DIR / config.DFT_GUIDE_FILE, force)
    return paths


def _clean_col(c: str) -> str:
    c = c.replace("﻿", "").strip().lower()
    return re.sub(r"[^a-z0-9_]+", "_", c)


def load_csv_to_raw(csv_path: Path, table: str, engine=None) -> int:
    """Load one CSV into raw.<table> as all-text columns. Returns row count."""
    engine = engine or db.get_engine()
    header = pd.read_csv(csv_path, nrows=0, encoding="utf-8-sig").columns
    cols = [_clean_col(c) for c in header]
    col_ddl = ", ".join(f'"{c}" text' for c in cols)
    db.run_sql(f"DROP TABLE IF EXISTS raw.{table}; CREATE TABLE raw.{table} ({col_ddl});", engine)

    total = 0
    reader = pd.read_csv(csv_path, dtype=str, chunksize=CHUNK_ROWS, encoding="utf-8-sig",
                         keep_default_na=False, encoding_errors="replace")
    for chunk in reader:
        chunk.columns = cols
        total += db.copy_df(chunk, f"raw.{table}", engine)
        log.info("raw.%s: %d rows loaded", table, total)
    return total


def load_guide_to_raw(guide_path: Path, engine=None) -> int:
    engine = engine or db.get_engine()
    lookup = parse_data_guide(guide_path)
    db.run_sql(
        "DROP TABLE IF EXISTS raw.data_guide;"
        "CREATE TABLE raw.data_guide (table_name text, field_name text, code text, label text);",
        engine,
    )
    return db.copy_df(lookup, "raw.data_guide", engine)


def load_raw(paths: dict[str, Path] | None = None, engine=None) -> dict[str, int]:
    """Load all three CSVs and the guide. Returns row counts per table."""
    engine = engine or db.get_engine()
    db.ensure_schemas(engine)
    if paths is None:
        paths = {n: config.RAW_DIR / f for n, f in config.DFT_FILES.items()}
        paths["guide"] = config.RAW_DIR / config.DFT_GUIDE_FILE
    counts = {name: load_csv_to_raw(paths[name], name, engine) for name in ("collisions", "vehicles", "casualties")}
    counts["data_guide"] = load_guide_to_raw(paths["guide"], engine)
    log.info("Raw load complete: %s", counts)
    return counts


def ingest_dft(engine=None) -> dict[str, int]:
    """Airflow entry point: download (if needed) then load raw tables."""
    return load_raw(download(), engine)
