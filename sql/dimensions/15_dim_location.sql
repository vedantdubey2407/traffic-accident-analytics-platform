-- dim_location: police force (used as "region"), local authority and weather grid cell.
CREATE TABLE mart.dim_location AS
SELECT
    row_number() OVER (ORDER BY police_force, la, cell_id)::int AS location_key,
    police_force                       AS police_force_code,
    police_force_label                 AS police_force,
    la                                 AS local_authority_ons,
    cell_id                            AS weather_cell_id,
    cell_lat                           AS weather_cell_lat,
    cell_lon                           AS weather_cell_lon
FROM (
    SELECT DISTINCT
        coalesce(police_force, -1)                 AS police_force,
        coalesce(police_force_label, 'Unknown')    AS police_force_label,
        coalesce(local_authority_ons_district, 'Unknown') AS la,
        cell_id, cell_lat, cell_lon
    FROM staging.collisions
) s;

ALTER TABLE mart.dim_location ADD PRIMARY KEY (location_key);
