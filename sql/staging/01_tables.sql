-- Staging tables hold cleaned + validated records. Recreated on every run (idempotent).
DROP TABLE IF EXISTS staging.collision_weather;
DROP TABLE IF EXISTS staging.casualties;
DROP TABLE IF EXISTS staging.vehicles;
DROP TABLE IF EXISTS staging.collisions;

CREATE TABLE staging.collisions (
    collision_index               text PRIMARY KEY,
    collision_year                integer,
    collision_date                date        NOT NULL,
    collision_ts                  timestamp,           -- local UK time, hour precision
    collision_hour_utc            timestamp,           -- used for the weather join
    hour                          smallint,
    weekday                       text,
    month                         smallint,
    year                          smallint,
    is_weekend                    boolean,
    latitude                      double precision NOT NULL,
    longitude                     double precision NOT NULL,
    geom                          geometry(Point, 4326)
                                  GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)) STORED,
    cell_id                       text,
    cell_lat                      double precision,
    cell_lon                      double precision,
    police_force                  integer,
    police_force_label            text,
    local_authority_ons_district  text,
    collision_severity            smallint    NOT NULL,
    severity_label                text,
    is_fatal                      boolean,
    is_ksi                        boolean,
    number_of_vehicles            integer,
    number_of_casualties          integer,
    speed_limit                   smallint,
    first_road_class              integer,
    first_road_class_label        text,
    road_type                     integer,
    road_type_label               text,
    junction_detail               integer,
    junction_detail_label         text,
    light_conditions              integer,
    light_conditions_label        text,
    weather_conditions            integer,
    weather_conditions_label      text,
    road_surface_conditions       integer,
    road_surface_conditions_label text,
    urban_or_rural_area           integer,
    urban_or_rural_area_label     text
);

CREATE TABLE staging.vehicles (
    collision_index          text NOT NULL,
    vehicle_reference        integer NOT NULL,
    vehicle_type             integer,
    vehicle_type_label       text,
    sex_of_driver            integer,
    sex_of_driver_label      text,
    age_of_driver            integer,
    age_band_of_driver       integer,
    age_band_of_driver_label text
);

CREATE TABLE staging.casualties (
    collision_index          text NOT NULL,
    vehicle_reference        integer,
    casualty_reference       integer,
    casualty_class           integer,
    casualty_class_label     text,
    sex_of_casualty          integer,
    sex_of_casualty_label    text,
    age_of_casualty          integer,
    casualty_severity        smallint NOT NULL,
    casualty_severity_label  text,
    casualty_type            integer,
    casualty_type_label      text
);
