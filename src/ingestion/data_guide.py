"""Parse the DfT road-safety data guide (xlsx) into a tidy lookup table.

The guide lists, for every coded field, each code and its label, e.g.
    table=collision, field name=weather_conditions, code/format=7, label=Fog or mist
Layouts change slightly between releases, so we search every sheet for a header
row containing a "field" column, a "code" column and a "label" column.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)

LOOKUP_COLUMNS = ["table_name", "field_name", "code", "label"]


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def _find_header(raw: pd.DataFrame) -> tuple[int, dict[str, int]] | None:
    """Find the header row and the positions of table/field/code/label columns."""
    for i in range(min(len(raw), 30)):
        cells = [_norm(v) for v in raw.iloc[i].tolist()]
        pos: dict[str, int] = {}
        for j, c in enumerate(cells):
            if "field" in c and "field_name" not in pos:
                pos["field_name"] = j
            elif c.startswith("code") and "code" not in pos:
                pos["code"] = j
            elif c == "label" or (c.startswith("label") and "label" not in pos):
                pos["label"] = j
            elif c == "table" and "table_name" not in pos:
                pos["table_name"] = j
        if {"field_name", "code", "label"} <= pos.keys():
            return i, pos
    return None


def normalise_code(v) -> str | None:
    """'1', 1, 1.0 and ' 1 ' all become '1'. Non-numeric codes are kept as stripped text."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = str(v).strip()
    if s == "" or s.lower() == "nan":
        return None
    try:
        f = float(s)
        if f.is_integer():
            return str(int(f))
    except ValueError:
        pass
    return s


def parse_data_guide(path: Path | str) -> pd.DataFrame:
    """Return DataFrame[table_name, field_name, code, label] from the guide workbook (or a CSV)."""
    path = Path(path)
    if path.suffix.lower() == ".csv":  # used by tests / manual fallback
        sheets = {"csv": pd.read_csv(path, header=None, dtype=object)}
    else:
        sheets = pd.read_excel(path, sheet_name=None, header=None, dtype=object)
    frames = []
    for name, raw in sheets.items():  # same header detection for every sheet / the csv
        hit = _find_header(raw)
        if hit is None:
            continue
        row, pos = hit
        body = raw.iloc[row + 1 :]
        part = pd.DataFrame(
            {
                "table_name": body.iloc[:, pos["table_name"]] if "table_name" in pos else pd.NA,
                "field_name": body.iloc[:, pos["field_name"]],
                "code": body.iloc[:, pos["code"]],
                "label": body.iloc[:, pos["label"]],
            }
        )
        log.info("Data guide: using sheet %r (%d rows)", name, len(part))
        frames.append(part)
    if not frames:
        raise ValueError(f"Could not find a code/label table in {path}")

    df = pd.concat(frames, ignore_index=True)
    # Field names are often only written on the first row of each block -> forward fill.
    df["field_name"] = df["field_name"].replace("", pd.NA).ffill()
    if "table_name" in df:
        df["table_name"] = df["table_name"].replace("", pd.NA).ffill()
    df["field_name"] = df["field_name"].astype(str).str.strip().str.lower()
    df["table_name"] = df["table_name"].astype("string").str.strip().str.lower()
    df["code"] = df["code"].map(normalise_code)
    df["label"] = df["label"].astype("string").str.strip()
    df = df.dropna(subset=["code", "label"])
    df = df[df["label"] != ""]
    df = df.drop_duplicates(subset=["table_name", "field_name", "code"])
    return df[LOOKUP_COLUMNS].reset_index(drop=True)
