-- dim_time: one row per hour of the day (+ an "Unknown" member for missing times).
-- Late night = hours 0-4, i.e. 00:00 to 04:59.
CREATE TABLE mart.dim_time AS
SELECT
    h                                         AS time_key,
    h                                         AS hour,
    lpad(h::text, 2, '0') || ':00'            AS hour_label,
    CASE
        WHEN h BETWEEN 0  AND 4  THEN '1 Late night (00-05)'
        WHEN h BETWEEN 5  AND 6  THEN '2 Early morning (05-07)'
        WHEN h BETWEEN 7  AND 9  THEN '3 Morning peak (07-10)'
        WHEN h BETWEEN 10 AND 15 THEN '4 Daytime (10-16)'
        WHEN h BETWEEN 16 AND 18 THEN '5 Evening peak (16-19)'
        ELSE                          '6 Evening (19-24)'
    END                                       AS time_band,
    h BETWEEN 0 AND 4                         AS is_late_night
FROM generate_series(0, 23) AS h
UNION ALL
SELECT -1, NULL, 'Unknown', '7 Unknown', false;

ALTER TABLE mart.dim_time ADD PRIMARY KEY (time_key);
