"""Grid snapping: group nearby collisions into one weather cell.

Why: calling the weather API once per collision would be 500k+ calls. Weather is
smooth over tens of kilometres, so we snap every coordinate to the centre of a
square cell (default 0.5 degrees) and fetch weather once per cell.

Example with 0.5 deg cells: (51.51, -0.13) -> centre (51.75, -0.25) -> id "51.75_-0.25".
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd


def snap(value: float, cell_deg: float) -> float:
    """Return the centre of the cell that contains `value` (floor-based, so cells never overlap)."""
    return round(math.floor(value / cell_deg) * cell_deg + cell_deg / 2, 6)


def cell_id(lat: float, lon: float, cell_deg: float) -> str:
    return f"{snap(lat, cell_deg):.4f}_{snap(lon, cell_deg):.4f}"


def snap_series(values: pd.Series, cell_deg: float) -> pd.Series:
    v = pd.to_numeric(values, errors="coerce")
    return (np.floor(v / cell_deg) * cell_deg + cell_deg / 2).round(6)


def add_grid_columns(df: pd.DataFrame, cell_deg: float, lat_col: str = "latitude", lon_col: str = "longitude") -> pd.DataFrame:
    """Add cell_lat, cell_lon and cell_id columns (NaN/None where coordinates are missing)."""
    out = df.copy()
    out["cell_lat"] = snap_series(out[lat_col], cell_deg)
    out["cell_lon"] = snap_series(out[lon_col], cell_deg)
    ok = out["cell_lat"].notna() & out["cell_lon"].notna()
    out["cell_id"] = None
    out.loc[ok, "cell_id"] = (
        out.loc[ok, "cell_lat"].map(lambda x: f"{x:.4f}") + "_" + out.loc[ok, "cell_lon"].map(lambda x: f"{x:.4f}")
    )
    return out
