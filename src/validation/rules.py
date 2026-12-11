"""The 15 data-quality rules (7 collision, 4 vehicle, 4 casualty).

Each rule is a small, pure function: it takes a DataFrame (and optional context such
as the set of known collision ids) and returns a boolean Series - True = passed.
Keeping them pure makes every rule easy to unit-test with a 3-row DataFrame.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pandas as pd

from src import config


@dataclass(frozen=True)
class Rule:
    rule_id: str
    dataset: str
    name: str
    description: str
    check: Callable[[pd.DataFrame, dict], pd.Series]


def _bool(s: pd.Series) -> pd.Series:
    return s.fillna(False).astype(bool)


# ------------------------------------------------------------------ reusable checks
def not_null(col: str):
    def check(df: pd.DataFrame, ctx: dict) -> pd.Series:
        return _bool(df[col].notna() & (df[col].astype("string").str.strip() != ""))
    return check


def unique(col: str):
    def check(df: pd.DataFrame, ctx: dict) -> pd.Series:
        return ~df[col].duplicated(keep=False)  # every copy of a duplicated id fails
    return check


def in_range(col: str, lo: float, hi: float, allow: tuple = ()):
    def check(df: pd.DataFrame, ctx: dict) -> pd.Series:
        v = pd.to_numeric(df[col], errors="coerce")
        return _bool(v.between(lo, hi) | v.isin(list(allow)))
    return check


def in_set(col: str, allowed: set):
    def check(df: pd.DataFrame, ctx: dict) -> pd.Series:
        return _bool(pd.to_numeric(df[col], errors="coerce").isin(list(allowed)))
    return check


def exists_in_collisions(col: str = "collision_index"):
    def check(df: pd.DataFrame, ctx: dict) -> pd.Series:
        return _bool(df[col].isin(ctx["collision_ids"]))
    return check


def date_in_period(df: pd.DataFrame, ctx: dict) -> pd.Series:
    d = pd.to_datetime(df["collision_date"], errors="coerce")
    return _bool(d.notna() & d.dt.year.between(ctx.get("start_year", config.DATA_START_YEAR),
                                               ctx.get("end_year", config.DATA_END_YEAR)))


def vehicles_and_casualties_positive(df: pd.DataFrame, ctx: dict) -> pd.Series:
    v = pd.to_numeric(df["number_of_vehicles"], errors="coerce")
    c = pd.to_numeric(df["number_of_casualties"], errors="coerce")
    return _bool((v >= 1) & (c >= 1))


# ------------------------------------------------------------------ the 15 rules
RULES: list[Rule] = [
    # Collisions (7)
    Rule("C01", "collisions", "collision_index_not_null", "collision_index is present", not_null("collision_index")),
    Rule("C02", "collisions", "collision_index_unique", "collision_index appears exactly once", unique("collision_index")),
    Rule("C03", "collisions", "latitude_valid_gb",
         f"latitude present and within GB range {config.GB_LAT_MIN} to {config.GB_LAT_MAX}",
         in_range("latitude", config.GB_LAT_MIN, config.GB_LAT_MAX)),
    Rule("C04", "collisions", "longitude_valid_gb",
         f"longitude present and within GB range {config.GB_LON_MIN} to {config.GB_LON_MAX}",
         in_range("longitude", config.GB_LON_MIN, config.GB_LON_MAX)),
    Rule("C05", "collisions", "date_valid_in_period", "date parses and year is within the configured period",
         date_in_period),
    Rule("C06", "collisions", "severity_in_1_2_3", "collision severity is 1 (Fatal), 2 (Serious) or 3 (Slight)",
         in_set("collision_severity", {1, 2, 3})),
    Rule("C07", "collisions", "vehicles_and_casualties_ge_1", "number_of_vehicles >= 1 and number_of_casualties >= 1",
         vehicles_and_casualties_positive),
    # Vehicles (4)
    Rule("V01", "vehicles", "collision_index_not_null", "collision_index is present", not_null("collision_index")),
    Rule("V02", "vehicles", "collision_index_exists", "collision_index exists in the collisions file",
         exists_in_collisions()),
    Rule("V03", "vehicles", "vehicle_reference_valid", "vehicle_reference is a whole number >= 1",
         in_range("vehicle_reference", 1, 999)),
    Rule("V04", "vehicles", "age_of_driver_plausible", "age_of_driver between 1 and 110, or -1 (unknown)",
         in_range("age_of_driver", 1, 110, allow=(-1,))),
    # Casualties (4)
    Rule("K01", "casualties", "collision_index_not_null", "collision_index is present", not_null("collision_index")),
    Rule("K02", "casualties", "collision_index_exists", "collision_index exists in the collisions file",
         exists_in_collisions()),
    Rule("K03", "casualties", "casualty_severity_in_1_2_3", "casualty severity is 1, 2 or 3",
         in_set("casualty_severity", {1, 2, 3})),
    Rule("K04", "casualties", "age_of_casualty_plausible", "age_of_casualty between 0 and 110, or -1 (unknown)",
         in_range("age_of_casualty", 0, 110, allow=(-1,))),
]

assert len(RULES) == 15, "The project promises exactly 15 rules"

GEO_RULE_IDS = {"C03", "C04"}
