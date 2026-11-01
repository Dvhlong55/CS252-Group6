import importlib.util
from pathlib import Path

from smartroute.routing.config import CONFIG
from smartroute.routing.graph_builder import load_graph
from smartroute.routing.types import Vehicle


def truth_module():
    spec = importlib.util.spec_from_file_location(
        "truth", "benchmarks/routing/truth.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_truth_independence_reproducibility_and_perturbation():
    module = truth_module()
    assert module.PARAMS is not CONFIG
    assert module.PARAMS["speed_kph"] is not CONFIG["speed_kph"]
    graph = load_graph(Path("tests/routing/fixtures/binh_thanh_small.graphml"))
    differences = 0
    for edge in graph.edges(keys=True):
        data = graph.get_edge_data(*edge)
        for regime in module.PARAMS["regimes"]:
            assert module.edge_truth(
                edge, data, Vehicle.SCOOTER_AUTO, 0.32, False, 0.6, 42, regime
            ) == module.edge_truth(
                edge, data, Vehicle.SCOOTER_AUTO, 0.32, False, 0.6, 42, regime
            )
        speed = module.truth_speed(edge, data, 42, "T-perturbed")
        differences += speed != data["speed_SCOOTER_AUTO_mps"]
    assert differences / graph.number_of_edges() >= 0.95
    full = load_graph()
    different = sum(
        module.truth_speed(e, full.get_edge_data(*e), 42, "T-perturbed")
        != full.get_edge_data(*e)["speed_SCOOTER_AUTO_mps"]
        for e in full.edges(keys=True)
    )
    assert different / full.number_of_edges() >= 0.95
    import json

    Path("docs/routing/evidence/truth_independence.json").write_text(
        json.dumps(
            dict(
                seed=42,
                edges=full.number_of_edges(),
                different_speed_edges=different,
                different_fraction=different / full.number_of_edges(),
            ),
            indent=2,
        )
        + "\n"
    )
    assert (
        "from smartroute.routing" not in Path("benchmarks/routing/truth.py").read_text()
    )


def test_truth_components_reconcile_without_changing_outcomes(toy_graph):
    import math

    from truth import evaluate_route, simulated_truth

    from smartroute.routing.costs import ReferenceCost
    from smartroute.routing.search import astar

    route = astar(toy_graph, 0, 3, ReferenceCost("V2"), 0, Vehicle.SUV)
    for regime in ("T-base", "T-perturbed", "T-adversarial"):
        detail = evaluate_route(toy_graph, route, Vehicle.SUV, {}, 0.6, 42, regime)
        legacy = simulated_truth(toy_graph, route, Vehicle.SUV, {}, 0.6, 42, regime)
        assert (detail["total_s"], detail["critical"], detail["closures"]) == legacy
        assert math.isclose(
            detail["total_s"],
            sum(detail[k] for k in ("drive_s", "signal_s", "hazard_s")),
            abs_tol=1e-9,
        )


def test_error_categories_are_component_based():
    from error_analysis import category

    row = dict(
        critical_encounters=0,
        closed_encounters=0,
        simulated_s=100,
        error_drive_pct=-2,
        error_signal_pct=1,
        error_hazard_pct=-5,
    )
    assert category(row) == "flood_drag"
    row["error_signal_pct"] = 10
    assert category(row) == "signal_phase"
    row["critical_encounters"] = 1
    assert category(row) == "depth_clearance"
    row["closed_encounters"] = 1
    assert category(row) == "closure"
