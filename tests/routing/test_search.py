import json
import math

import networkx as nx
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from smartroute.routing.search import astar, check_fifo, dijkstra, great_circle_m
from smartroute.routing.types import CostBreakdown, RouteStatus, Vehicle

V = Vehicle.SCOOTER_AUTO


@pytest.mark.parametrize("search", [dijkstra, astar])
def test_report(search, toy_graph, static_cost):
    def route():
        return search(toy_graph, 0, 3, static_cost, 0, V, debug=True)

    assert route().nodes == [0, 1, 3]
    assert route().total_time_s == 4
    toy_graph[1][3][0]["weight"] = 5
    assert route().nodes == [0, 2, 3]
    assert route().total_time_s == 6
    toy_graph[1][3][0]["weight"] = math.inf
    assert route().total_time_s == 6
    toy_graph[2][3][0]["weight"] = math.inf
    assert route().status == RouteStatus.NO_SAFE_ROUTE


def test_edge_cases(toy_graph, static_cost):
    same = astar(toy_graph, 0, 0, static_cost, 12, V)
    assert same.nodes == [0] and same.total_time_s == 0 and same.arrival_times == [12]
    assert astar(toy_graph, 3, 0, static_cost, 0, V).status == RouteStatus.NO_SAFE_ROUTE
    assert (
        astar(toy_graph, -1, 0, static_cost, 0, V).status == RouteStatus.INVALID_INPUT
    )
    assert (
        astar(toy_graph, 0, 3, static_cost, math.nan, V).status
        == RouteStatus.INVALID_INPUT
    )
    toy_graph.add_edge(0, 1, key=1, weight=1, length=10)
    assert dijkstra(toy_graph, 0, 3, static_cost, 0, V).edges[0] == (0, 1, 1)


def test_determinism_and_ties(toy_graph, static_cost):
    toy_graph[0][2][0]["weight"] = 2
    toy_graph[2][3][0]["weight"] = 2
    values = [
        json.dumps(
            dijkstra(toy_graph, 0, 3, static_cost, 0, V).to_dict(), sort_keys=True
        )
        for _ in range(20)
    ]
    assert len(set(values)) == 1
    shuffled = nx.MultiDiGraph()
    shuffled.add_nodes_from(reversed(list(toy_graph.nodes(data=True))))
    shuffled.add_edges_from(reversed(list(toy_graph.edges(keys=True, data=True))))
    assert dijkstra(shuffled, 0, 3, static_cost, 0, V).nodes == [0, 1, 3]


@settings(max_examples=300, deadline=None, derandomize=True)
@given(seed=st.integers(0, 10**6), size=st.integers(2, 7), block=st.booleans())
def test_oracle(seed, size, block):
    import random

    rng = random.Random(seed)
    graph = nx.MultiDiGraph(v_max_mps=20)
    for i in range(size * size):
        graph.add_node(
            i, x=106.7 + (i % size) * 0.00001, y=10.8 + (i // size) * 0.00001
        )
    for u in graph:
        for v in graph:
            if u != v and rng.random() < 0.14:
                graph.add_edge(
                    u,
                    v,
                    weight=math.inf
                    if block and rng.random() < 0.2
                    else rng.uniform(1, 20),
                )

    def cost(e, d, t, v):
        return d["weight"], CostBreakdown(d["weight"])

    pruned = graph.copy()
    pruned.remove_edges_from(
        [
            (u, v, k)
            for u, v, k, d in graph.edges(keys=True, data=True)
            if not math.isfinite(d["weight"])
        ]
    )
    a = astar(graph, 0, size * size - 1, cost, 0, V)
    d = dijkstra(graph, 0, size * size - 1, cost, 0, V)
    if nx.has_path(pruned, 0, size * size - 1):
        expected = nx.dijkstra_path_length(pruned, 0, size * size - 1, weight="weight")
        assert a.total_time_s == pytest.approx(expected, abs=1e-9)
        assert d.total_time_s == pytest.approx(expected, abs=1e-9)
        assert a.nodes_expanded <= d.nodes_expanded
        assert all(math.isfinite(graph[u][v][k]["weight"]) for u, v, k in a.edges)
    else:
        assert a.status == d.status == RouteStatus.NO_SAFE_ROUTE


def test_arrival_time_and_fifo(toy_graph, temporal_cost, non_fifo_cost):
    assert astar(toy_graph, 0, 3, temporal_cost, 0, V).nodes == [0, 1, 3]
    assert astar(toy_graph, 0, 3, temporal_cost, 700, V).nodes == [0, 2, 3]
    # Arrival at the second edge, not departure, triggers the closure.
    assert astar(toy_graph, 0, 3, temporal_cost, 599, V).nodes == [0, 2, 3]
    assert check_fifo(temporal_cost, toy_graph, V, [0, 599, 600, 700]) == []
    assert check_fifo(non_fifo_cost, toy_graph, V, [0, 1])
    with pytest.raises(ValueError, match="FIFO"):
        astar(toy_graph, 0, 3, non_fifo_cost, 0, V, debug=True)


def test_invalid_costs_and_consistency(toy_graph, static_cost):
    for value in [-1, math.nan, -math.inf]:
        toy_graph[0][1][0]["weight"] = value
        with pytest.raises(ValueError):
            astar(toy_graph, 0, 3, static_cost, 0, V)
    toy_graph[0][1][0]["weight"] = 0
    toy_graph.nodes[0]["x"] = 100
    with pytest.raises(AssertionError, match="consistent"):
        astar(toy_graph, 0, 3, static_cost, 0, V, debug=True)
    assert great_circle_m(10.8, 106.7, 10.8, 106.7) == 0


def test_zero_cost_cycles_and_lazy_heap(static_cost):
    graph = nx.MultiDiGraph()
    graph.add_weighted_edges_from(
        [(0, 1, 10), (0, 2, 1), (2, 1, 1), (1, 2, 0), (1, 3, 20), (2, 3, 50)]
    )
    result = astar(graph, 0, 3, static_cost, 0, V)
    assert result.total_time_s == 22 and result.nodes == [0, 2, 1, 3]


def test_distance_objective_keeps_seconds(toy_graph):
    class Distance:
        objective_unit = "m"

        def __call__(self, e, d, t, v):
            return d["weight"], CostBreakdown(d["weight"])

    route = astar(toy_graph, 0, 3, Distance(), 100, V)
    assert route.objective_cost == 40
    assert route.total_time_s == 4 and route.arrival_times[-1] == 104
