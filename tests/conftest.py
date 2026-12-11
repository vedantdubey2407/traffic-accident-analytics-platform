import os
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FIXTURES = ROOT / "tests" / "fixtures"


@pytest.fixture
def raw_frames():
    """The synthetic fixture CSVs read exactly like the pipeline reads raw tables (all text)."""
    return {name: pd.read_csv(FIXTURES / f"{name}.csv", dtype=str, keep_default_na=False)
            for name in ("collisions", "vehicles", "casualties")}


@pytest.fixture
def lookup():
    from src.ingestion.data_guide import parse_data_guide
    from src.transformation.lookups import Lookup

    return Lookup(parse_data_guide(FIXTURES / "data_guide.csv"))


@pytest.fixture
def tmp_dirs(tmp_path, monkeypatch):
    """Point every output folder at a temp dir so tests never touch real reports/data."""
    from src import config

    for name in ("INTERIM_DIR", "REJECTED_DIR", "REPORTS_DIR", "FIGURES_DIR", "WEATHER_CACHE_DIR", "RAW_DIR"):
        d = tmp_path / name.lower()
        d.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(config, name, d)
    return tmp_path


def pytest_collection_modifyitems(config, items):
    if not os.getenv("TEST_WAREHOUSE_URL"):
        skip = pytest.mark.skip(reason="set TEST_WAREHOUSE_URL to a PostGIS database to run integration tests")
        for item in items:
            if "integration" in item.keywords:
                item.add_marker(skip)
