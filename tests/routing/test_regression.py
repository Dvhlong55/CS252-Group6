import hashlib
import json
import math
import random
from pathlib import Path

import networkx as nx
import pytest

from smartroute.routing import RouteStatus, Vehicle, plan_route
from smartroute.routing.costs import ReferenceCost
from smartroute.routing.graph_builder import load_graph
from smartroute.routing.search import check_fifo, great_circle_m
from smartroute.routing.stubs import DictOverlay
from smartroute.routing.types import HazardState

FIXTURE = Path(__file__).parent / "fixtures/binh_thanh_small.graphml"


def test_golden(pytestconfig):
    graph = load_graph(FIXTURE)
    car_graph = graph.edge_subgraph(
        [(u, v, k) for u, v, k, d in graph.edges(keys=True, data=True) if d["car_ok"]]
    )
    nodes = sorted(max(nx.strongly_connected_components(car_graph), key=len))
    rng = random.Random(42)
    pairs = [rng.sample(nodes, 2) for _ in range(10)]
    records = []
    for source, target in pairs:
        for model in ("V1", "V2", "V3"):
            for vehicle in (Vehicle.SCOOTER_AUTO, Vehicle.SUV):
                result = plan_route(
                    source,
                    target,
                    1794479400.0,
                    vehicle,
                    graph=graph,
                    cost_model=model,
                    k_alternatives=0,
                )
                if result.status != RouteStatus.OK:
                    from dynamic_i1 import dynamic_route

                    oracle = dynamic_route(graph, source, target, ReferenceCost(model, snapshot_at=1794479400.0),
                                           1794479400.0, vehicle)
                    assert result.status == oracle.status == RouteStatus.NO_SAFE_ROUTE
                records.append(
                    dict(
                        source=source,
                        target=target,
                        model=model,
                        vehicle=vehicle.value,
                        path_hash=hashlib.sha256(
                            json.dumps(
                                result.to_dict()["edges"], separators=(",", ":")
                            ).encode()
                        ).hexdigest(),
                        cost_s=result.total_time_s if math.isfinite(result.total_time_s) else None,
                        distance_m=result.distance_m,
                    )
                )
    path = Path(__file__).parent / "golden/routes.json"
    if pytestconfig.getoption("--update-golden"):
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(records, indent=2) + "\n")
    assert json.loads(path.read_text()) == records


@pytest.mark.slow
def test_safety_sweep():
    graph = load_graph(FIXTURE)
    rng = random.Random(42)
    edges, nodes = sorted(graph.edges(keys=True)), sorted(graph)
    violations = successes = 0
    for _ in range(500):
        source, target = rng.sample(nodes, 2)
        vehicle = rng.choice(list(Vehicle))
        entries = {
            e: HazardState(
                rng.uniform(0.01, 0.6),
                frozenset({"CLOSED"}) if rng.random() < 0.15 else frozenset(),
            )
            for e in rng.sample(edges, rng.randint(5, 30))
        }
        overlay = DictOverlay(entries, decay_per_min=0)
        result = plan_route(
            source, target, 0, vehicle, graph=graph, overlay=overlay, k_alternatives=0
        )
        assert result.status in (RouteStatus.OK, RouteStatus.NO_SAFE_ROUTE)
        if result.status == RouteStatus.OK:
            successes += 1
            for e, t in zip(result.edges, result.arrival_times):
                state = overlay.get(e, t)
                violations += state is not None and (
                    "CLOSED" in state.flags or state.depth_m > min(vehicle.h_safe, 0.5)
                )
    assert successes > 0 and violations == 0
    evidence = Path("docs/routing/evidence/safety_sweep.json")
    evidence.write_text(
        json.dumps(
            dict(seed=42, cases=500, returned_routes=successes, violations=violations),
            indent=2,
        )
        + "\n"
    )


def test_full_graph_heuristic_consistency():
    graph = load_graph()
    target = sorted(graph)[len(graph) // 2]
    p = graph.nodes[target]
    h = {
        n: great_circle_m(d["y"], d["x"], p["y"], p["x"]) / graph.graph["v_max_mps"]
        for n, d in graph.nodes(data=True)
    }
    for u, v, k, d in graph.edges(keys=True, data=True):
        lower_bound = d["length"] / graph.graph["v_max_mps"]
        assert h[u] <= lower_bound + h[v] + 1e-7
        for vehicle in Vehicle:
            assert d[f"speed_{vehicle.value}_mps"] <= graph.graph["v_max_mps"]


def test_fixture_fifo_all_models_vehicles():
    graph = load_graph(FIXTURE)
    for model in ("V1", "V2", "V3"):
        for vehicle in Vehicle:
            cost = ReferenceCost(model, snapshot_at=0)
            assert not check_fifo(
                cost, graph, vehicle, [0, 1, 599, 600, 3600, 7200, 86400]
            )
            assert all(
                not math.isnan(cost(e, graph.get_edge_data(*e), 0, vehicle)[0])
                for e in graph.edges(keys=True)
            )
