-- fact_casualties: grain = one row per casualty. Shares the collision's dimension keys,
-- so casualty-level questions (e.g. pedestrian fatalities by hour) use the same dimensions.
-- INNER JOIN: casualties of collisions rejected by validation never reach the mart.
CREATE TABLE mart.fact_casualties AS
SELECT
    k.collision_index,
    k.vehicle_reference,
    k.casualty_reference,
    f.date_key,
    f.time_key,
    f.weather_condition_key,
    f.light_condition_key,
    f.road_key,
    f.location_key,
    k.casualty_class_label      AS casualty_class,
    k.casualty_type_label       AS casualty_type,
    k.sex_of_casualty_label     AS sex,
    nullif(k.age_of_casualty, -1) AS age,
    k.casualty_severity         AS severity_code,
    k.casualty_severity_label   AS severity_label,
    k.casualty_severity = 1          AS is_fatal,
    k.casualty_severity IN (1, 2)    AS is_ksi
FROM staging.casualties k
JOIN mart.fact_collisions f ON f.collision_index = k.collision_index;

ALTER TABLE mart.fact_casualties
    ADD CONSTRAINT fk_fk_collision FOREIGN KEY (collision_index) REFERENCES mart.fact_collisions (collision_index),
    ADD CONSTRAINT fk_fk_date      FOREIGN KEY (date_key)        REFERENCES mart.dim_date (date_key);
CREATE INDEX ix_fk_collision ON mart.fact_casualties (collision_index);
CREATE INDEX ix_fk_date      ON mart.fact_casualties (date_key);
ANALYZE mart.fact_casualties;

-- fact_vehicles: grain = one row per vehicle involved.
CREATE TABLE mart.fact_vehicles AS
SELECT
    v.collision_index,
    v.vehicle_reference,
    f.date_key,
    f.time_key,
    v.vehicle_type_label           AS vehicle_type,
    v.sex_of_driver_label          AS driver_sex,
    nullif(v.age_of_driver, -1)    AS driver_age,
    f.is_fatal                     AS collision_is_fatal,
    f.is_ksi                       AS collision_is_ksi
FROM staging.vehicles v
JOIN mart.fact_collisions f ON f.collision_index = v.collision_index;

ALTER TABLE mart.fact_vehicles
    ADD CONSTRAINT fk_fv_collision FOREIGN KEY (collision_index) REFERENCES mart.fact_collisions (collision_index);
CREATE INDEX ix_fv_collision ON mart.fact_vehicles (collision_index);
ANALYZE mart.fact_vehicles;
