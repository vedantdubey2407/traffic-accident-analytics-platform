-- dim_road: a "junk"-style dimension combining the road attributes of a collision.
CREATE TABLE mart.dim_road AS
SELECT
    row_number() OVER (ORDER BY road_type, surface, speed_limit, urban_rural, junction)::int AS road_key,
    road_type,
    surface              AS road_surface,
    speed_limit,
    CASE
        WHEN speed_limit IS NULL THEN 'Unknown'
        WHEN speed_limit <= 30   THEN '20-30 mph'
        WHEN speed_limit <= 50   THEN '40-50 mph'
        ELSE                          '60-70 mph'
    END                  AS speed_limit_band,
    urban_rural          AS urban_or_rural,
    junction             AS junction_detail
FROM (
    SELECT DISTINCT
        coalesce(road_type_label, 'Unknown')               AS road_type,
        coalesce(road_surface_conditions_label, 'Unknown') AS surface,
        speed_limit,
        coalesce(urban_or_rural_area_label, 'Unknown')     AS urban_rural,
        coalesce(junction_detail_label, 'Unknown')         AS junction
    FROM staging.collisions
) s;

ALTER TABLE mart.dim_road ADD PRIMARY KEY (road_key);
