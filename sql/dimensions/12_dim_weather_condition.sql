-- dim_weather_condition: the police-recorded weather category (DfT weather_conditions).
CREATE TABLE mart.dim_weather_condition AS
SELECT
    row_number() OVER (ORDER BY code)::int  AS weather_condition_key,
    code                                    AS weather_code_dft,
    label                                   AS weather_condition,
    (label ILIKE '%fog%' OR label ILIKE '%mist%')       AS is_fog_or_mist,
    (label ILIKE '%rain%' OR label ILIKE '%snow%')      AS is_precipitation,
    (label ILIKE '%high wind%')                         AS is_high_winds
FROM (
    SELECT DISTINCT coalesce(weather_conditions, -1) AS code,
                    coalesce(weather_conditions_label, 'Unknown') AS label
    FROM staging.collisions
) s;

ALTER TABLE mart.dim_weather_condition ADD PRIMARY KEY (weather_condition_key);
CREATE UNIQUE INDEX ON mart.dim_weather_condition (weather_code_dft, weather_condition);
