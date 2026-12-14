"""Turn a place name ("Madina, Accra") into coordinates, politely.

We use Nominatim, OpenStreetMap's free search service run by volunteers.
Its usage policy asks for three things, and this file does all three:
  1. At most 1 request per second.
  2. A User-Agent header that names our app.
  3. Cache results so we don't ask twice for the same place.
Policy: https://operations.osmfoundation.org/policies/nominatim/
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path

import httpx

from .data import PROJECT_ROOT

log = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
DEFAULT_USER_AGENT = (
    "ghana-health-access-mcp/0.1 "
    "(set NOMINATIM_USER_AGENT to your repo URL)"
)
CACHE_PATH = PROJECT_ROOT / "data" / "geocode_cache.json"
MIN_SECONDS_BETWEEN_CALLS = 1.0

_lock = threading.Lock()
_last_call = 0.0


def _load_cache(path: Path) -> dict[str, dict]:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            log.warning("Geocode cache was unreadable; starting fresh.")
    return {}


def _save_cache(path: Path, cache: dict[str, dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")


def _wait_for_rate_limit() -> None:
    """Sleep if the last call was less than 1 second ago. Do not remove this."""
    global _last_call
    with _lock:
        elapsed = time.monotonic() - _last_call
        if elapsed < MIN_SECONDS_BETWEEN_CALLS:
            time.sleep(MIN_SECONDS_BETWEEN_CALLS - elapsed)
        _last_call = time.monotonic()


def geocode(place: str, cache_path: Path = CACHE_PATH) -> dict | None:
    """Look up a place in Ghana. Returns {"lat", "lon", "display_name"} or None."""
    key = place.strip().lower()
    cache = _load_cache(cache_path)
    if key in cache:
        log.info("Geocode cache hit: %s", place)
        return cache[key]

    _wait_for_rate_limit()
    headers = {"User-Agent": os.environ.get("NOMINATIM_USER_AGENT", DEFAULT_USER_AGENT)}
    params = {"q": place, "format": "jsonv2", "limit": 1, "countrycodes": "gh"}
    response = httpx.get(NOMINATIM_URL, params=params, headers=headers, timeout=20)
    response.raise_for_status()
    results = response.json()
    if not results:
        return None

    top = results[0]
    found = {
        "lat": float(top["lat"]),
        "lon": float(top["lon"]),
        "display_name": top.get("display_name", place),
    }
    cache[key] = found
    _save_cache(cache_path, cache)
    return found
