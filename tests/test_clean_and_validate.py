import pandas as pd
import pytest

from src.transformation.clean import clean_casualties, clean_collisions, clean_vehicles, parse_date, parse_hour
from src.transformation.columns import MissingColumnError, resolve_columns, COLLISION_COLUMNS
from src.validation.validate import validate_frames


def test_parse_date_and_hour():
    d = parse_date(pd.Series(["15/03/2023", "2023-03-15", "31/02/2023", None]))
    assert d.iloc[0] == d.iloc[1] == pd.Timestamp("2023-03-15")
    assert d.iloc[2:].isna().all()
    assert parse_hour(pd.Series(["02:30", "23:59", "", "25:00"])).tolist()[:2] == [2, 23]
    assert parse_hour(pd.Series(["", "25:00"])).isna().all()


def test_column_aliases_old_names():
    cols = ["accident_index", "longitude", "latitude", "accident_severity", "number_of_vehicles",
            "number_of_casualties", "date", "time"]
    m = resolve_columns(cols, COLLISION_COLUMNS, "collisions")
    assert m["collision_index"] == "accident_index" and m["collision_severity"] == "accident_severity"


def test_missing_required_column_is_a_clear_error():
    with pytest.raises(MissingColumnError, match="collision_index"):
        resolve_columns(["latitude"], COLLISION_COLUMNS, "collisions")


def test_clean_collisions(raw_frames, lookup):
    df, stats = clean_collisions(raw_frames["collisions"], lookup, cell_deg=0.5)
    assert stats["exact_duplicates_removed"] == 1
    r1 = df[df.collision_index == "2023010000001"].iloc[0]
    assert r1["hour"] == 2 and r1["weekday"] == "Wednesday" and r1["severity_label"] == "Slight"
    assert r1["light_conditions_label"] == "Darkness - lights lit"
    # 02:30 GMT in March -> 02:00 UTC
    assert r1["collision_hour_utc"] == pd.Timestamp("2023-03-15 02:00")
    r2 = df[df.collision_index == "2023010000002"].iloc[0]
    assert r2["is_fatal"] and r2["weather_conditions_label"] == "Fog or mist"
    assert r2["collision_hour_utc"] == pd.Timestamp("2023-07-01 22:00")  # BST -> UTC
    unknowns = df[df.collision_index == "2024010000010"].iloc[0]
    assert unknowns["junction_detail_label"] == "Unknown" and unknowns["weather_conditions_label"] == "Unknown" and pd.isna(unknowns["speed_limit"]) and pd.isna(unknowns["hour"])
    dst_gap = df[df.collision_index == "2024010000012"].iloc[0]  # 01:30 does not exist on 31/03/2024
    assert dst_gap["collision_hour_utc"] == pd.Timestamp("2024-03-31 01:00")


def test_validation_on_fixtures(raw_frames, lookup):
    c, _ = clean_collisions(raw_frames["collisions"], lookup, 0.5)
    v, _ = clean_vehicles(raw_frames["vehicles"], lookup)
    k, _ = clean_casualties(raw_frames["casualties"], lookup)
    results, valid, rejected, summary = validate_frames({"collisions": c, "vehicles": v, "casualties": k}, "test")
    assert len(results) == 15
    by_id = results.set_index("rule_id")
    assert by_id.loc["C02", "failed"] == 2          # both copies of the duplicated id
    assert by_id.loc["C03", "failed"] == 1          # missing latitude
    assert by_id.loc["C04", "failed"] == 2          # missing + outside GB longitude
    assert by_id.loc["C05", "failed"] == 1
    assert by_id.loc["C06", "failed"] == 1
    assert by_id.loc["C07", "failed"] == 1
    assert by_id.loc["V02", "failed"] == 1 and by_id.loc["V03", "failed"] == 1 and by_id.loc["V04", "failed"] == 1
    assert by_id.loc["K02", "failed"] == 1 and by_id.loc["K03", "failed"] == 1 and by_id.loc["K04", "failed"] == 1
    # pass-rate formula
    assert summary["overall_pass_rate"] == pytest.approx(results["passed"].sum() / results["total_records"].sum())
    # bad geo is isolated: those collisions are not in the valid set but are in the rejected log
    assert summary["geo_invalid_isolated"] == 2
    assert not valid["collisions"]["collision_index"].isin(["2023010000004", "2023010000005"]).any()
    assert set(rejected.loc[rejected.rule_id.isin(["C03", "C04"]), "record_key"]) == {"2023010000004", "2023010000005"}
    assert len(valid["collisions"]) == 6
