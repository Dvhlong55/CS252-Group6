"""T11 hostile boundary tests, written before audit fixes."""

import math
from dataclasses import replace
from types import SimpleNamespace

import pytest
from shapely.geometry import LineString

from smartroute.routing import RouteStatus, Vehicle, plan_route
from smartroute.routing.adapters import Integrations, load_integrations
from smartroute.routing.costs import ReferenceCost
from smartroute.routing.graph_builder import load_graph, preprocess, save_graph
from smartroute.routing.search import dijkstra
from smartroute.routing.stubs import DictOverlay
from smartroute.routing.types import HazardState
from smartroute.routing.verify import verify_route

V = Vehicle.SCOOTER_AUTO


def test_nonfinite_arrival_rejected(toy_graph, static_cost):
    route = dijkstra(toy_graph, 0, 3, static_cost, 0, V)
    for value in (math.nan, math.inf, -math.inf):
        corrupt = replace(route, arrival_times=[0, value, 4])
        assert (
            verify_route(toy_graph, corrupt, static_cost, 0, V).status
            == RouteStatus.NO_SAFE_ROUTE
        )


def test_empty_geometry_fails_closed(toy_graph, static_cost):
    route = dijkstra(toy_graph, 0, 3, static_cost, 0, V)
    toy_graph[0][1][0]["geometry"] = LineString()
    assert (
        verify_route(toy_graph, route, static_cost, 0, V).status
        == RouteStatus.NO_SAFE_ROUTE
    )


@pytest.mark.parametrize("value", [-1, math.nan, math.inf])
def test_signal_adapter_invalid_output(value):
    cost = ReferenceCost("V2", integrations=Integrations(signal=lambda R, G, CF: value))
    with pytest.raises(ValueError):
        cost((0, 1, 0), {"length": 100, "speed_base_mps": 10, "signal": True}, 0, V)


def test_negative_depth_is_not_silently_evicted():
    overlay = DictOverlay({(0, 1, 0): HazardState(-0.1)})
    cost = ReferenceCost("V3", overlay=overlay)
    assert cost((0, 1, 0), {"length": 100, "speed_base_mps": 10}, 0, V)[0] == math.inf


def test_malformed_installed_bridge(monkeypatch):
    import smartroute.routing.adapters as adapters

    monkeypatch.setattr(adapters, "import_module", lambda name: SimpleNamespace())
    with pytest.raises(ValueError, match="export"):
        load_integrations({"weff": "broken"})


def test_cache_vehicle_speed_validation(tmp_path, toy_graph):
    toy_graph.add_edge(3, 0, length=100)
    graph = preprocess(toy_graph)
    graph[0][1][0]["speed_SUV_mps"] = graph.graph["v_max_mps"] * 2
    path = tmp_path / "bad.graphml"
    save_graph(graph, path, {})
    with pytest.raises(ValueError, match="attributes"):
        load_graph(path)


def test_simplified_mixed_access_tags(toy_graph):
    toy_graph.add_edge(3, 0, length=100)
    toy_graph[0][1][0]["motorcar"] = ["yes", "no"]
    toy_graph[0][2][0]["width"] = ["3.0", "2 m"]
    graph = preprocess(toy_graph)
    assert not graph[0][1][0]["car_ok"]
    assert not graph[0][2][0]["car_ok"]


def test_future_flood_is_independently_rejected(toy_graph):
    class FutureOverlay:
        def get(self, edge, t):
            return HazardState(0.4) if edge == (1, 3, 0) and t >= 2 else None

        def is_stale(self, now):
            return False

    result = plan_route(
        0, 3, 0, V, graph=toy_graph, overlay=FutureOverlay(), k_alternatives=0
    )
    # The verifier still rejects the snapshot path through (1, 3, 0); since
    # F-0004 plan_route then excludes that edge and finds the dry detour.
    assert result.status == RouteStatus.OK
    assert (1, 3, 0) not in result.edges and result.nodes == [0, 2, 3]


def test_missing_cache_fails_closed(monkeypatch):
    import smartroute.routing.api as api

    def missing():
        raise FileNotFoundError("missing cache")

    monkeypatch.setattr(api, "default_graph", missing)
    assert plan_route(1, 2, 0, V).status == RouteStatus.NO_SAFE_ROUTE


@pytest.mark.parametrize("vehicle", list(Vehicle))
def test_closed_for_every_vehicle(vehicle):
    overlay = DictOverlay({(0, 1, 0): HazardState(0, frozenset({"CLOSED"}))}, ttl_s=0)
    value, parts = ReferenceCost("V3", overlay=overlay)(
        (0, 1, 0), {"length": 100, "speed_base_mps": 10}, 100000, vehicle
    )
    assert value == parts.hazard_s == math.inf
