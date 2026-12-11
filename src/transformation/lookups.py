"""Decode DfT numeric codes into readable labels using the data-guide lookup."""
from __future__ import annotations

import logging
import re

import pandas as pd

from src.ingestion.data_guide import normalise_code

log = logging.getLogger(__name__)

UNKNOWN = "Unknown"
# Labels that all mean "we don't know" -> standardised to a single "Unknown".
# Anchored at the start so a real category like "Darkness - lighting unknown" is kept.
_UNKNOWN_PAT = re.compile(r"^\s*(unknown|data missing|missing|not known|undefined|unallocated)", re.I)

# Severity labels are fixed by the STATS19 specification. Used only if the guide lacks them.
SEVERITY_FALLBACK = {"1": "Fatal", "2": "Serious", "3": "Slight"}

TABLE_ALIASES = {
    "collisions": ("collision", "accident"),
    "vehicles": ("vehicle",),
    "casualties": ("casualty",),
}


class Lookup:
    """Wraps the guide table: lookup.labels('collisions', 'weather_conditions') -> {code: label}."""

    def __init__(self, guide: pd.DataFrame):
        g = guide.copy()
        g["field_name"] = g["field_name"].astype(str).str.lower().str.strip()
        g["table_name"] = g["table_name"].astype("string").str.lower().str.strip().fillna("")
        g["code"] = g["code"].map(normalise_code)
        self.guide = g.dropna(subset=["code"])

    def labels(self, dataset: str, *field_names: str) -> dict[str, str]:
        """Code->label map for the first field name found; prefers rows for the right table."""
        for name in field_names:
            if not name:
                continue
            rows = self.guide[self.guide["field_name"] == name.lower()]
            if rows.empty:
                continue
            prefixes = TABLE_ALIASES.get(dataset, ())
            same_table = rows[rows["table_name"].str.startswith(prefixes)] if prefixes else rows
            use = same_table if not same_table.empty else rows
            return dict(zip(use["code"], use["label"]))
        return {}


def standardise_label(label) -> str:
    if label is None or (isinstance(label, float) and pd.isna(label)) or label is pd.NA:
        return UNKNOWN
    s = str(label).strip()
    if s == "" or _UNKNOWN_PAT.search(s):
        return UNKNOWN
    return s


def decode(codes: pd.Series, mapping: dict[str, str]) -> pd.Series:
    """Map integer/str codes to labels. -1, blanks and unmapped codes become 'Unknown'."""
    keys = codes.map(normalise_code)
    labels = keys.map(mapping)
    return labels.map(standardise_label).astype("string")
