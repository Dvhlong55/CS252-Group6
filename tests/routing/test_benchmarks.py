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
