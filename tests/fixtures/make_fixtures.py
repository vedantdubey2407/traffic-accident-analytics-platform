"""Generate the tiny, hand-designed SYNTHETIC fixture files used by the tests.

These rows are invented for testing only (each one exercises a specific rule or edge
case). They are not real DfT records and no result in reports/ comes from them.

Run:  python tests/fixtures/make_fixtures.py
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent

C_COLS = ["collision_index", "collision_year", "collision_reference", "longitude", "latitude", "police_force",
          "collision_severity", "number_of_vehicles", "number_of_casualties", "date", "day_of_week", "time",
          "local_authority_ons_district", "first_road_class", "road_type", "speed_limit", "junction_detail",
          "light_conditions", "weather_conditions", "road_surface_conditions", "urban_or_rural_area"]

collisions = [
    # idx,           yr,   ref, lon,     lat,     pf, sev, veh, cas, date,        dow, time,  la,         frc, rt, sl,  jd, light, wx, surf, ur
    ["2023010000001", 2023, "A1", -0.1276, 51.5072, 1, 3, 2, 1, "15/03/2023", 4, "02:30", "E09000033", 3, 6, 30, 3, 4, 1, 1, 1],   # late night, slight
    ["2023010000002", 2023, "A2", -2.2426, 53.4808, 6, 1, 1, 1, "01/07/2023", 7, "23:10", "E08000003", 3, 6, 40, 0, 6, 7, 1, 1],   # fatal, fog
    ["2022010000003", 2022, "A3", -0.1300, 51.5100, 1, 2, 2, 2, "25/12/2022", 1, "08:05", "E09000033", 4, 3, 30, 3, 1, 2, 2, 1],   # serious, rain
    ["2023010000004", 2023, "A4", "", "", 1, 3, 1, 1, "02/02/2023", 5, "12:00", "E09000033", 3, 6, 30, 3, 1, 1, 1, 1],              # missing coordinates
    ["2023010000005", 2023, "A5", 5.5000, 51.5000, 1, 3, 1, 1, "03/02/2023", 6, "13:00", "E09000033", 3, 6, 30, 3, 1, 1, 1, 1],     # longitude outside GB
    ["2023010000006", 2023, "A6", -0.1200, 51.5000, 1, 3, 1, 1, "04/02/2023", 7, "14:00", "E09000033", 3, 6, 30, 3, 1, 1, 1, 1],    # duplicated id (a)
    ["2023010000006", 2023, "A6", -0.1200, 51.5000, 1, 3, 1, 1, "04/02/2023", 7, "15:00", "E09000033", 3, 6, 30, 3, 1, 1, 1, 1],    # duplicated id (b)
    ["2019010000007", 2019, "A7", -0.1200, 51.5000, 1, 3, 1, 1, "05/02/2019", 3, "16:00", "E09000033", 3, 6, 30, 3, 1, 1, 1, 1],    # outside period
    ["2023010000008", 2023, "A8", -0.1200, 51.5000, 1, 9, 1, 1, "06/02/2023", 2, "17:00", "E09000033", 3, 6, 30, 3, 1, 1, 1, 1],    # bad severity
    ["2023010000009", 2023, "A9", -0.1200, 51.5000, 1, 3, 0, 1, "07/02/2023", 3, "18:00", "E09000033", 3, 6, 30, 3, 1, 1, 1, 1],    # zero vehicles
    ["2024010000010", 2024, "B1", -1.8904, 52.4862, 20, 3, 2, 1, "10/06/2024", 2, "", "E08000025", 3, 6, -1, -1, -1, -1, -1, -1],   # missing time + unknown codes
    ["2021010000011", 2021, "B2", -1.5491, 53.8008, 13, 1, 1, 1, "31/10/2021", 1, "01:30", "E08000035", 3, 6, 60, 0, 6, 1, 1, 2],   # DST ambiguous hour, rural fatal
    ["2024010000012", 2024, "B3", -1.5491, 53.8008, 13, 2, 1, 1, "31/03/2024", 1, "01:30", "E08000035", 3, 6, 70, 0, 6, 7, 1, 2],   # DST non-existent hour
]
collisions.append(collisions[0][:])  # exact duplicate row -> removed by cleaning

V_COLS = ["collision_index", "vehicle_reference", "vehicle_type", "sex_of_driver", "age_of_driver", "age_band_of_driver"]
vehicles = [
    ["2023010000001", 1, 9, 1, 34, 6], ["2023010000001", 2, 1, 2, 17, 4],
    ["2023010000002", 1, 9, 1, -1, -1],
    ["2022010000003", 1, 9, 2, 45, 7], ["2022010000003", 2, 11, 1, 52, 8],
    ["2021010000011", 1, 9, 1, 22, 5], ["2024010000012", 1, 9, 1, 29, 5], ["2024010000010", 1, 9, 1, 40, 7],
    ["9999999999999", 1, 9, 1, 40, 7],       # orphan
    ["2023010000004", 0, 9, 1, 40, 7],       # bad vehicle_reference
    ["2023010000005", 1, 9, 1, 150, 11],     # implausible age
]
K_COLS = ["collision_index", "vehicle_reference", "casualty_reference", "casualty_class", "sex_of_casualty",
          "age_of_casualty", "casualty_severity", "casualty_type"]
casualties = [
    ["2023010000001", 1, 1, 1, 1, 34, 3, 9],
    ["2023010000002", 1, 1, 3, 2, 70, 1, 0],
    ["2022010000003", 1, 1, 1, 2, 45, 2, 9], ["2022010000003", 2, 2, 2, 1, 0, 3, 9],
    ["2021010000011", 1, 1, 1, 1, 22, 1, 9], ["2024010000012", 1, 1, 1, 1, -1, 2, 9], ["2024010000010", 1, 1, 1, 1, 40, 3, 9],
    ["8888888888888", 1, 1, 1, 1, 30, 3, 9],  # orphan
    ["2023010000009", 1, 1, 1, 1, 30, 5, 9],  # bad casualty severity
    ["2023010000008", 1, 1, 1, 1, 200, 3, 9], # implausible age
]

guide = [
    ("Collision", "collision_severity", 1, "Fatal"), ("Collision", "collision_severity", 2, "Serious"),
    ("Collision", "collision_severity", 3, "Slight"),
    ("Collision", "police_force", 1, "Metropolitan Police"), ("Collision", "police_force", 6, "Greater Manchester"),
    ("Collision", "police_force", 13, "West Yorkshire"), ("Collision", "police_force", 20, "West Midlands"),
    ("Collision", "day_of_week", 1, "Sunday"), ("Collision", "day_of_week", 2, "Monday"),
    ("Collision", "day_of_week", 3, "Tuesday"), ("Collision", "day_of_week", 4, "Wednesday"),
    ("Collision", "day_of_week", 5, "Thursday"), ("Collision", "day_of_week", 6, "Friday"),
    ("Collision", "day_of_week", 7, "Saturday"),
    ("Collision", "first_road_class", 3, "A"), ("Collision", "first_road_class", 4, "B"),
    ("Collision", "road_type", 3, "Dual carriageway"), ("Collision", "road_type", 6, "Single carriageway"),
    ("Collision", "road_type", -1, "Data missing or out of range"),
    ("Collision", "junction_detail", 0, "Not at junction or within 20 metres"), ("Collision", "junction_detail", 3, "T or staggered junction"),
    ("Collision", "junction_detail", -1, "Data missing or out of range"),
    ("Collision", "light_conditions", 1, "Daylight"), ("Collision", "light_conditions", 4, "Darkness - lights lit"),
    ("Collision", "light_conditions", 6, "Darkness - no lighting"), ("Collision", "light_conditions", 7, "Darkness - lighting unknown"),
    ("Collision", "light_conditions", -1, "Data missing or out of range"),
    ("Collision", "weather_conditions", 1, "Fine no high winds"), ("Collision", "weather_conditions", 2, "Raining no high winds"),
    ("Collision", "weather_conditions", 7, "Fog or mist"), ("Collision", "weather_conditions", 9, "Unknown"),
    ("Collision", "weather_conditions", -1, "Data missing or out of range"),
    ("Collision", "road_surface_conditions", 1, "Dry"), ("Collision", "road_surface_conditions", 2, "Wet or damp"),
    ("Collision", "road_surface_conditions", -1, "Data missing or out of range"),
    ("Collision", "urban_or_rural_area", 1, "Urban"), ("Collision", "urban_or_rural_area", 2, "Rural"),
    ("Collision", "urban_or_rural_area", -1, "Data missing or out of range"),
    ("Vehicle", "vehicle_type", 1, "Pedal cycle"), ("Vehicle", "vehicle_type", 9, "Car"), ("Vehicle", "vehicle_type", 11, "Bus or coach"),
    ("Vehicle", "sex_of_driver", 1, "Male"), ("Vehicle", "sex_of_driver", 2, "Female"),
    ("Vehicle", "age_band_of_driver", 4, "16 - 20"), ("Vehicle", "age_band_of_driver", 5, "21 - 25"),
    ("Vehicle", "age_band_of_driver", 6, "26 - 35"), ("Vehicle", "age_band_of_driver", 7, "36 - 45"),
    ("Vehicle", "age_band_of_driver", 8, "46 - 55"), ("Vehicle", "age_band_of_driver", -1, "Data missing or out of range"),
    ("Casualty", "casualty_class", 1, "Driver or rider"), ("Casualty", "casualty_class", 2, "Passenger"),
    ("Casualty", "casualty_class", 3, "Pedestrian"),
    ("Casualty", "sex_of_casualty", 1, "Male"), ("Casualty", "sex_of_casualty", 2, "Female"),
    ("Casualty", "casualty_severity", 1, "Fatal"), ("Casualty", "casualty_severity", 2, "Serious"),
    ("Casualty", "casualty_severity", 3, "Slight"),
    ("Casualty", "casualty_type", 0, "Pedestrian"), ("Casualty", "casualty_type", 9, "Car occupant"),
]

if __name__ == "__main__":
    pd.DataFrame(collisions, columns=C_COLS).to_csv(HERE / "collisions.csv", index=False)
    pd.DataFrame(vehicles, columns=V_COLS).to_csv(HERE / "vehicles.csv", index=False)
    pd.DataFrame(casualties, columns=K_COLS).to_csv(HERE / "casualties.csv", index=False)
    pd.DataFrame(guide, columns=["table", "field name", "code/format", "label"]).to_csv(HERE / "data_guide.csv", index=False)
    print("fixtures written to", HERE)
