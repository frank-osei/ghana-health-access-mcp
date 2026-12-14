"""Test the five tools on made-up data. No internet needed."""

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from ghana_health_mcp import server


def test_dataset_summary(facilities):
    summary = server.dataset_summary()
    assert summary["total_facilities"] == 5
    assert summary["by_type"]["hospital"] == 2
    assert "OpenStreetMap" in summary["attribution"]


def test_nearest_hospital_is_sorted_and_filtered(facilities):
    results = server.nearest_facilities(lat=5.68, lon=-0.166, k=2, amenity="hospital")
    assert [r["name"] for r in results] == ["Test Hospital Alpha", "Test Hospital Delta"]
    assert results[0]["distance_km"] < results[1]["distance_km"]


def test_bad_coordinates_are_rejected(facilities):
    with pytest.raises(ToolError):
        server.nearest_facilities(lat=200, lon=0)


def test_facilities_within_radius(facilities):
    result = server.facilities_within(lat=5.68, lon=-0.166, radius_km=5)
    assert result["count"] == 2  # Alpha and Bravo; Charlie is about 11 km away
    assert result["by_type"] == {"hospital": 1, "clinic": 1}


def test_search_facilities_partial_and_case_insensitive(facilities):
    assert [r["name"] for r in server.search_facilities("bravo")] == ["Test Clinic Bravo"]
    assert len(server.search_facilities("test", amenity="hospital")) == 2
    with pytest.raises(ToolError):
        server.search_facilities("   ")


def test_access_report_uses_geocoder(facilities, monkeypatch):
    # Pretend Nominatim answered, so the test needs no internet.
    fake = {"lat": 5.68, "lon": -0.166, "display_name": "Madina (test)"}
    monkeypatch.setattr(server, "geocode", lambda place: fake)
    report = server.access_report("Madina, Accra", radius_km=5)
    assert report["nearest"]["hospital"]["name"] == "Test Hospital Alpha"
    assert report["nearest"]["clinic"]["name"] == "Test Clinic Bravo"
    assert report["within_radius"]["count"] == 2


def test_access_report_unknown_place(facilities, monkeypatch):
    monkeypatch.setattr(server, "geocode", lambda place: None)
    with pytest.raises(ToolError, match="Could not find"):
        server.access_report("Nowhere-ville")


def test_no_data_gives_clear_message(monkeypatch, tmp_path):
    monkeypatch.setenv("GHANA_HEALTH_DATA", str(tmp_path / "missing.geojson"))
    server.set_facilities(None)
    with pytest.raises(ToolError, match="prepare_data"):
        server.dataset_summary()
