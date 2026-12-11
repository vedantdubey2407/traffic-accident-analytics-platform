# Build guide: what each phase does and what to check

Use this to walk through the project phase by phase. After each phase, look at the output listed under **Check**, and update your notes if the real data differs from expectations (columns, codes, counts, years).

## Phase 1: Setup and data profiling

**What:** Docker Compose starts PostGIS and Airflow. `ingest_dft` downloads the three "last 5 years" CSVs and the data guide into `data/raw/`. The profiler reads every column as text and counts rows, blanks, `-1` codes, distinct values, the date range and the severity split.

**Why:** you write transformations against the data you actually have, not the data you expect. DfT has renamed columns before.

**Run:** `python -m src.pipeline ingest_dft` then `python -m src.profiling.profile_data`

**Check:** `reports/data_profile.md`: row counts per file and their sum, years covered, the "Columns used by the pipeline" line (which file column each canonical field resolved to), severity distribution.

## Phase 2: Ingestion (including weather)

**What:** each CSV is copied into `raw.<dataset>` with PostgreSQL `COPY` in 100k-row chunks, all columns as `text`. The data guide is parsed into `raw.data_guide (table_name, field_name, code, label)`. Weather: collisions with valid coordinates are snapped to 0.5° cells (`src/geospatial/grid.py`); each cell gets one archive-API call for the whole period, cached as `data/cache/open_meteo/<cell>_....json.gz`, with retries, exponential backoff and a longer wait on HTTP 429.

**Why grid snapping:** 500k+ collisions would mean 500k+ API calls. Weather changes slowly over tens of kilometres, so one series per cell is enough.

**Check:** `reports/weather_fetch_stats.json`: `grid_cells`, `api_calls`, `cache_hits`, `weather_rows`, `failed_cells`, `variables_returned` (shows whether visibility is actually provided for the period).

## Phase 3: Cleaning and standardisation

**What (`src/transformation/clean.py`):** select and rename columns via aliases; trim text; remove exact duplicate rows; convert numbers; decode coded fields with the guide (`-1`, blanks, "Data missing or out of range" and "Unknown…" → `Unknown`; real categories like "Darkness - lighting unknown" are kept); speed limit kept only for 20/30/40/50/60/70; build date, hour, weekday, month, year, weekend flag; convert UK local time to a UTC hour for the weather join; assign a grid cell. In staging, PostGIS builds `geom geometry(Point, 4326)` as a generated column and `staging.collision_weather` joins weather by `(cell_id, UTC hour)`.

**Check:** `reports/cleaning_stats.json` (duplicates removed, column mapping) and `reports/staging_counts.json` (`weather_matched` / `weather_total`).

## Phase 4: Validation (15 rules)

**What:** `src/validation/rules.py` defines 15 pure functions (7 collision, 4 vehicle, 4 casualty). `validate.py` evaluates each on every record, writes per-rule totals to `dq.rule_results`, every failure (record key, rule, reason, full record as JSON) to `dq.rejected_records` and `data/rejected/*.csv`, and keeps only fully valid records for staging.

**Pass rate formula:** Σ passed / Σ checks over the 15 rules.

**Check:** `reports/data_quality.md`: the per-rule table, the formula with the real numbers, records kept vs rejected, and the count of collisions isolated for invalid coordinates.

## Phase 5: Star schema

**What:** `sql/dimensions/*` builds `dim_date`, `dim_time` (with time bands; late night = 00:00–04:59), `dim_weather_condition` (with `is_fog_or_mist`), `dim_light_condition`, `dim_road`, `dim_location`. `sql/facts/*` builds `fact_collisions` (one row per collision) plus `fact_casualties` and `fact_vehicles`, with primary/foreign keys, B-tree indexes and a GiST index on geometry. `sql/marts/*` creates the KPI views and the `mart.hotspots()` PostGIS function.

**Check (psql or DBeaver):**
```sql
SELECT * FROM mart.v_kpi_overall;
SELECT * FROM mart.v_severity_by_time_band ORDER BY time_band;
SELECT * FROM mart.v_hotspots_density LIMIT 10;
```

## Phase 6: Airflow

**What:** `airflow/dags/accident_etl_dag.py`, eight `PythonOperator` tasks in a chain, each calling the same function as `python -m src.pipeline <step>`. Retries with exponential backoff (5 for weather), long timeout for weather, `max_active_runs=1`, manual schedule.

**Idempotency:** raw tables are dropped and recreated, weather tables truncated and reloaded from cache, staging and mart dropped and rebuilt, DQ rejected records truncated and rule results keyed by Airflow `run_id`. Triggering the DAG twice gives the same tables. The integration test checks exactly this.

## Phase 7: Analysis

**What:** `analysis/severity_drivers.py` queries the mart and writes `reports/results.md` / `results.json` and charts. For late night and fog/mist it reports the group's fatal rate, the overall rate, the ratio to the overall average (the resume metric), the ratio to all *other* collisions, and a two-proportion z-test plus 2×2 chi-square test against the rest. Open-Meteo effect: fatal rate by precipitation, visibility, wind and temperature bands for weather-matched collisions.

**Note:** with hundreds of thousands of records, even small differences are "significant"; read the size of the ratio, not only the p-value.

## Phase 8: Dashboard

`streamlit run dashboard/app.py`: Overview (KPI cards, monthly trend, severity split), When (weekday × hour heatmap, time bands), Conditions (weather, road type, surface, light, speed limit), Hotspot Map (density/points map + PostGIS hotspot table), Data Quality (15-rule report and rejected records). Global filters: year, severity, region (police force). Queries are cached with `st.cache_data`.

## Phase 9: Tests, README and resume

- `pytest`: rule tests (hand-made samples per rule), grid snapping, guide parsing and decoding, cleaning (dates, DST edge cases, unknown codes), validation on synthetic fixtures; with `TEST_WAREHOUSE_URL`, the end-to-end integration test (ingest → clean → validate → staging → mart → KPI views → analysis) including the idempotency check.
- `python -m analysis.resume_and_interview` rebuilds your resume bullets and 10 interview answers **only** from `results.json`, with an old-vs-new comparison table.
