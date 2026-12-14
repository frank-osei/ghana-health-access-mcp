import pytest

from ghana_health_mcp.data import load_facilities

from .conftest import FIXTURE


def test_loads_points_and_polygons():
    facilities = load_facilities(FIXTURE)
    assert len(facilities) == 5


def test_polygon_is_reduced_to_its_centre():
    delta = next(f for f in load_facilities(FIXTURE) if f.name == "Test Hospital Delta")
    assert delta.lat == pytest.approx(6.69)
    assert delta.lon == pytest.approx(-1.61)


def test_missing_fields_and_both_operator_spellings():
    by_id = {f.osm_id: f for f in load_facilities(FIXTURE)}
    assert by_id["1"].operator_type == "public"        # from "operator:type"
    assert by_id["4"].operator_type == "government"    # from "operator_type"
    assert by_id["5"].name == "(unnamed)"
    assert by_id["5"].amenity == "unknown"
    assert by_id["5"].kind == "doctors"                # falls back to healthcare tag


def test_missing_file_gives_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="prepare_data"):
        load_facilities(tmp_path / "nope.geojson")
