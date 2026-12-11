"""Map the real DfT column names to the canonical names this project uses.

DfT renamed fields over time (e.g. accident_index -> collision_index, and the 2024
STATS19 specification added/renamed some variables). Instead of hard-coding one
release, each canonical field lists the candidate source names in priority order.
The first candidate present in the file wins. Missing *required* fields stop the
pipeline with a clear message; missing optional fields are logged and left empty.
"""
from __future__ import annotations

import logging

import pandas as pd

log = logging.getLogger(__name__)

# canonical name -> (candidate source names, required?)
COLLISION_COLUMNS: dict[str, tuple[list[str], bool]] = {
    "collision_index": (["collision_index", "accident_index"], True),
    "collision_year": (["collision_year", "accident_year"], False),
    "longitude": (["longitude"], True),
    "latitude": (["latitude"], True),
    "police_force": (["police_force"], False),
    "collision_severity": (["collision_severity", "accident_severity", "legacy_collision_severity"], True),
    "number_of_vehicles": (["number_of_vehicles"], True),
    "number_of_casualties": (["number_of_casualties"], True),
    "date": (["date"], True),
    "day_of_week": (["day_of_week"], False),
    "time": (["time"], True),
    "local_authority_district": (["local_authority_district"], False),
    "local_authority_ons_district": (["local_authority_ons_district"], False),
    "first_road_class": (["first_road_class"], False),
    "road_type": (["road_type"], False),
    "speed_limit": (["speed_limit"], False),
    "junction_detail": (["junction_detail", "junction_detail_historic"], False),
    "light_conditions": (["light_conditions"], False),
    "weather_conditions": (["weather_conditions"], False),
    "road_surface_conditions": (["road_surface_conditions"], False),
    "urban_or_rural_area": (["urban_or_rural_area"], False),
}

VEHICLE_COLUMNS: dict[str, tuple[list[str], bool]] = {
    "collision_index": (["collision_index", "accident_index"], True),
    "vehicle_reference": (["vehicle_reference"], True),
    "vehicle_type": (["vehicle_type"], False),
    "sex_of_driver": (["sex_of_driver"], False),
    "age_of_driver": (["age_of_driver"], True),
    "age_band_of_driver": (["age_band_of_driver"], False),
}

CASUALTY_COLUMNS: dict[str, tuple[list[str], bool]] = {
    "collision_index": (["collision_index", "accident_index"], True),
    "vehicle_reference": (["vehicle_reference"], False),
    "casualty_reference": (["casualty_reference"], False),
    "casualty_class": (["casualty_class"], False),
    "sex_of_casualty": (["sex_of_casualty"], False),
    "age_of_casualty": (["age_of_casualty"], True),
    "casualty_severity": (["casualty_severity"], True),
    "casualty_type": (["casualty_type"], False),
}

SPECS = {"collisions": COLLISION_COLUMNS, "vehicles": VEHICLE_COLUMNS, "casualties": CASUALTY_COLUMNS}


class MissingColumnError(ValueError):
    pass


def resolve_columns(available: list[str], spec: dict[str, tuple[list[str], bool]], dataset: str) -> dict[str, str | None]:
    """Return {canonical_name: source_name or None}."""
    lower = {c.lower(): c for c in available}
    mapping: dict[str, str | None] = {}
    missing_required = []
    for canonical, (candidates, required) in spec.items():
        found = next((lower[c] for c in candidates if c in lower), None)
        mapping[canonical] = found
        if found is None:
            if required:
                missing_required.append(f"{canonical} (tried {candidates})")
            else:
                log.warning("[%s] optional column %s not found (tried %s)", dataset, canonical, candidates)
    if missing_required:
        raise MissingColumnError(
            f"[{dataset}] required columns missing: {missing_required}. "
            f"Available columns: {sorted(available)}. Add the real name to src/transformation/columns.py."
        )
    return mapping


def select_canonical(df: pd.DataFrame, dataset: str) -> tuple[pd.DataFrame, dict[str, str | None]]:
    """Return a DataFrame with only the canonical columns (renamed) plus the mapping used."""
    mapping = resolve_columns(list(df.columns), SPECS[dataset], dataset)
    out = pd.DataFrame(index=df.index)
    for canonical, source in mapping.items():
        out[canonical] = df[source] if source is not None else pd.NA
    return out, mapping
