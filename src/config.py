"""Central configuration: paths, URLs, database settings and pipeline knobs.

Everything is read from environment variables (or a local .env file) so the same
code runs on your Windows host and inside the Airflow containers.
"""
from __future__ import annotations

import os
from pathlib import Path

try:  # python-dotenv is optional inside Airflow (env vars come from docker-compose)
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

# ---------------------------------------------------------------- paths
PROJECT_ROOT = Path(os.getenv("PROJECT_ROOT", Path(__file__).resolve().parents[1]))
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
CACHE_DIR = DATA_DIR / "cache"
WEATHER_CACHE_DIR = CACHE_DIR / "open_meteo"
INTERIM_DIR = DATA_DIR / "interim"
REJECTED_DIR = DATA_DIR / "rejected"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
SQL_DIR = PROJECT_ROOT / "sql"

for _d in (RAW_DIR, WEATHER_CACHE_DIR, INTERIM_DIR, REJECTED_DIR, FIGURES_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- DfT source files
DFT_BASE_URL = "https://data.dft.gov.uk/road-accidents-safety-data"
DFT_FILES = {
    "collisions": "dft-road-casualty-statistics-collision-last-5-years.csv",
    "vehicles": "dft-road-casualty-statistics-vehicle-last-5-years.csv",
    "casualties": "dft-road-casualty-statistics-casualty-last-5-years.csv",
}
# The data guide lives on a different host and its URL changes every release.
# Check https://www.gov.uk/government/statistics/road-safety-data and override via .env if needed.
DFT_GUIDE_URL = os.getenv(
    "DFT_GUIDE_URL",
    "https://assets.publishing.service.gov.uk/media/6ab2a71d997a4b2950cced58/"
    "dft-road-casualty-statistics-road-safety-open-dataset-data-guide-2025.xlsx",
)
DFT_GUIDE_FILE = "dft-road-safety-data-guide.xlsx"

# ---------------------------------------------------------------- pipeline knobs
DATA_START_YEAR = int(os.getenv("DATA_START_YEAR", "2021"))
DATA_END_YEAR = int(os.getenv("DATA_END_YEAR", "2025"))
WEATHER_GRID_DEG = float(os.getenv("WEATHER_GRID_DEG", "0.5"))
WEATHER_SLEEP_SECONDS = float(os.getenv("WEATHER_SLEEP_SECONDS", "8"))
WEATHER_VARIABLES = [
    "temperature_2m",
    "precipitation",
    "rain",
    "snowfall",
    "wind_speed_10m",
    "visibility",
    "weather_code",
]
OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"

# Great Britain bounding box used by the geo validation rule
GB_LAT_MIN, GB_LAT_MAX = 49.0, 61.0
GB_LON_MIN, GB_LON_MAX = -8.0, 2.0

# Minimum group size for a rate to be reported in the analysis
MIN_GROUP_N = int(os.getenv("MIN_GROUP_N", "2000"))

# ---------------------------------------------------------------- database


def warehouse_url() -> str:
    """SQLAlchemy URL for the PostGIS warehouse."""
    if os.getenv("WAREHOUSE_URL"):  # used by tests
        return os.environ["WAREHOUSE_URL"]
    user = os.getenv("WAREHOUSE_USER", "analytics")
    pwd = os.getenv("WAREHOUSE_PASSWORD", "change_me")
    host = os.getenv("WAREHOUSE_HOST", "localhost")
    port = os.getenv("WAREHOUSE_PORT", "5433")
    db = os.getenv("WAREHOUSE_DB", "accidents")
    return f"postgresql+psycopg2://{user}:{pwd}@{host}:{port}/{db}"
