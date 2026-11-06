"""Fair changing-context experiment: I1 includes weight rebuild and infinite-edge pruning."""

import math
import random
import time

import networkx as nx
import numpy as np

from smartroute.routing.costs import ReferenceCost
from smartroute.routing.optimized import compile_snapshot
from smartroute.routing.search import astar, dijkstra
from smartroute.routing.stubs import DictOverlay
from smartroute.routing.types import (
    CostBreakdown,
    HazardState,
    RouteResult,
    RouteStatus,
    Vehicle,
)


def dynamic_route(graph, source, target, cost, depart_at, vehicle):
    weighted = nx.DiGraph()
    weighted.add_nodes_from(sorted(graph))
    for edge in sorted(graph.edges(keys=True)):
        w, _ = cost(edge, graph.get_edge_data(*edge), depart_at, vehicle)
        u, v, key = edge
        if math.isfinite(w) and (
            not weighted.has_edge(u, v) or w < weighted[u][v]["weight"]
        ):
            weighted.add_edge(u, v, weight=w, key=key)
    try:
        nodes = nx.shortest_path(weighted, source, target, weight="weight")
    except nx.NetworkXNoPath:
        return RouteResult(RouteStatus.NO_SAFE_ROUTE, total_time_s=math.inf)
    edges = [(u, v, weighted[u][v]["key"]) for u, v in zip(nodes, nodes[1:])]
    duration = sum(weighted[u][v]["weight"] for u, v, _ in edges)
    return RouteResult(
        RouteStatus.OK,
        nodes=nodes,
        edges=edges,
        total_time_s=duration,
        breakdown=CostBreakdown(duration),
        distance_m=sum(graph.get_edge_data(*e)["length"] for e in edges),
    )


def benchmark(graph, nodes, seed, write):
    rng = random.Random(seed)
    edges = sorted(graph.edges(keys=True))
    rows = []
    for i in range(50):
        a, b = rng.sample(nodes, 2)
        vehicle = Vehicle.SUV if i % 2 else Vehicle.SCOOTER_AUTO
        overlay = DictOverlay(
            {e: HazardState(0.6) for e in rng.sample(edges, 20)}, decay_per_min=0
        )
        cost = ReferenceCost(
            "V3",
            overlay=overlay,
            snapshot_at=i * 60,
            congestion_factor=0.55 + (i % 5) * 0.07,
        )
        methods = {
            "I1-dynamic": lambda: dynamic_route(graph, a, b, cost, i * 60, vehicle),
            "I2 Dijkstra": lambda: dijkstra(graph, a, b, cost, i * 60, vehicle),
            "I3 A*": lambda: astar(graph, a, b, cost, i * 60, vehicle),
            "I4 compiled per query": lambda: astar(
                graph,
                a,
                b,
                compile_snapshot(graph, cost, i * 60, vehicle),
                i * 60,
                vehicle,
            ),
        }
        oracle = None
        for name, run in methods.items():
            start = time.perf_counter()
            result = run()
            elapsed = (time.perf_counter() - start) * 1000
            if oracle is None:
                oracle = result.total_time_s
            assert math.isclose(result.total_time_s, oracle, abs_tol=1e-7)
            rows.append(
                dict(
                    pair=i,
                    method=name,
                    vehicle=vehicle.value,
                    overlay_version=i,
                    departure_s=i * 60,
                    cost_s=result.total_time_s,
                    latency_ms=elapsed,
                    identical_cost=True,
                    setup_included=True,
                )
            )
    write("dynamic_i1_queries.csv", rows)
    summary = []
    for name in methods:
        values = [r["latency_ms"] for r in rows if r["method"] == name]
        summary.append(
            dict(
                method=name,
                pairs=len(values),
                p50_ms=float(np.percentile(values, 50)),
                p95_ms=float(np.percentile(values, 95)),
                identical_cost=True,
                overlay_changes_every_query=True,
                setup_included=True,
            )
        )
    write("dynamic_i1_summary.csv", summary)
    return summary
