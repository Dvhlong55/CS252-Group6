import math
import random
from pathlib import Path

from dynamic_i1 import dynamic_route

from smartroute.routing.costs import ReferenceCost
from smartroute.routing.graph_builder import load_graph
from smartroute.routing.search import astar, dijkstra
from smartroute.routing.stubs import DictOverlay
from smartroute.routing.types import HazardState, Vehicle


def test_i1_dynamic_equals_custom_on_50_changed_overlays():
    graph = load_graph(Path("tests/routing/fixtures/binh_thanh_small.graphml"))
    rng = random.Random(42)
    nodes, edges = sorted(graph), sorted(graph.edges(keys=True))
    for i in range(50):
        a, b = rng.sample(nodes, 2)
        vehicle = Vehicle.SUV if i % 2 else Vehicle.SCOOTER_AUTO
        overlay = DictOverlay(
            {e: HazardState(0.6) for e in rng.sample(edges, 5)}, decay_per_min=0
        )
        cost = ReferenceCost(
            "V3",
            overlay=overlay,
            snapshot_at=i * 60,
            congestion_factor=0.55 + (i % 5) * 0.07,
        )
        reference = dynamic_route(graph, a, b, cost, i * 60, vehicle)
        for method in (astar, dijkstra):
            result = method(graph, a, b, cost, i * 60, vehicle)
            assert reference.status == result.status
            assert math.isclose(
                reference.total_time_s, result.total_time_s, abs_tol=1e-7
            )
