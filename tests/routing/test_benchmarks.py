import math
from pathlib import Path

import pytest

from smartroute.routing.costs import ReferenceCost
from smartroute.routing.optimized import compile_snapshot
from smartroute.routing.search import astar, dijkstra
from smartroute.routing.types import Vehicle


def test_compiled_snapshot_equivalence(toy_graph):
    cost = ReferenceCost("V3", snapshot_at=0, congestion_factor=1)
    compiled = compile_snapshot(toy_graph, cost, 0, Vehicle.SUV)
    assert (
        astar(toy_graph, 0, 3, compiled, 0, Vehicle.SUV).total_time_s
        == dijkstra(toy_graph, 0, 3, cost, 0, Vehicle.SUV).total_time_s
    )
    with pytest.raises(ValueError):
        compiled((0, 1, 0), {}, 0, Vehicle.SCOOTER_AUTO)
    with pytest.raises(ValueError):
        compile_snapshot(toy_graph, ReferenceCost("V3"), 0, Vehicle.SUV)


def test_benchmark_simulation_and_infinity(toy_graph):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "routing_benchmark", Path("benchmarks/routing/run_benchmarks.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.infinity_demo()["finite_choice_unsafe"]
    result = dijkstra(toy_graph, 0, 3, ReferenceCost("V2"), 0, Vehicle.SUV)
    a = module.simulated_truth(toy_graph, result, Vehicle.SUV, {}, 1, 42)
    assert a == module.simulated_truth(toy_graph, result, Vehicle.SUV, {}, 1, 42)
    unsafe = module.simulated_truth(
        toy_graph, result, Vehicle.SUV, {(1, 3, 0): (0.55, False)}, 1, 42
    )
    assert unsafe[1] == 1 and math.isinf(unsafe[0])


def test_uncertainty_exploration(toy_graph):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "routing_benchmark", Path("benchmarks/routing/run_benchmarks.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    toy_graph[0][2][0]["length"] = toy_graph[2][3][0]["length"] = 60
    rows = module.monte_carlo(toy_graph, 0, 3, (1, 3, 0), runs=20)
    assert len(rows) == 40
    assert sum(r["critical"] for r in rows if r["policy"] == "depth +5cm margin") == 0


def test_flattened_baseline_respects_destination_access_phases():
    """F-0023: I1 must not shortcut public -> destination -> public."""
    import networkx as nx
    import run_benchmarks as bench

    g = nx.MultiDiGraph(crs="EPSG:4326", v_max_mps=20.0)
    for n in range(4):
        g.add_node(n, x=106.71 + n * 1e-4, y=10.80)
    road = dict(speed_base_mps=10.0, car_ok=True)
    g.add_edge(0, 1, length=10.0, **road)
    g.add_edge(1, 2, length=10.0, access="destination", **road)  # cheap shortcut
    g.add_edge(2, 3, length=10.0, **road)
    g.add_edge(1, 3, length=500.0, **road)  # legal public detour
    v = Vehicle.SCOOTER_AUTO
    cost = ReferenceCost("V3", snapshot_at=0, congestion_factor=1)
    simple = bench.flattened(g, cost, v)
    flat = bench.route_from_nodes(g, simple, bench.flat_shortest_path(simple, 0, 3))
    ref = dijkstra(g, 0, 3, cost, 0, v)
    assert flat.nodes == ref.nodes == [0, 1, 3]
    assert math.isclose(flat.total_time_s, ref.total_time_s, abs_tol=1e-9)
    # Destination-only roads stay legal as a prefix or suffix.
    suffix = bench.route_from_nodes(g, simple, bench.flat_shortest_path(simple, 0, 2))
    assert suffix.nodes == [0, 1, 2]
