from mcp.server.mcpserver.exceptions import ToolError
import pytest

from ghana_health_mcp import server


def test_compare_places(facilities, monkeypatch):
    fake_places = {
        "Town A": {"lat": 5.68, "lon": -0.166, "display_name": "Town A (test)"},
        "Town B": {"lat": 6.69, "lon": -1.61, "display_name": "Town B (test)"},
    }
    monkeypatch.setattr(server, "geocode", lambda place: fake_places[place])
    rows = server.compare_places(["Town A", "Town B"], radius_km=5)
    assert [r["place"] for r in rows] == ["Town A", "Town B"]
    assert rows[0]["nearest_hospital"] == "Test Hospital Alpha"
    assert rows[1]["nearest_hospital"] == "Test Hospital Delta"
    assert rows[1]["hospital_km"] == 0.0


def test_compare_places_counts_hospitals_within_radius(facilities, monkeypatch):
    fake_places = {
        # Next to Hospital Alpha and Clinic Bravo; Pharmacy Charlie is ~10 km away.
        "Town A": {"lat": 5.68, "lon": -0.166, "display_name": "Town A (test)"},
        # On Clinic Bravo; Hospital Alpha is ~1.2 km away, outside a 1 km radius.
        "Town C": {"lat": 5.69, "lon": -0.166, "display_name": "Town C (test)"},
    }
    monkeypatch.setattr(server, "geocode", lambda place: fake_places[place])

    rows = server.compare_places(["Town A"], radius_km=5)
    assert rows[0]["facilities_within_radius"] == 2
    assert rows[0]["hospitals_within_radius"] == 1

    rows = server.compare_places(["Town C"], radius_km=1)
    assert rows[0]["facilities_within_radius"] == 1
    assert rows[0]["hospitals_within_radius"] == 0
    # Existing fields are still present.
    assert set(rows[0]) >= {
        "place", "nearest_hospital", "hospital_km",
        "nearest_clinic", "clinic_km", "facilities_within_radius",
    }


def test_compare_places_rejects_empty_list(facilities):
    with pytest.raises(ToolError):
        server.compare_places([])