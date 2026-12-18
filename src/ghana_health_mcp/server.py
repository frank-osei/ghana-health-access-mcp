"""The MCP server: five tools an AI agent can call.

Each tool is a normal Python function with:
  - a name (the function name),
  - typed inputs (lat: float, ...),
  - a docstring, which the AI model READS to decide when to call the tool.
    Docstrings here are prompts, so they are written for the model.

The server talks to the agent over stdio (standard input/output).
NEVER use print() in this file: it would corrupt those messages.
Use the `log` object instead; it writes to data/server.log.
"""

from __future__ import annotations

import logging
from collections import Counter

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .data import PROJECT_ROOT, Facility, load_facilities
from .geo import haversine_km, is_valid_coordinate
from .geocode import geocode

log = logging.getLogger("ghana_health_mcp")

ATTRIBUTION = (
    "Data (c) OpenStreetMap contributors, ODbL. Export by the Humanitarian "
    "OpenStreetMap Team via HDX (data dated 1 Dec 2026). Distances are "
    "straight-line, not road distance."
)

mcp = MCPServer(
    name="ghana-health",
    instructions=(
        "Tools for finding health facilities in Ghana (hospitals, clinics, "
        "pharmacies, doctors) and measuring straight-line distance to them. "
        "Use access_report when the user names a town. " + ATTRIBUTION
    ),
)

# ---------------------------------------------------------------------------
# Data is loaded once, the first time a tool needs it, then kept in memory.
# ---------------------------------------------------------------------------
_facilities: list[Facility] | None = None


def get_facilities() -> list[Facility]:
    global _facilities
    if _facilities is None:
        try:
            _facilities = load_facilities()
        except FileNotFoundError as exc:
            # ToolError messages are shown to the agent, so it can explain the problem.
            raise ToolError(str(exc)) from exc
        log.info("Loaded %d facilities", len(_facilities))
    return _facilities


def set_facilities(facilities: list[Facility] | None) -> None:
    """Replace the loaded data. Used by the tests."""
    global _facilities
    _facilities = facilities


def _matches(facility: Facility, amenity: str | None) -> bool:
    """True if no filter is given, or the facility's amenity/healthcare tag matches."""
    if not amenity:
        return True
    wanted = amenity.strip().lower()
    return wanted in (facility.amenity, facility.healthcare)


def _check_coordinates(lat: float, lon: float) -> None:
    if not is_valid_coordinate(lat, lon):
        raise ToolError(f"Invalid coordinates: lat={lat}, lon={lon}")


def _with_distance(facility: Facility, lat: float, lon: float) -> dict:
    d = facility.to_dict()
    d["distance_km"] = round(haversine_km(lat, lon, facility.lat, facility.lon), 2)
    return d


# ---------------------------------------------------------------------------
# Tool 1
# ---------------------------------------------------------------------------
@mcp.tool()
def dataset_summary() -> dict:
    """Describe the loaded Ghana health facility data: total count, counts by
    facility type and operator type, the area covered, and the data licence.
    Call this first if you are unsure what facility types exist."""
    facilities = get_facilities()
    lats = [f.lat for f in facilities]
    lons = [f.lon for f in facilities]
    return {
        "total_facilities": len(facilities),
        "by_type": dict(Counter(f.kind for f in facilities).most_common()),
        "by_operator_type": dict(Counter(f.operator_type for f in facilities).most_common()),
        "bounding_box": {
            "min_lat": min(lats, default=None), "max_lat": max(lats, default=None),
            "min_lon": min(lons, default=None), "max_lon": max(lons, default=None),
        },
        "attribution": ATTRIBUTION,
    }


# ---------------------------------------------------------------------------
# Tool 2
# ---------------------------------------------------------------------------
@mcp.tool()
def nearest_facilities(lat: float, lon: float, k: int = 5, amenity: str | None = None) -> list[dict]:
    """Find the k health facilities closest to a point in Ghana.

    lat, lon: the starting point in decimal degrees (Accra is about 5.6, -0.19).
    k: how many to return (1 to 50).
    amenity: optional filter such as "hospital", "clinic", "pharmacy" or "doctors".
    Returns facilities sorted nearest first, each with distance_km (straight line)."""
    _check_coordinates(lat, lon)
    k = max(1, min(int(k), 50))
    candidates = [f for f in get_facilities() if _matches(f, amenity)]
    candidates.sort(key=lambda f: haversine_km(lat, lon, f.lat, f.lon))
    return [_with_distance(f, lat, lon) for f in candidates[:k]]


