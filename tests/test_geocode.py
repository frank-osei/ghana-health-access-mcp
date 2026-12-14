"""Check the geocoder's cache without touching the internet."""

import json

from ghana_health_mcp import geocode as geo_mod


def test_cache_hit_skips_the_network(tmp_path, monkeypatch):
    cache = tmp_path / "cache.json"
    cache.write_text(json.dumps({"madina, accra": {"lat": 5.68, "lon": -0.16, "display_name": "Madina"}}))

    def no_network(*args, **kwargs):
        raise AssertionError("should not call Nominatim when the answer is cached")

    monkeypatch.setattr(geo_mod.httpx, "get", no_network)
    result = geo_mod.geocode("  Madina, Accra ", cache_path=cache)
    assert result["lat"] == 5.68
