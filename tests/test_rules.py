"""One small hand-made sample per rule: which rows pass, which fail."""
import pandas as pd
import pytest

from src.validation.rules import RULES

R = {r.rule_id: r for r in RULES}
CTX = {"collision_ids": {"A", "B"}, "start_year": 2021, "end_year": 2025}


def run(rule_id, df):
    return R[rule_id].check(df, CTX).tolist()


def test_exactly_15_rules_with_expected_split():
    assert len(RULES) == 15
    counts = pd.Series([r.dataset for r in RULES]).value_counts().to_dict()
    assert counts == {"collisions": 7, "vehicles": 4, "casualties": 4}
    assert len({r.rule_id for r in RULES}) == 15


@pytest.mark.parametrize("rule_id", ["C01", "V01", "K01"])
def test_not_null(rule_id):
    df = pd.DataFrame({"collision_index": ["A", None, "  ", pd.NA]})
    assert run(rule_id, df) == [True, False, False, False]


def test_unique_flags_every_copy():
    df = pd.DataFrame({"collision_index": ["A", "B", "B", "C"]})
    assert run("C02", df) == [True, False, False, True]


def test_latitude_range():
    df = pd.DataFrame({"latitude": [51.5, 48.9, 61.0, None, "x"]})
    assert run("C03", df) == [True, False, True, False, False]


def test_longitude_range():
    df = pd.DataFrame({"longitude": [-0.12, -8.5, 2.0, 5.5, None]})
    assert run("C04", df) == [True, False, True, False, False]


def test_date_in_period():
    df = pd.DataFrame({"collision_date": pd.to_datetime(["2021-01-01", "2025-12-31", "2020-12-31", None])})
    assert run("C05", df) == [True, True, False, False]


@pytest.mark.parametrize("rule_id,col", [("C06", "collision_severity"), ("K03", "casualty_severity")])
def test_severity(rule_id, col):
    df = pd.DataFrame({col: [1, 2, 3, 0, 4, None]})
    assert run(rule_id, df) == [True, True, True, False, False, False]


def test_vehicles_and_casualties():
    df = pd.DataFrame({"number_of_vehicles": [1, 0, 2, None], "number_of_casualties": [1, 1, 0, 1]})
    assert run("C07", df) == [True, False, False, False]


@pytest.mark.parametrize("rule_id", ["V02", "K02"])
def test_referential_integrity(rule_id):
    df = pd.DataFrame({"collision_index": ["A", "Z", None]})
    assert run(rule_id, df) == [True, False, False]


def test_vehicle_reference():
    df = pd.DataFrame({"vehicle_reference": [1, 0, -1, None, 3]})
    assert run("V03", df) == [True, False, False, False, True]


def test_driver_age():
    df = pd.DataFrame({"age_of_driver": [17, -1, 0, 111, None, 110]})
    assert run("V04", df) == [True, True, False, False, False, True]


def test_casualty_age():
    df = pd.DataFrame({"age_of_casualty": [0, -1, 110, 111, None]})
    assert run("K04", df) == [True, True, True, False, False]
