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
    assert (
        "from smartroute.routing" not in Path("benchmarks/routing/truth.py").read_text()
    )
