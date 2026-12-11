"""Integration test: ingestion -> cleaning -> validation -> staging -> mart -> KPI views,
on the synthetic fixtures, against a real PostGIS database.

Needs TEST_WAREHOUSE_URL, e.g. (using the docker-compose warehouse):
    set TEST_WAREHOUSE_URL=postgresql+psycopg2://analytics:change_me@localhost:5433/accidents_test
The test drops and recreates the raw/staging/mart/dq schemas in that database,
so never point it at the real warehouse database.
"""
import os

import pandas as pd
import pytest

pytestmark = pytest.mark.integration


@pytest.fixture
def engine(monkeypatch):
    from sqlalchemy import create_engine

    from src import db

    url = os.environ["TEST_WAREHOUSE_URL"]
    monkeypatch.setenv("WAREHOUSE_URL", url)
    db.get_engine.cache_clear()
    eng = create_engine(url)
    db.run_sql("DROP SCHEMA IF EXISTS raw, staging, mart, dq CASCADE;", eng)
    yield eng
    eng.dispose()
    db.get_engine.cache_clear()


def fake_open_meteo(params):
    """Deterministic hourly series instead of a network call. Fog-like visibility at night."""
    times = pd.date_range(params["start_date"], pd.Timestamp(params["end_date"]).replace(hour=23), freq="h")
    hours = times.hour
    return {"latitude": params["latitude"], "longitude": params["longitude"], "hourly": {
        "time": times.strftime("%Y-%m-%dT%H:%M").tolist(),
        "temperature_2m": [5.0] * len(times),
        "precipitation": [0.0 if h % 2 else 1.5 for h in hours],
        "rain": [0.0] * len(times), "snowfall": [0.0] * len(times),
        "wind_speed_10m": [12.0] * len(times),
        "visibility": [500.0 if h < 5 else 20000.0 for h in hours],
        "weather_code": [3] * len(times)}}


def run_pipeline(engine, monkeypatch):
    from src import config
    from src.ingestion import dft, weather
    from src.loading.load import build_mart, load_staging, refresh_kpi_views
    from src.transformation.clean import run_clean
    from src.validation.validate import run_validation
    from tests.conftest import FIXTURES

    calls = {"n": 0}

    def counting(params, max_attempts=6):
        calls["n"] += 1
        return fake_open_meteo(params)

    monkeypatch.setattr(weather, "_request", counting)
    monkeypatch.setattr(config, "WEATHER_SLEEP_SECONDS", 0)
    paths = {n: FIXTURES / f"{n}.csv" for n in ("collisions", "vehicles", "casualties")}
    paths["guide"] = FIXTURES / "data_guide.csv"
    counts = dft.load_raw(paths, engine)
    wstats = weather.ingest_weather(engine)
    run_clean(engine)
    summary = run_validation(engine, run_id="itest")
    staged = load_staging(engine)
    build_mart(engine)
    refresh_kpi_views(engine)
    return counts, wstats, summary, staged, calls["n"]


def test_end_to_end(engine, monkeypatch, tmp_dirs):
    from src import db

    counts, wstats, summary, staged, n_calls = run_pipeline(engine, monkeypatch)
    assert counts == {"collisions": 14, "vehicles": 11, "casualties": 10, "data_guide": len(pd.read_csv(
        __import__("tests.conftest", fromlist=["FIXTURES"]).FIXTURES / "data_guide.csv"))}
    # 4 distinct 0.5-degree cells contain valid-coordinate collisions (London, Manchester, Birmingham, Leeds)
    assert wstats["grid_cells"] == 4 and n_calls == 4 and wstats["cache_hits"] == 0
    assert summary["rules"] == 15 and summary["geo_invalid_isolated"] == 2
    assert staged["collisions"] == 6 and staged["weather_matched"] == 5  # the row with no time has no hour to match

    # Invalid geo never reaches the mart
    assert db.scalar("SELECT count(*) FROM mart.fact_collisions WHERE collision_index IN ('2023010000004','2023010000005')", engine) == 0
    # GiST index exists
    assert db.scalar("SELECT count(*) FROM pg_indexes WHERE schemaname='mart' AND indexdef ILIKE '%gist%'", engine) == 1

    # KPI SQL on the fixture: 6 collisions, 2 fatal, 4 KSI
    ov = db.query_df("SELECT * FROM mart.v_kpi_overall", engine).iloc[0]
    assert (ov.n_collisions, ov.n_fatal, ov.n_ksi) == (6, 2, 4)
    assert float(ov.fatal_rate) == pytest.approx(2 / 6)
    band = db.query_df("SELECT * FROM mart.v_severity_by_time_band", engine).set_index("time_band")
    late = band.loc["1 Late night (00-05)"]
    assert (late.n_collisions, late.n_fatal) == (3, 1)          # 02:30 slight, 01:30 fatal, 01:30 serious
    fog = db.query_df("SELECT * FROM mart.v_severity_by_weather WHERE is_fog_or_mist", engine).iloc[0]
    assert (fog.n_collisions, fog.n_fatal) == (2, 1)
    assert db.scalar("SELECT count(*) FROM mart.hotspots(0.5, 1)", engine) >= 1

    # Idempotency: a second full run gives identical counts and uses the weather cache (no new API calls)
    counts2, wstats2, summary2, staged2, n_calls2 = run_pipeline(engine, monkeypatch)
    assert (counts2, staged2) == (counts, staged)
    assert n_calls2 == 0 and wstats2["cache_hits"] == 4
    assert db.scalar("SELECT count(*) FROM mart.fact_collisions", engine) == 6
    assert db.scalar("SELECT count(*) FROM dq.rejected_records", engine) == len(
        db.query_df("SELECT * FROM dq.rejected_records", engine))


def test_analysis_runs_on_fixture(engine, monkeypatch, tmp_dirs):
    from analysis import resume_and_interview, severity_drivers
    from src import config

    run_pipeline(engine, monkeypatch)
    monkeypatch.setattr(severity_drivers, "MIN_N", 1)
    res = severity_drivers.main(engine)
    assert res["overall"]["n_collisions"] == 6
    assert res["late_night"]["n"] == 3
    assert (config.REPORTS_DIR / "results.md").exists()
    assert any(config.FIGURES_DIR.glob("*.png"))
    resume_and_interview.main()
    assert "Resume bullets" in (config.REPORTS_DIR / "resume_bullets.md").read_text()
