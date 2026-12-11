-- Hotspots: snap every collision point to a regular grid with PostGIS and aggregate.
-- cell_deg 0.05 is roughly 5.5 km north-south. min_n filters out cells too small for a stable rate.
CREATE OR REPLACE FUNCTION mart.hotspots(cell_deg double precision DEFAULT 0.05, min_n integer DEFAULT 50)
RETURNS TABLE (
    cell_lat      double precision,
    cell_lon      double precision,
    n_collisions  bigint,
    n_fatal       bigint,
    n_ksi         bigint,
    fatal_rate    numeric,
    ksi_rate      numeric,
    top_police_force text
)
LANGUAGE sql STABLE AS $$
    WITH snapped AS (
        SELECT ST_SnapToGrid(f.geom, cell_deg) AS cell, f.is_fatal, f.is_ksi, l.police_force
        FROM mart.fact_collisions f
        JOIN mart.dim_location l USING (location_key)
    )
    SELECT ST_Y(cell), ST_X(cell),
           count(*), count(*) FILTER (WHERE is_fatal), count(*) FILTER (WHERE is_ksi),
           avg(is_fatal::int)::numeric, avg(is_ksi::int)::numeric,
           mode() WITHIN GROUP (ORDER BY police_force)
    FROM snapped
    GROUP BY cell
    HAVING count(*) >= min_n
$$;

-- Default hotspot views used by the dashboard and analysis
CREATE OR REPLACE VIEW mart.v_hotspots_density AS
SELECT * FROM mart.hotspots(0.05, 50) ORDER BY n_collisions DESC;

CREATE OR REPLACE VIEW mart.v_hotspots_fatal AS
SELECT * FROM mart.hotspots(0.05, 200) ORDER BY fatal_rate DESC, n_collisions DESC;
