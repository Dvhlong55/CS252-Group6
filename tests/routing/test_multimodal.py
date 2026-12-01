"""QĐ18: hub transfer only when the private trip has no safe route."""

import networkx as nx
import pytest

from smartroute.routing.api import SnapshotOverlay
from smartroute.routing.multimodal import Hub, plan_multimodal
from smartroute.routing.types import HazardState, Vehicle


@pytest.fixture
def corridor():
    """A=0 -- 1 (hub) -- B=2, bidirectional; 1->2 flooded 0.35 m."""
    g = nx.MultiDiGraph(crs="EPSG:4326", v_max_mps=20.0)
    for n in range(3):
        g.add_node(n, x=106.71 + n * 0.001, y=10.80)
    for u, v in [(0, 1), (1, 0), (1, 2), (2, 1)]:
        g.add_edge(u, v, length=110.0, speed_base_mps=10.0, car_ok=True)
    hub = Hub("h", "Hub", 10.80, 106.711, 300.0)
    return g, hub, SnapshotOverlay({(1, 2, 0): HazardState(0.35)}, False)


def test_scooter_is_cut_off_and_transfers(corridor):
    g, hub, overlay = corridor
    r = plan_multimodal((10.80, 106.71), (10.80, 106.712), 0, Vehicle.SCOOTER_AUTO,
                        graph=g, overlay=overlay, hubs=(hub,))
    assert r["mode"] == "multimodal" and r["hub"]["key"] == "h"
    first, second = r["legs"]
    assert r["total_time_s"] == pytest.approx(first["total_time_s"] + 300 + second["total_time_s"])
    assert first["max_depth_m"] == 0 and second["max_depth_m"] == pytest.approx(0.35)


def test_direct_route_wins_when_safe(corridor):
    g, hub, overlay = corridor
    r = plan_multimodal((10.80, 106.71), (10.80, 106.712), 0, Vehicle.SUV,
                        graph=g, overlay=overlay, hubs=(hub,))
    assert r["mode"] == "direct" and r["hub"] is None


def test_no_hub_reachable_stays_no_safe_route(corridor):
    g, hub, _ = corridor
    deep = SnapshotOverlay({(0, 1, 0): HazardState(0.6), (1, 2, 0): HazardState(0.6)}, False)
    r = plan_multimodal((10.80, 106.71), (10.80, 106.712), 0, Vehicle.SCOOTER_AUTO,
                        graph=g, overlay=deep, hubs=(hub,))
    assert r["status"] == "NO_SAFE_ROUTE" and r["mode"] == "none"
