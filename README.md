# Ghana Health Access MCP

An MCP server that lets AI agents answer "how far is care?" anywhere in Ghana, using OpenStreetMap data.

Ask your agent "How far is the nearest hospital from Madina?" and it calls these tools to answer with real map data.

![Demo: Claude Code calling the compare_places tool](docs/demo.gif)

## What it does

It gives any MCP-compatible agent (Claude Code, VS Code + Copilot, OpenCode) six tools:

| Tool | What it answers |
|---|---|
| `dataset_summary` | How many facilities are loaded, of which types |
| `nearest_facilities` | The k closest facilities to a point, optionally only hospitals, clinics, etc. |
| `facilities_within` | How many facilities are within X km of a point |
| `search_facilities` | Find a facility by name, e.g. "Korle Bu" |
| `access_report` | Full report for a named town: nearest hospital, clinic and pharmacy, plus counts nearby |
| `compare_places` | Side-by-side access table for several towns, in one call: nearest hospital and clinic, total facilities and hospitals within the radius |

## One real finding

Within 10 km (straight line) of Madina, Accra, the OpenStreetMap data lists **364 health facilities, including 43 hospitals**. Within 10 km of Bolgatanga it lists **26, including 5 hospitals**. Part of this gap is likely mapping, not only access: northern Ghana is less fully mapped, and some places tagged "hospital" are smaller clinics. *(Checked with the MCP Inspector; data dated 1 Dec 2026.)*

## How to run it

You need Python 3.12+, [uv](https://docs.astral.sh/uv/) and Node.js (for the Inspector).

```bash
git clone https://github.com/frank-osei/ghana-health-access-mcp.git
cd ghana-health-access-mcp
uv sync --extra dev
uv run pytest -q
```

### Get the data

1. Go to [HDX: Ghana Health Facilities (OpenStreetMap Export)](https://data.humdata.org/dataset/hotosm_gha_health_facilities).
2. Download `hotosm_gha_health_facilities_points_geojson.zip` and `hotosm_gha_health_facilities_polygons_geojson.zip`.
3. Run:

```bash
uv run python scripts/prepare_data.py path/to/points.zip path/to/polygons.zip
```

This writes `data/facilities.geojson`. The data is not stored in this repo.

### Try it in the MCP Inspector

```bash
npx -y @modelcontextprotocol/inspector uv run ghana-health-mcp
```

### Connect it to an agent


Claude Code: open this folder in Claude Code. The `.mcp.json` file in this repo registers the server for you. Type `/mcp` and approve **ghana-health**.

VS Code + Copilot: Command Palette, **MCP: Add Server**, choose a command (stdio) server, and enter the same `uv run --directory ... ghana-health-mcp` command.

Before using `access_report`, set your own User-Agent for Nominatim:

```powershell
$env:NOMINATIM_USER_AGENT = "ghana-health-access-mcp/0.1 (https://github.com/frank-osei/ghana-health-access-mcp)"
```

## How it works

- `geo.py` measures straight-line distance with the haversine formula.
- `data.py` loads the GeoJSON. A hospital drawn as a building outline is reduced to its centre point.
- `geocode.py` turns a place name into coordinates using Nominatim. It waits 1 second between calls, sends a User-Agent and caches answers, as Nominatim's usage policy asks.
- `server.py` defines the six tools. The agent reads each tool's docstring to decide when to call it.
- The server talks to the agent over stdio, so it never uses `print()`. Logs go to `data/server.log`.

## Limitations

- **Straight-line distance, not road distance.** Real travel is longer, and depends on roads, transport and cost.
- **Data is from 1 December 2026.** HDX updates it monthly. OpenStreetMap coverage is uneven across regions, and many fields are empty (HDX rates 4 of 12 attributes as well filled).
- **Tags vary.** Some facilities have no name or type. They appear as "(unnamed)" or "unknown".
- **A facility existing is not the same as access.** Opening hours, staff, beds and cost aren't in the data.
- **Who runs a facility is mostly missing.** 2,479 of 2,687 facilities (92%) have no operator type, including Korle Bu Teaching Hospital.
- **Type labels aren't always right.** For example, Korle Bu Polyclinic is tagged as a hospital, and 81 facilities are tagged only `healthcare=yes`.
- **Some facilities list several types in one field,** such as `birthing_center;clinic;hospital`, so a filter for one type can miss them.
- **"Distance from a place" means distance from where Nominatim puts it.** "Madina, Accra" matched the La-Nkwantanang Madina Municipal Assembly, not a specific street or market.
- **Community health posts aren't in `access_report` yet.** The data has 212 health posts, including CHPS compounds, which are often the nearest care in rural areas.

## Next steps

- Road travel time instead of straight-line distance, using a routing engine such as OSRM.
- Include health posts and CHPS compounds in `access_report`.
- Return counts by facility type in `compare_places`, not only the total.
- Split multi-value tags like `birthing_center;clinic;hospital` before filtering.

## Data credit and licence

Facility data © OpenStreetMap contributors, available under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/). Export by the Humanitarian OpenStreetMap Team, published on HDX. Geocoding by [Nominatim](https://nominatim.org/).

Code: MIT licence.

---

Week 1 of 12 in my "become the world's best user of AI" challenge.
