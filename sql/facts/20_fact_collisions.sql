-- fact_collisions: grain = one row per collision.
-- Measures: severity flags, counts, speed limit and the Open-Meteo weather at the collision hour.
CREATE TABLE mart.fact_collisions AS
SELECT
    c.collision_index,
    to_char(c.collision_date, 'YYYYMMDD')::int  AS date_key,
    coalesce(c.hour, -1)::int                   AS time_key,
    wc.weather_condition_key,
    lc.light_condition_key,
    r.road_key,
    l.location_key,
    c.collision_ts,
    c.collision_severity                        AS severity_code,
    c.severity_label,
    c.is_fatal,
    c.is_ksi,
    c.number_of_vehicles,
    c.number_of_casualties,
    c.speed_limit,
    w.temperature_2m                            AS temperature_c,
    w.precipitation                             AS precipitation_mm,
    w.rain                                      AS rain_mm,
    w.snowfall                                  AS snowfall_cm,
    w.wind_speed_10m                            AS wind_speed_kmh,
    w.visibility                                AS visibility_m,
    w.weather_code                              AS wmo_weather_code,
    coalesce(w.weather_matched, false)          AS weather_matched,
    c.latitude,
    c.longitude,
    c.geom
FROM staging.collisions c
JOIN mart.dim_weather_condition wc
  ON wc.weather_code_dft = coalesce(c.weather_conditions, -1)
 AND wc.weather_condition = coalesce(c.weather_conditions_label, 'Unknown')
JOIN mart.dim_light_condition lc
  ON lc.light_code_dft = coalesce(c.light_conditions, -1)
 AND lc.light_condition = coalesce(c.light_conditions_label, 'Unknown')
JOIN mart.dim_road r
  ON r.road_type       = coalesce(c.road_type_label, 'Unknown')
 AND r.road_surface    = coalesce(c.road_surface_conditions_label, 'Unknown')
 AND r.speed_limit     IS NOT DISTINCT FROM c.speed_limit
 AND r.urban_or_rural  = coalesce(c.urban_or_rural_area_label, 'Unknown')
 AND r.junction_detail = coalesce(c.junction_detail_label, 'Unknown')
JOIN mart.dim_location l
  ON l.police_force_code   = coalesce(c.police_force, -1)
 AND l.police_force        = coalesce(c.police_force_label, 'Unknown')
 AND l.local_authority_ons = coalesce(c.local_authority_ons_district, 'Unknown')
 AND l.weather_cell_id IS NOT DISTINCT FROM c.cell_id
LEFT JOIN staging.collision_weather w ON w.collision_index = c.collision_index;

-- Keys, constraints and indexes
ALTER TABLE mart.fact_collisions ADD PRIMARY KEY (collision_index);
ALTER TABLE mart.fact_collisions
    ADD CONSTRAINT fk_fc_date     FOREIGN KEY (date_key)              REFERENCES mart.dim_date (date_key),
    ADD CONSTRAINT fk_fc_time     FOREIGN KEY (time_key)              REFERENCES mart.dim_time (time_key),
    ADD CONSTRAINT fk_fc_weather  FOREIGN KEY (weather_condition_key) REFERENCES mart.dim_weather_condition (weather_condition_key),
    ADD CONSTRAINT fk_fc_light    FOREIGN KEY (light_condition_key)   REFERENCES mart.dim_light_condition (light_condition_key),
    ADD CONSTRAINT fk_fc_road     FOREIGN KEY (road_key)              REFERENCES mart.dim_road (road_key),
    ADD CONSTRAINT fk_fc_location FOREIGN KEY (location_key)          REFERENCES mart.dim_location (location_key);

CREATE INDEX ix_fc_date     ON mart.fact_collisions (date_key);
CREATE INDEX ix_fc_time     ON mart.fact_collisions (time_key);
CREATE INDEX ix_fc_weather  ON mart.fact_collisions (weather_condition_key);
CREATE INDEX ix_fc_light    ON mart.fact_collisions (light_condition_key);
CREATE INDEX ix_fc_road     ON mart.fact_collisions (road_key);
CREATE INDEX ix_fc_location ON mart.fact_collisions (location_key);
CREATE INDEX ix_fc_ts       ON mart.fact_collisions (collision_ts);
CREATE INDEX ix_fc_geom     ON mart.fact_collisions USING gist (geom);   -- spatial index
ANALYZE mart.fact_collisions;
