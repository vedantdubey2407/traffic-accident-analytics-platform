# Setup on Windows (Docker Desktop)

Airflow does not run natively on Windows, so PostGIS and Airflow run in Docker. Your own Python (for profiling, analysis, tests and the dashboard) runs directly on Windows.

## 1. Install the tools (one time)

1. **WSL 2**: open PowerShell *as Administrator* and run `wsl --install`, then restart.
2. **Docker Desktop**: install from docker.com. In *Settings → General*, tick "Use the WSL 2 based engine". In *Settings → Resources*, give Docker at least **6 GB RAM** (the cleaning step holds the ~940K-row vehicle table in memory).
3. **Python 3.11** from python.org (tick "Add python.exe to PATH").
4. **Git** from git-scm.com.

Check: `docker --version`, `docker compose version`, `py -3.11 --version`, `git --version`.

## 2. Get the code and configure

```powershell
git clone https://github.com/vedantdubey2407/traffic-accident-analytics-platform.git
cd traffic-accident-analytics-platform
copy .env.example .env
notepad .env        # change WAREHOUSE_PASSWORD and AIRFLOW_DB_PASSWORD
```

Optional but recommended, a Fernet key for Airflow:

```powershell
py -3.11 -m pip install cryptography
py -3.11 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# paste the output into AIRFLOW_FERNET_KEY in .env
```

## 3. Python environment on Windows

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest            # unit tests should pass before any data is downloaded
```

## 4. Start the stack

```powershell
docker compose up -d --build     # first build takes a few minutes
docker compose ps                # warehouse and airflow-* should be "running"/"healthy"
```

- Airflow UI: http://localhost:8080 (user/password from `.env`, default admin/admin)
- PostGIS from Windows: `localhost:5433`, database `accidents` (use DBeaver/pgAdmin if you like)

If port 5433 or 8080 is busy, change the left-hand port in `docker-compose.yml`, and `WAREHOUSE_PORT` in `.env`.

## 5. Run the pipeline

**Option A: Airflow (the "real" way)**

1. Open http://localhost:8080, find `accident_etl_dag`, switch it **on** (toggle), then click **▶ Trigger DAG**.
2. Click the run → *Graph* view to watch tasks turn green.
3. Click a task → *Logs* to read what it did (row counts, weather progress, pass rate).
4. Take a screenshot of the Graph view for the README: `docs/screenshots/airflow_dag.png`.

**Option B: step by step in PowerShell** (same code, easier to debug):

```powershell
python -m src.pipeline ingest_dft
python -m src.profiling.profile_data           # read reports/data_profile.md before going on
python -m src.pipeline ingest_weather --max-cells 3   # quick smoke test of the API
python -m src.pipeline ingest_weather          # full fetch (long the first time, cached afterwards)
python -m src.pipeline clean
python -m src.pipeline validate
python -m src.pipeline load_staging
python -m src.pipeline build_mart
python -m src.pipeline refresh_kpi_views
python -m src.pipeline data_quality_report
```

### About the weather fetch

The free Open-Meteo API counts a 5-year, 7-variable request as many "calls" and has per-minute, per-hour and per-day limits. With 0.5° cells, GB has a few hundred cells that contain collisions, so the first full fetch can take many hours and may hit the daily limit. That is fine: every finished cell is cached in `data/cache/open_meteo/`, so just rerun `ingest_weather` (or let Airflow's retries do it) until `failed_cells` is 0 in `reports/weather_fetch_stats.json`. Ways to reduce it: set `WEATHER_GRID_DEG=1.0` in `.env` (fewer, larger cells) or raise `WEATHER_SLEEP_SECONDS`.

## 6. Analysis, resume numbers, dashboard

```powershell
python -m analysis.severity_drivers            # -> reports/results.md + reports/figures/
python -m analysis.resume_and_interview        # -> reports/resume_bullets.md + reports/interview_prep.md
streamlit run dashboard/app.py                 # http://localhost:8501
```

Screenshots for the README: `docs/screenshots/dashboard_overview.png` and `docs/screenshots/dashboard_map.png`.

## 7. Integration tests

The warehouse container creates an `accidents_test` database the first time it starts. The integration tests wipe and rebuild the schemas in that database (never point them at `accidents`).

```powershell
$env:TEST_WAREHOUSE_URL="postgresql+psycopg2://analytics:<your WAREHOUSE_PASSWORD>@localhost:5433/accidents_test"
pytest -v
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `required columns missing` during clean/profile | DfT renamed a field. The error lists the real columns; add the new name to `src/transformation/columns.py`. |
| Data guide download 404 | DfT changes the guide URL each release. Copy the new xlsx link from the Road Safety Data page into `DFT_GUIDE_URL` in `.env`, or save the file as `data/raw/dft-road-safety-data-guide.xlsx`. |
| `no data-guide labels found for X` warnings | The guide uses a different field name; labels fall back to "Unknown". Check `raw.data_guide` for the right name. |
| Airflow task killed (exit -9) | Docker ran out of memory: raise the RAM limit in Docker Desktop. |
| `accidents_test` missing | The init script only runs on a fresh volume: `docker compose down -v` then `up -d` (this deletes warehouse data), or create it by hand: `docker exec -it tasa-warehouse psql -U analytics -d accidents -c "CREATE DATABASE accidents_test"` then `CREATE EXTENSION postgis` inside it. |
| Reset everything | `docker compose down -v` (deletes both databases), delete `data/interim/*`, keep `data/raw` and `data/cache` to avoid re-downloading. |
