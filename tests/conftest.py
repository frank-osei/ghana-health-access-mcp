"""Shared test setup. pytest runs this file automatically."""

from pathlib import Path

import pytest

from ghana_health_mcp import server
from ghana_health_mcp.data import load_facilities

FIXTURE = Path(__file__).parent / "fixtures" / "sample_facilities.geojson"


@pytest.fixture
def facilities():
    """Load the made-up sample data into the server for one test, then clear it."""
    data = load_facilities(FIXTURE)
    server.set_facilities(data)
    yield data
    server.set_facilities(None)
