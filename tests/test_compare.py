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
    assert rows[0]["hospitals_within_radius"] == 1
    assert rows[1]["hospitals_within_radius"] == 1


def test_compare_places_rejects_empty_list(facilities):
    with pytest.raises(ToolError):
        server.compare_places([])