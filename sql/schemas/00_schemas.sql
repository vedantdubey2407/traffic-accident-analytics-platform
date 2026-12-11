-- Layered warehouse:
--   raw     : DfT CSVs and Open-Meteo responses loaded as-is (all text for DfT)
--   staging : cleaned, decoded, validated records + weather join
--   mart    : star schema (facts + dimensions) and KPI views
--   dq      : data-quality rule results and rejected records
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS mart;
CREATE SCHEMA IF NOT EXISTS dq;

-- One row per (run, rule). Kept for history; the latest run is what reports use.
CREATE TABLE IF NOT EXISTS dq.rule_results (
    run_id        text        NOT NULL,
    run_ts        timestamptz NOT NULL DEFAULT now(),
    rule_id       text        NOT NULL,
    dataset       text        NOT NULL,
    rule_name     text        NOT NULL,
    description   text,
    total_records bigint      NOT NULL,
    passed        bigint      NOT NULL,
    failed        bigint      NOT NULL,
    pass_rate     numeric(9,6),
    PRIMARY KEY (run_id, rule_id)
);

-- Every failed (record, rule) pair from the latest run (truncated each run -> idempotent).
CREATE TABLE IF NOT EXISTS dq.rejected_records (
    run_id       text NOT NULL,
    dataset      text NOT NULL,
    record_key   text,
    rule_id      text NOT NULL,
    rule_name    text NOT NULL,
    reason       text,
    record_json  jsonb
);

-- Weather fetch bookkeeping (one row per grid cell)
CREATE TABLE IF NOT EXISTS raw.weather_cells (
    cell_id        text PRIMARY KEY,
    cell_lat       double precision NOT NULL,
    cell_lon       double precision NOT NULL,
    n_collisions   integer,
    api_latitude   double precision,
    api_longitude  double precision,
    fetched        boolean NOT NULL DEFAULT false
);

CREATE TABLE IF NOT EXISTS raw.weather_hourly (
    cell_id         text        NOT NULL,
    time_utc        timestamp   NOT NULL,
    temperature_2m  double precision,
    precipitation   double precision,
    rain            double precision,
    snowfall        double precision,
    wind_speed_10m  double precision,
    visibility      double precision,
    weather_code    integer,
    PRIMARY KEY (cell_id, time_utc)
);
