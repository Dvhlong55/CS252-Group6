import sys
from pathlib import Path

import pytest

VIEWER = Path(__file__).resolve().parents[1]
ROOT = VIEWER.parents[3]
sys.path.insert(0, str(VIEWER))


@pytest.fixture(scope="session")
def graph():
    from smartroute.routing.api import default_graph

    return default_graph()


@pytest.fixture(scope="session")
def fixture_graph():
    from smartroute.routing.graph_builder import load_graph

    return load_graph(ROOT / "tests/routing/fixtures/binh_thanh_small.graphml")
