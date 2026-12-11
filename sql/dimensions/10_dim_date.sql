-- dim_date: one row per calendar day covering the data period.
CREATE TABLE mart.dim_date AS
SELECT
    to_char(d, 'YYYYMMDD')::int          AS date_key,
    d::date                              AS full_date,
    extract(year FROM d)::smallint       AS year,
    extract(quarter FROM d)::smallint    AS quarter,
    extract(month FROM d)::smallint      AS month,
    to_char(d, 'Mon')                    AS month_name,
    date_trunc('month', d)::date         AS month_start,
    extract(isodow FROM d)::smallint     AS iso_weekday,     -- 1 = Monday ... 7 = Sunday
    trim(to_char(d, 'Day'))              AS weekday_name,
    extract(isodow FROM d) IN (6, 7)     AS is_weekend
FROM generate_series(
        (SELECT date_trunc('year', min(collision_date)) FROM staging.collisions),
        (SELECT date_trunc('year', max(collision_date)) + interval '1 year - 1 day' FROM staging.collisions),
        interval '1 day') AS d;

ALTER TABLE mart.dim_date ADD PRIMARY KEY (date_key);
