"""Load health facilities from a GeoJSON file.

GeoJSON is a text format for map data. Each "feature" has:
  - geometry: where it is (a Point, or a Polygon outline for a building)
  - properties: facts about it (name, amenity, ...)

We turn every feature into one simple Facility with a single lat/lon.
A hospital drawn as a building outline (Polygon) gets reduced to its
centre point, so every facility can be measured the same way.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

# Project root = three folders up from this file (src/ghana_health_mcp/data.py).
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_PATH = PROJECT_ROOT / "data" / "facilities.geojson"

# The same tag can be spelled differently depending on the export format.
# OSM uses "operator:type"; shapefiles cut names to 10 characters.
NAME_KEYS = ("name", "name:en", "name_en")
AMENITY_KEYS = ("amenity",)
HEALTHCARE_KEYS = ("healthcare",)
OPERATOR_TYPE_KEYS = ("operator_type", "operator:type", "operator_ty", "operator_t")
OSM_ID_KEYS = ("osm_id", "id", "@id")


@dataclass
class Facility:
    name: str
    amenity: str        # e.g. hospital, clinic, pharmacy, doctors
    healthcare: str     # OSM healthcare tag, often similar to amenity
    operator_type: str  # e.g. public, private, government, religious
    lat: float
    lon: float
    osm_id: str = ""

    @property
    def kind(self) -> str:
        """Best single label for the facility type."""
        if self.amenity != "unknown":
            return self.amenity
        return self.healthcare

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["kind"] = self.kind
        return d


def _first(props: dict[str, Any], keys: tuple[str, ...], default: str = "unknown") -> str:
    """Return the first non-empty value found under any of the given keys."""
    for key in keys:
        value = props.get(key)
        if value not in (None, ""):
            return str(value).strip()
    return default


def _ring_centre(ring: list[list[float]]) -> tuple[float, float]:
    """Average of a polygon outline's corner points, as (lon, lat).

    GeoJSON repeats the first corner at the end to close the shape,
    so we drop that last point before averaging.
    """
    points = ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else ring
    lon = sum(p[0] for p in points) / len(points)
    lat = sum(p[1] for p in points) / len(points)
    return lon, lat


def geometry_to_point(geometry: dict[str, Any] | None) -> tuple[float, float] | None:
    """Reduce any supported geometry to one (lon, lat) point. None if unusable."""
    if not geometry:
        return None
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if not coords:
        return None
    if gtype == "Point":
        return float(coords[0]), float(coords[1])
    if gtype == "Polygon":
        return _ring_centre(coords[0])            # coords[0] is the outer outline
    if gtype == "MultiPolygon":
        return _ring_centre(coords[0][0])         # outline of the first polygon
    return None


def feature_to_facility(feature: dict[str, Any]) -> Facility | None:
    point = geometry_to_point(feature.get("geometry"))
    if point is None:
        return None
    lon, lat = point
    props = feature.get("properties") or {}
    return Facility(
        name=_first(props, NAME_KEYS, default="(unnamed)"),
        amenity=_first(props, AMENITY_KEYS).lower(),
        healthcare=_first(props, HEALTHCARE_KEYS).lower(),
        operator_type=_first(props, OPERATOR_TYPE_KEYS).lower(),
        lat=lat,
        lon=lon,
        osm_id=_first(props, OSM_ID_KEYS, default=""),
    )


def load_facilities(path: str | Path | None = None) -> list[Facility]:
    """Read a GeoJSON file and return a list of Facility objects.

    Path order: the argument, then the GHANA_HEALTH_DATA environment
    variable, then data/facilities.geojson in the project.
    """
    path = Path(path or os.environ.get("GHANA_HEALTH_DATA") or DEFAULT_DATA_PATH)
    if not path.exists():
        raise FileNotFoundError(
            f"No facility data at {path}. Download the HDX files and run "
            "scripts/prepare_data.py first (see README)."
        )
    with path.open(encoding="utf-8") as f:
        collection = json.load(f)
    facilities = []
    for feature in collection.get("features", []):
        facility = feature_to_facility(feature)
        if facility is not None:
            facilities.append(facility)
    return facilities
