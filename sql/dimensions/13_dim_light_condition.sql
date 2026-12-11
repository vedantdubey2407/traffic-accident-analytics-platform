-- dim_light_condition: daylight / darkness categories (DfT light_conditions).
CREATE TABLE mart.dim_light_condition AS
SELECT
    row_number() OVER (ORDER BY code)::int  AS light_condition_key,
    code                                    AS light_code_dft,
    label                                   AS light_condition,
    (label ILIKE 'dark%')                   AS is_dark
FROM (
    SELECT DISTINCT coalesce(light_conditions, -1) AS code,
                    coalesce(light_conditions_label, 'Unknown') AS label
    FROM staging.collisions
) s;

ALTER TABLE mart.dim_light_condition ADD PRIMARY KEY (light_condition_key);
CREATE UNIQUE INDEX ON mart.dim_light_condition (light_code_dft, light_condition);
