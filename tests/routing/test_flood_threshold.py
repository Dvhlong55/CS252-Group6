"""F-0001 regression: QĐ2 says H >= H_safe is impassable, including equality."""

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from smartroute.routing import plan_route
from smartroute.routing.api import SnapshotOverlay
from smartroute.routing.costs import ReferenceCost, water_drag_factor
from smartroute.routing.search import astar
from smartroute.routing.types import HazardState, RouteStatus, Vehicle
from smartroute.routing.verify import verify_route

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("vehicle", list(Vehicle))
def test_drag_is_infinite_at_exact_clearance(vehicle):
    assert math.isinf(water_drag_factor(vehicle.h_safe, vehicle.h_safe))
    assert math.isfinite(water_drag_factor(vehicle.h_safe - 0.01, vehicle.h_safe))


@pytest.mark.parametrize("vehicle", list(Vehicle))
@pytest.mark.parametrize("model", ["V3", "V3-TD"])
def test_plan_route_refuses_depth_equal_to_h_safe(toy_graph, vehicle, model):
    from smartroute.routing.temporal import ForecastOverlay

    def overlay(depth):
        states = {edge: HazardState(depth) for edge in toy_graph.out_edges(0, keys=True)}
        if model == "V3-TD":
            return ForecastOverlay({e: [(0.0, s)] for e, s in states.items()})
        return SnapshotOverlay(states, False)

    blocked = plan_route(0, 3, 0, vehicle, graph=toy_graph, overlay=overlay(vehicle.h_safe),
                         cost_model=model, k_alternatives=0)
    assert blocked.status == RouteStatus.NO_SAFE_ROUTE
    shallow = plan_route(0, 3, 0, vehicle, graph=toy_graph, overlay=overlay(vehicle.h_safe - 0.01),
                         cost_model=model, k_alternatives=0)
    assert shallow.status == RouteStatus.OK


@pytest.mark.parametrize("vehicle", list(Vehicle))
def test_verifier_rejects_live_depth_equal_to_h_safe(toy_graph, vehicle):
    cost = ReferenceCost("V3", snapshot_at=0)
    route = astar(toy_graph, 0, 3, cost, 0, vehicle)
    live = SnapshotOverlay({route.edges[0]: HazardState(vehicle.h_safe)}, False)
    assert verify_route(toy_graph, route, cost, 0, vehicle, overlay=live).status == RouteStatus.NO_SAFE_ROUTE


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js runs the shipped browser router")
def test_browser_router_refuses_depth_equal_to_h_safe():
    out = subprocess.run(["node", str(ROOT / "tests/routing/browser_threshold_probe.cjs")],
                         capture_output=True, check=True, text=True)
    rows = json.loads(out.stdout)
    assert len(rows) == 12
    for row in rows:
        assert row["found"] is (row["depth"] < row["h"]), row
