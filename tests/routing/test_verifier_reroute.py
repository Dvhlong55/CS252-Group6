"""F-0004 regression: a hazard that appears after departure must trigger a detour.

The V3 departure snapshot cannot see a forecast closure at t0 + 1 s; the
verifier rejects the route at arrival time. plan_route must then exclude that
edge and search again instead of returning NO_SAFE_ROUTE.
"""

import pytest

from smartroute.routing import api, plan_route
from smartroute.routing.temporal import ForecastOverlay
from smartroute.routing.types import HazardState, RouteStatus, Vehicle


@pytest.mark.parametrize("vehicle", list(Vehicle))
def test_midtrip_forecast_closure_reroutes(toy_graph, vehicle):
    deep = HazardState(vehicle.h_safe + 0.02, t_report=1.0)
    overlay = ForecastOverlay({(1, 3, 0): [(1.0, deep)]})
    route = plan_route(0, 3, 0, vehicle, graph=toy_graph, overlay=overlay, k_alternatives=0)
    assert route.status == RouteStatus.OK
    assert route.nodes == [0, 2, 3]
    assert any("Rerouted around" in line for line in route.explanation)
    # V3-TD already avoids it; both models now agree.
    td = plan_route(0, 3, 0, vehicle, graph=toy_graph, overlay=overlay,
                    cost_model="V3-TD", k_alternatives=0)
    assert td.status == RouteStatus.OK and td.nodes == route.nodes


def test_midtrip_closure_on_every_path_is_still_no_safe_route(toy_graph):
    closed = HazardState(0.0, frozenset({"CLOSED"}), t_report=1.0)
    overlay = ForecastOverlay({(1, 3, 0): [(1.0, closed)], (2, 3, 0): [(1.0, closed)]})
    route = plan_route(0, 3, 0, Vehicle.SUV, graph=toy_graph, overlay=overlay, k_alternatives=0)
    assert route.status == RouteStatus.NO_SAFE_ROUTE
    assert not route.edges
    assert any("verification rejected" in line for line in route.explanation)


def test_reroute_attempts_are_bounded(grid_factory, monkeypatch):
    graph = grid_factory(6, 7)
    calls = []
    real = api.astar

    def counting(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(api, "astar", counting)
    # Close every edge one second after departure: each search is rejected.
    closed = HazardState(0.0, frozenset({"CLOSED"}), t_report=1.0)
    overlay = ForecastOverlay({e: [(1.0, closed)] for e in graph.edges(keys=True)})
    route = plan_route(0, 35, 0, Vehicle.SUV, graph=graph, overlay=overlay, k_alternatives=0)
    assert route.status == RouteStatus.NO_SAFE_ROUTE
    assert len(calls) == 1 + api.MAX_VERIFIER_REROUTES
