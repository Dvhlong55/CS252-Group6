"""QĐ5: alpha trades travel seconds against RiskPenalty seconds in shallow water."""

import math

import networkx as nx
import pytest

from smartroute.routing import plan_route
from smartroute.routing.api import SnapshotOverlay
from smartroute.routing.costs import ALPHA_MODES, risk_penalty_s
from smartroute.routing.types import HazardState, RouteStatus, Vehicle


@pytest.fixture
def wet_vs_dry():
    """0->1->3 is short but 0.15 m deep; 0->2->3 is dry and 1.6x longer."""
    g = nx.MultiDiGraph(crs="EPSG:4326", v_max_mps=20.0)
    for n, (x, y) in enumerate([(106.71, 10.80), (106.711, 10.80), (106.71, 10.801), (106.711, 10.801)]):
        g.add_node(n, x=x, y=y)
    for u, v, length in [(0, 1, 100.0), (1, 3, 100.0), (0, 2, 160.0), (2, 3, 160.0)]:
        g.add_edge(u, v, length=length, speed_base_mps=10.0, car_ok=True)
    overlay = SnapshotOverlay({(0, 1, 0): HazardState(0.15), (1, 3, 0): HazardState(0.15)}, False)
    return g, overlay


def route(graph, overlay, alpha):
    return plan_route(0, 3, 0, Vehicle.SUV, graph=graph, overlay=overlay, k_alternatives=0, alpha=alpha)


def test_alpha_one_is_time_only_and_modes_switch(wet_vs_dry):
    graph, overlay = wet_vs_dry
    fast = route(graph, overlay, 1.0)
    assert fast.status == RouteStatus.OK and fast.nodes == [0, 1, 3]
    urgent = route(graph, overlay, ALPHA_MODES["URGENT"])
    safe = route(graph, overlay, ALPHA_MODES["SAFE"])
    assert urgent.nodes == [0, 1, 3]
    assert safe.nodes == [0, 2, 3] and safe.max_depth_m == 0
    # Displayed ETA stays pure seconds, never W_eff.
    assert math.isclose(safe.total_time_s, safe.breakdown.total)


def test_alpha_never_crosses_the_hard_gate(wet_vs_dry):
    graph, _ = wet_vs_dry
    deep = SnapshotOverlay({(0, 2, 0): HazardState(0.50), (1, 3, 0): HazardState(0.50)}, False)
    for alpha in (0.2, 0.6, 1.0):
        assert route(graph, deep, alpha).status == RouteStatus.NO_SAFE_ROUTE


@pytest.mark.parametrize("alpha", [0.0, 0.19, 1.01, math.nan])
def test_alpha_bounds(wet_vs_dry, alpha):
    graph, overlay = wet_vs_dry
    assert route(graph, overlay, alpha).status == RouteStatus.INVALID_INPUT


def test_alpha_needs_snapshot_model(wet_vs_dry):
    graph, overlay = wet_vs_dry
    r = plan_route(0, 3, 0, Vehicle.SUV, graph=graph, cost_model="V3-TD", alpha=0.5, k_alternatives=0)
    assert r.status == RouteStatus.INVALID_INPUT


def test_risk_penalty_units():
    assert risk_penalty_s(100, 10, 0.04, 0.5) == 0
    assert risk_penalty_s(100, 10, 0.5, 0.5) == pytest.approx(40.0)  # 10 s dry * 4


def test_astar_matches_dijkstra_under_alpha(grid_factory):
    graph = grid_factory(6, 3)
    states = {e: HazardState(0.10 + 0.01 * (i % 10)) for i, e in enumerate(sorted(graph.edges(keys=True))) if i % 3 == 0}
    overlay = SnapshotOverlay(states, False)
    for alpha in (0.2, 0.6):
        a = plan_route(0, 35, 0, Vehicle.SUV, graph=graph, overlay=overlay, alpha=alpha, k_alternatives=0)
        d = plan_route(0, 35, 0, Vehicle.SUV, graph=graph, overlay=overlay, alpha=alpha, k_alternatives=0, algorithm="dijkstra")
        assert a.status == d.status == RouteStatus.OK
        assert math.isclose(a.objective_cost, d.objective_cost, rel_tol=1e-9)