# ---------------------------------------------------------------------------
# Tool 3
# ---------------------------------------------------------------------------
@mcp.tool()
def facilities_within(
    lat: float, lon: float, radius_km: float = 5.0, amenity: str | None = None, limit: int = 50
) -> dict:
    """Count and list health facilities within radius_km of a point in Ghana.

    Use this to answer "how many clinics are within 5 km of X?".
    amenity: optional filter such as "hospital", "clinic", "pharmacy" or "doctors".
    limit: the most facilities to list (the count is always the full total)."""
    _check_coordinates(lat, lon)
    if radius_km <= 0 or radius_km > 500:
        raise ToolError("radius_km must be greater than 0 and at most 500")
    hits = [
        _with_distance(f, lat, lon)
        for f in get_facilities()
        if _matches(f, amenity) and haversine_km(lat, lon, f.lat, f.lon) <= radius_km
    ]
    hits.sort(key=lambda d: d["distance_km"])
    return {
        "radius_km": radius_km,
        "amenity": amenity or "any",
        "count": len(hits),
        "by_type": dict(Counter(h["kind"] for h in hits).most_common()),
        "facilities": hits[: max(1, min(int(limit), 200))],
    }


# ---------------------------------------------------------------------------
# Tool 4
# ---------------------------------------------------------------------------
@mcp.tool()
def search_facilities(query: str, amenity: str | None = None, limit: int = 10) -> list[dict]:
    """Search Ghana health facilities by name (case-insensitive, partial match),
    for example "Korle Bu" or "Tamale Teaching". Optional amenity filter.
    Returns name, type, operator type and coordinates."""
    q = query.strip().lower()
    if not q:
        raise ToolError("query must not be empty")
    hits = [f.to_dict() for f in get_facilities() if q in f.name.lower() and _matches(f, amenity)]
    return hits[: max(1, min(int(limit), 100))]


# ---------------------------------------------------------------------------
# Tool 5
# ---------------------------------------------------------------------------
@mcp.tool()
def access_report(place: str, radius_km: float = 10.0) -> dict:
    """Health access report for a named place in Ghana, e.g. "Madina, Accra"
    or "Bolgatanga". Looks up the place's coordinates, then returns the
    nearest hospital, clinic and pharmacy with straight-line distances, and
    how many facilities of each type lie within radius_km.
    Best tool for questions like "How far is the nearest hospital from X?"."""
    try:
        location = geocode(place)
    except httpx.HTTPError as exc:
        raise ToolError(f"Could not reach the Nominatim geocoder: {exc}") from exc
    if location is None:
        raise ToolError(f"Could not find '{place}' in Ghana. Try adding the region or city.")
    lat, lon = location["lat"], location["lon"]

    nearest = {}
    for kind in ("hospital", "clinic", "pharmacy"):
        found = nearest_facilities(lat, lon, k=1, amenity=kind)
        nearest[kind] = found[0] if found else None

    within = facilities_within(lat, lon, radius_km=radius_km, limit=1)
    return {
        "place": place,
        "matched_location": location["display_name"],
        "lat": lat,
        "lon": lon,
        "nearest": nearest,
        "within_radius": {"radius_km": radius_km, "count": within["count"], "by_type": within["by_type"]},
        "attribution": ATTRIBUTION,
    }



# ---------------------------------------------------------------------------
# Tool 6 (my improvement): compare several towns at once
# ---------------------------------------------------------------------------
@mcp.tool()
def compare_places(places: list[str], radius_km: float = 10.0) -> list[dict]:
    """Compare health access across several named places in Ghana, e.g.
    ["Madina, Accra", "Tamale", "Bolgatanga"]. For each place returns the
    straight-line distance to the nearest hospital and clinic, how many
    facilities lie within radius_km (facilities_within_radius), and how many
    of those are hospitals (hospitals_within_radius). Use this when the user wants a table
    comparing towns. Maximum 10 places."""
    if not places:
        raise ToolError("places must contain at least one place name")
    if len(places) > 10:
        raise ToolError("compare at most 10 places at a time")
    rows = []
    for place in places:
        report = access_report(place, radius_km=radius_km)
        hospital = report["nearest"]["hospital"]
        clinic = report["nearest"]["clinic"]
        rows.append({
            "place": place,
            "nearest_hospital": hospital["name"] if hospital else None,
            "hospital_km": hospital["distance_km"] if hospital else None,
            "nearest_clinic": clinic["name"] if clinic else None,
            "clinic_km": clinic["distance_km"] if clinic else None,
            "facilities_within_radius": report["within_radius"]["count"],
            "hospitals_within_radius": report["within_radius"]["by_type"].get("hospital", 0),
        })
    return rows

def main() -> None:
    """Entry point for the `ghana-health-mcp` command."""
    log_path = PROJECT_ROOT / "data" / "server.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        force=True,  # replace any logging the SDK set up, so logs go to the file
    )
    log.info("Starting ghana-health MCP server (stdio)")
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
