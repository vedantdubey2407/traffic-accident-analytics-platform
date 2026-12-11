"""Small database helpers: engine, running .sql files, fast COPY loading."""
from __future__ import annotations

import io
import logging
from functools import lru_cache
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from src import config

log = logging.getLogger(__name__)


@lru_cache(maxsize=4)
def get_engine(url: str | None = None) -> Engine:
    return create_engine(url or config.warehouse_url(), pool_pre_ping=True, future=True)


def run_sql(sql: str, engine: Engine | None = None) -> None:
    """Run one or more SQL statements in a single transaction."""
    engine = engine or get_engine()
    raw = engine.raw_connection()
    try:
        with raw.cursor() as cur:
            cur.execute(sql)
        raw.commit()
    finally:
        raw.close()


def run_sql_file(path: Path | str, engine: Engine | None = None) -> None:
    path = Path(path)
    log.info("Running SQL file %s", path.relative_to(config.PROJECT_ROOT) if path.is_absolute() else path)
    run_sql(path.read_text(encoding="utf-8"), engine)


def run_sql_dir(folder: Path | str, engine: Engine | None = None) -> None:
    """Run every .sql file in a folder in alphabetical order (files are numbered)."""
    for p in sorted(Path(folder).glob("*.sql")):
        run_sql_file(p, engine)


def query_df(sql: str, engine: Engine | None = None, params: dict | None = None) -> pd.DataFrame:
    engine = engine or get_engine()
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def scalar(sql: str, engine: Engine | None = None):
    engine = engine or get_engine()
    with engine.connect() as conn:
        return conn.execute(text(sql)).scalar()


def copy_df(df: pd.DataFrame, table: str, engine: Engine | None = None, columns: list[str] | None = None) -> int:
    """Append a DataFrame to an existing table using PostgreSQL COPY (much faster than INSERT).

    `table` is schema-qualified, e.g. "raw.collisions". Returns rows written.
    """
    if df.empty:
        return 0
    engine = engine or get_engine()
    cols = columns or list(df.columns)
    buf = io.StringIO()
    # CSV format handles commas/quotes/newlines inside values; empty unquoted field = NULL.
    df[cols].to_csv(buf, header=False, index=False)
    buf.seek(0)
    col_sql = ", ".join(f'"{c}"' for c in cols)
    raw = engine.raw_connection()
    try:
        with raw.cursor() as cur:
            cur.copy_expert(f"COPY {table} ({col_sql}) FROM STDIN WITH (FORMAT csv)", buf)
        raw.commit()
    finally:
        raw.close()
    return len(df)


def ensure_schemas(engine: Engine | None = None) -> None:
    run_sql_file(config.SQL_DIR / "schemas" / "00_schemas.sql", engine)
