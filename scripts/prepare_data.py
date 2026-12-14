"""Turn the HDX download(s) into one clean file: data/facilities.geojson.

Usage (PowerShell, one line):
  uv run python scripts/prepare_data.py "C:\\Users\\you\\Downloads\\hotosm_gha_health_facilities_points_geojson.zip" "C:\\Users\\you\\Downloads\\hotosm_gha_health_facilities_polygons_geojson.zip"

You can pass .zip files or plain .geojson files. The script:
  1. Reads every GeoJSON inside them.
  2. Prints the field names it found, so you can check them.
  3. Reduces each facility to one point and keeps the useful fields.
  4. Writes data/facilities.geojson and prints a summary.

print() is fine here: this is a normal script, not the MCP server.
"""

from __future__ import annotations

import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

# Let this script import our package from the src/ folder.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ghana_health_mcp.data import DEFAULT_DATA_PATH, feature_to_facility  # noqa: E402


def read_features(path: Path) -> list[dict]:
    """Return all GeoJSON features from a .zip or .geojson/.json file."""
    features: list[dict] = []
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as zf:
            for name in zf.namelist():
                if name.lower().endswith((".geojson", ".json")):
                    data = json.loads(zf.read(name).decode("utf-8"))
                    features.extend(data.get("features", []))
                    print(f"  {path.name} -> {name}: {len(data.get('features', []))} features")
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        features.extend(data.get("features", []))
        print(f"  {path.name}: {len(data.get('features', []))} features")
    return features


def main(args: list[str]) -> int:
    if not args:
        print(__doc__)
        return 1

    all_features: list[dict] = []
    for arg in args:
        path = Path(arg)
        if not path.exists():
            print(f"File not found: {path}")
            return 1
        all_features.extend(read_features(path))

    if not all_features:
        print("No features found. Did you download the GeoJSON zips (not SHP or KML)?")
        return 1

    # Step 2: show the field names so you can check data.py looks for the right ones.
    keys = Counter(k for f in all_features for k in (f.get("properties") or {}))
    print("\nField names found (field: how many features have it):")
    for key, count in keys.most_common():
        print(f"  {key}: {count}")

    # Step 3: one point per facility, with the fields we use.
    out_features = []
    seen_ids = set()
    for feature in all_features:
        facility = feature_to_facility(feature)
        if facility is None:
            continue
        if facility.osm_id and facility.osm_id in seen_ids:
            continue  # skip exact duplicates
        seen_ids.add(facility.osm_id)
        props = facility.to_dict()
        props.pop("lat")
        props.pop("lon")
        out_features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [round(facility.lon, 6), round(facility.lat, 6)]},
            "properties": props,
        })

    # Step 4: write the file and summarise.
    DEFAULT_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_DATA_PATH.write_text(
        json.dumps({"type": "FeatureCollection", "features": out_features}, ensure_ascii=False),
        encoding="utf-8",
    )
    kinds = Counter(f["properties"]["kind"] for f in out_features)
    print(f"\nWrote {len(out_features)} facilities to {DEFAULT_DATA_PATH}")
    print("By type:")
    for kind, count in kinds.most_common():
        print(f"  {kind}: {count}")
    if kinds.get("unknown", 0) > len(out_features) * 0.3:
        print("\nWARNING: many facilities have type 'unknown'. Check the field names above "
              "and update AMENITY_KEYS / HEALTHCARE_KEYS in src/ghana_health_mcp/data.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
