-- KPI views over the star schema. Every view returns the same measures:
--   n_collisions, n_fatal, n_ksi, fatal_rate, ksi_rate   (rates are fractions 0..1)
-- fatal rate = fatal collisions / all collisions in the group
-- KSI rate   = (fatal + serious) collisions / all collisions in the group

CREATE OR REPLACE VIEW mart.v_kpi_overall AS
SELECT
    count(*)                                         AS n_collisions,
    count(*) FILTER (WHERE is_fatal)                 AS n_fatal,
    count(*) FILTER (WHERE is_ksi)                   AS n_ksi,
    avg(is_fatal::int)::numeric                      AS fatal_rate,
    avg(is_ksi::int)::numeric                        AS ksi_rate,
    sum(number_of_casualties)                        AS n_casualties,
    sum(number_of_vehicles)                          AS n_vehicles,
    count(*) FILTER (WHERE weather_matched)          AS n_weather_matched
FROM mart.fact_collisions;

CREATE OR REPLACE VIEW mart.v_severity_by_hour AS
SELECT t.hour, t.hour_label, t.time_band,
       count(*) AS n_collisions, count(*) FILTER (WHERE f.is_fatal) AS n_fatal, count(*) FILTER (WHERE f.is_ksi) AS n_ksi,
       avg(f.is_fatal::int)::numeric AS fatal_rate, avg(f.is_ksi::int)::numeric AS ksi_rate
FROM mart.fact_collisions f JOIN mart.dim_time t USING (time_key)
GROUP BY t.hour, t.hour_label, t.time_band;

CREATE OR REPLACE VIEW mart.v_severity_by_time_band AS
SELECT t.time_band,
       count(*) AS n_collisions, count(*) FILTER (WHERE f.is_fatal) AS n_fatal, count(*) FILTER (WHERE f.is_ksi) AS n_ksi,
       avg(f.is_fatal::int)::numeric AS fatal_rate, avg(f.is_ksi::int)::numeric AS ksi_rate
FROM mart.fact_collisions f JOIN mart.dim_time t USING (time_key)
GROUP BY t.time_band;

CREATE OR REPLACE VIEW mart.v_severity_by_weekday AS
SELECT d.iso_weekday, d.weekday_name, d.is_weekend,
       count(*) AS n_collisions, count(*) FILTER (WHERE f.is_fatal) AS n_fatal, count(*) FILTER (WHERE f.is_ksi) AS n_ksi,
       avg(f.is_fatal::int)::numeric AS fatal_rate, avg(f.is_ksi::int)::numeric AS ksi_rate
FROM mart.fact_collisions f JOIN mart.dim_date d USING (date_key)
GROUP BY d.iso_weekday, d.weekday_name, d.is_weekend;

CREATE OR REPLACE VIEW mart.v_severity_by_weather AS
SELECT w.weather_condition, w.is_fog_or_mist,
       count(*) AS n_collisions, count(*) FILTER (WHERE f.is_fatal) AS n_fatal, count(*) FILTER (WHERE f.is_ksi) AS n_ksi,
       avg(f.is_fatal::int)::numeric AS fatal_rate, avg(f.is_ksi::int)::numeric AS ksi_rate
FROM mart.fact_collisions f JOIN mart.dim_weather_condition w USING (weather_condition_key)
GROUP BY w.weather_condition, w.is_fog_or_mist;

CREATE OR REPLACE VIEW mart.v_severity_by_light AS
SELECT l.light_condition, l.is_dark,
       count(*) AS n_collisions, count(*) FILTER (WHERE f.is_fatal) AS n_fatal, count(*) FILTER (WHERE f.is_ksi) AS n_ksi,
       avg(f.is_fatal::int)::numeric AS fatal_rate, avg(f.is_ksi::int)::numeric AS ksi_rate
FROM mart.fact_collisions f JOIN mart.dim_light_condition l USING (light_condition_key)
GROUP BY l.light_condition, l.is_dark;

CREATE OR REPLACE VIEW mart.v_severity_by_road_type AS
SELECT r.road_type,
       count(*) AS n_collisions, count(*) FILTER (WHERE f.is_fatal) AS n_fatal, count(*) FILTER (WHERE f.is_ksi) AS n_ksi,
       avg(f.is_fatal::int)::numeric AS fatal_rate, avg(f.is_ksi::int)::numeric AS ksi_rate
FROM mart.fact_collisions f JOIN mart.dim_road r USING (road_key)
GROUP BY r.road_type;

CREATE OR REPLACE VIEW mart.v_severity_by_surface AS
SELECT r.road_surface,
       count(*) AS n_collisions, count(*) FILTER (WHERE f.is_fatal) AS n_fatal, count(*) FILTER (WHERE f.is_ksi) AS n_ksi,
       avg(f.is_fatal::int)::numeric AS fatal_rate, avg(f.is_ksi::int)::numeric AS ksi_rate
FROM mart.fact_collisions f JOIN mart.dim_road r USING (road_key)
GROUP BY r.road_surface;

CREATE OR REPLACE VIEW mart.v_severity_by_speed_limit AS
SELECT r.speed_limit, r.speed_limit_band,
       count(*) AS n_collisions, count(*) FILTER (WHERE f.is_fatal) AS n_fatal, count(*) FILTER (WHERE f.is_ksi) AS n_ksi,
       avg(f.is_fatal::int)::numeric AS fatal_rate, avg(f.is_ksi::int)::numeric AS ksi_rate
FROM mart.fact_collisions f JOIN mart.dim_road r USING (road_key)
GROUP BY r.speed_limit, r.speed_limit_band;

CREATE OR REPLACE VIEW mart.v_severity_by_urban_rural AS
SELECT r.urban_or_rural,
       count(*) AS n_collisions, count(*) FILTER (WHERE f.is_fatal) AS n_fatal, count(*) FILTER (WHERE f.is_ksi) AS n_ksi,
       avg(f.is_fatal::int)::numeric AS fatal_rate, avg(f.is_ksi::int)::numeric AS ksi_rate
FROM mart.fact_collisions f JOIN mart.dim_road r USING (road_key)
GROUP BY r.urban_or_rural;

CREATE OR REPLACE VIEW mart.v_monthly_trend AS
SELECT d.month_start,
       count(*) AS n_collisions, count(*) FILTER (WHERE f.is_fatal) AS n_fatal, count(*) FILTER (WHERE f.is_ksi) AS n_ksi,
       avg(f.is_fatal::int)::numeric AS fatal_rate, avg(f.is_ksi::int)::numeric AS ksi_rate,
       sum(f.number_of_casualties) AS n_casualties
FROM mart.fact_collisions f JOIN mart.dim_date d USING (date_key)
GROUP BY d.month_start;
