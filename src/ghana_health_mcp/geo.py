"""Distance on the Earth's surface.

Latitude and longitude are angles, not flat x/y numbers, so we can't use
Pythagoras. The haversine formula treats the Earth as a sphere and gives
the straight-line ("as the crow flies") distance between two points.

Limitation: real road distance is longer than this.
"""

from math import asin, cos, radians, sin, sqrt

# Average radius of the Earth in kilometres.
EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the straight-line distance in km between two (lat, lon) points."""
    # Step 1: convert degrees to radians, because sin() and cos() expect radians.
    lat1_r, lon1_r, lat2_r, lon2_r = map(radians, (lat1, lon1, lat2, lon2))

    # Differences between the two points.
    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r

    # Step 2: a number between 0 and 1 that measures how far apart the points are.
    a = sin(dlat / 2) ** 2 + cos(lat1_r) * cos(lat2_r) * sin(dlon / 2) ** 2

    # Step 3: turn that into an angle at the Earth's centre, then into km.
    central_angle = 2 * asin(sqrt(a))
    return EARTH_RADIUS_KM * central_angle


def is_valid_coordinate(lat: float, lon: float) -> bool:
    """True if lat is between -90 and 90 and lon is between -180 and 180."""
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0
