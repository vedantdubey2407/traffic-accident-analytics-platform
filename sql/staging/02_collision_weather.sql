-- Join each collision to the weather of its grid cell at the collision hour (both in UTC).
-- LEFT JOIN so collisions without weather (failed cell, missing time) are kept with NULLs.
CREATE INDEX IF NOT EXISTS ix_stg_collisions_cell_hour ON staging.collisions (cell_id, collision_hour_utc);

CREATE TABLE staging.collision_weather AS
SELECT
    c.collision_index,
    c.cell_id,
    c.collision_hour_utc,
    w.temperature_2m,
    w.precipitation,
    w.rain,
    w.snowfall,
    w.wind_speed_10m,
    w.visibility,
    w.weather_code,
    (w.cell_id IS NOT NULL) AS weather_matched
FROM staging.collisions c
LEFT JOIN raw.weather_hourly w
       ON w.cell_id = c.cell_id
      AND w.time_utc = c.collision_hour_utc;

ALTER TABLE staging.collision_weather ADD PRIMARY KEY (collision_index);
ANALYZE staging.collisions;
ANALYZE staging.collision_weather;
