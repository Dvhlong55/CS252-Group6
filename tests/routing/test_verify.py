import math
from dataclasses import replace

import pytest

from smartroute.routing.search import dijkstra
from smartroute.routing.stubs import DictOverlay
from smartroute.routing.types import CostBreakdown, HazardState, RouteStatus, Vehicle
from smartroute.routing.verify import verify_route

V = Vehicle.SCOOTER_AUTO


def test_verify_and_corruption(toy_graph, static_cost):
    route = dijkstra(toy_graph, 0, 3, static_cost, 10, V)
    verified = verify_route(toy_graph, route, static_cost, 10, V)
    assert verified.status == RouteStatus.OK
    assert verified.total_time_s == verified.breakdown.total == 4
    assert verified.arrival_times == [10, 12, 14]
    assert verified.coords[0] == (10.80, 106.71)
    assert verified.to_geojson()["geometry"]["coordinates"][0] == [106.71, 10.8]
    for corrupt in [
        replace(route, total_time_s=9),
        replace(route, nodes=[0, 3]),
        replace(route, edges=[(0, 3, 999)]),
        replace(route, arrival_times=[10, 9, 14]),
        replace(route, breakdown=CostBreakdown(99)),
    ]:
        assert (
            verify_route(toy_graph, corrupt, static_cost, 10, V).status
            == RouteStatus.NO_SAFE_ROUTE
        )
    toy_graph[1][3][0]["weight"] = math.inf
    rejected = verify_route(toy_graph, route, static_cost, 10, V)
    assert rejected.status == RouteStatus.NO_SAFE_ROUTE and not rejected.edges


def test_live_hazard_recheck_and_stale(toy_graph, static_cost):
    route = dijkstra(toy_graph, 0, 3, static_cost, 0, V)
    for state in [
        HazardState(0.32),
        HazardState(0, frozenset({"CLOSED"})),
        HazardState(math.nan),
    ]:
        overlay = DictOverlay({(1, 3, 0): state}, decay_per_min=0)
        assert (
            verify_route(toy_graph, route, static_cost, 0, V, overlay=overlay).status
            == RouteStatus.NO_SAFE_ROUTE
        )
    shallow = DictOverlay(
        {(1, 3, 0): HazardState(0.10)}, decay_per_min=0, updated_at=-1000
    )
    safe = verify_route(toy_graph, route, static_cost, 0, V, overlay=shallow)
    assert safe.status == RouteStatus.DEGRADED_DATA
    assert safe.max_depth_m == 0.1 and safe.min_clearance_margin_m == pytest.approx(0.1)
    assert any("stale" in s for s in safe.explanation)


def test_single_unreachable_and_reversed_geometry(toy_graph, static_cost):
    from shapely.geometry import LineString

    toy_graph[0][1][0]["geometry"] = LineString([(106.71001, 10.80), (106.71, 10.80)])
    route = verify_route(
        toy_graph, dijkstra(toy_graph, 0, 3, static_cost, 0, V), static_cost, 0, V
    )
    assert route.coords[:2] == [(10.8, 106.71), (10.8, 106.71001)]
    same = verify_route(
        toy_graph, dijkstra(toy_graph, 0, 0, static_cost, 0, V), static_cost, 0, V
    )
    assert same.to_geojson()["geometry"]["type"] == "Point"
    missing = dijkstra(toy_graph, 3, 0, static_cost, 0, V)
    assert verify_route(toy_graph, missing, static_cost, 0, V) == missing
    assert missing.to_geojson()["geometry"] is None
