import pandas as pd

from src.geospatial.grid import add_grid_columns, cell_id, snap
from src.ingestion.data_guide import normalise_code, parse_data_guide
from src.transformation.lookups import UNKNOWN, Lookup, decode, standardise_label
from tests.conftest import FIXTURES


# ------------------------------------------------------------------ grid snapping
def test_snap_to_cell_centre():
    assert snap(51.51, 0.5) == 51.75
    assert snap(-0.13, 0.5) == -0.25
    assert snap(51.0, 0.5) == 51.25          # lower edge belongs to the cell above it
    assert snap(51.49, 0.25) == 51.375


def test_cell_id_and_frame():
    assert cell_id(51.51, -0.13, 0.5) == "51.7500_-0.2500"
    df = pd.DataFrame({"latitude": [51.51, 51.74, None], "longitude": [-0.13, -0.01, 1.0]})
    out = add_grid_columns(df, 0.5)
    assert out["cell_id"].tolist()[:2] == ["51.7500_-0.2500", "51.7500_-0.2500"]  # same cell
    assert out["cell_id"].iloc[2] is None


# ------------------------------------------------------------------ data guide + decoding
def test_normalise_code():
    assert [normalise_code(v) for v in ["1", 1, 1.0, " 7 ", "-1", None, "", "E09"]] == \
           ["1", "1", "1", "7", "-1", None, None, "E09"]


def test_parse_guide_csv():
    g = parse_data_guide(FIXTURES / "data_guide.csv")
    assert set(g.columns) == {"table_name", "field_name", "code", "label"}
    row = g[(g.field_name == "weather_conditions") & (g.code == "7")]
    assert row["label"].item() == "Fog or mist"


def test_parse_guide_xlsx_with_title_rows_and_blank_field_names(tmp_path):
    """Real guides have title rows above the header and field names only on the first row of a block."""
    rows = [["Road Safety Data guide", None, None, None], [None, None, None, None],
            ["table", "field name", "code/format", "label"],
            ["Collision", "light_conditions", 1, "Daylight"],
            [None, None, 6, "Darkness - no lighting"],
            ["Collision", "speed_limit", "numeric", "Speed limit"]]
    path = tmp_path / "guide.xlsx"
    pd.DataFrame(rows).to_excel(path, header=False, index=False, sheet_name="2025_code_list")
    g = parse_data_guide(path)
    lc = g[g.field_name == "light_conditions"].set_index("code")["label"].to_dict()
    assert lc == {"1": "Daylight", "6": "Darkness - no lighting"}


def test_standardise_unknown_labels():
    assert standardise_label("Data missing or out of range") == UNKNOWN
    assert standardise_label("Unknown (self reported)") == UNKNOWN
    assert standardise_label(None) == UNKNOWN
    assert standardise_label("Darkness - lighting unknown") == "Darkness - lighting unknown"  # a real category


def test_decode_uses_table_specific_rows(lookup):
    m = lookup.labels("collisions", "weather_conditions")
    out = decode(pd.Series([1, 7, -1, 99, None]), m).tolist()
    assert out == ["Fine no high winds", "Fog or mist", UNKNOWN, UNKNOWN, UNKNOWN]


def test_lookup_prefers_matching_table():
    guide = pd.DataFrame({"table_name": ["vehicle", "casualty"], "field_name": ["sex", "sex"],
                          "code": ["1", "1"], "label": ["Male driver", "Male casualty"]})
    lk = Lookup(guide)
    assert lk.labels("casualties", "sex") == {"1": "Male casualty"}
    assert lk.labels("vehicles", "sex") == {"1": "Male driver"}
