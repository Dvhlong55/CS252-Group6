"""S2 simulation: forecast floods appear and recede mid-trip; snapshot verifier can reject."""

import random
import time

import networkx as nx
import numpy as np

from smartroute.routing import plan_route
from smartroute.routing.access import PUBLIC, road_access
from smartroute.routing.costs import ReferenceCost
from smartroute.routing.search import astar
from smartroute.routing.temporal import ForecastOverlay
from smartroute.routing.types import HazardState, RouteStatus, Vehicle


def benchmark(graph, write, seed=42):
    cars = graph.edge_subgraph(
        [tuple(e) for *e, d in graph.edges(keys=True, data=True) if all(road_access(d, veh) == PUBLIC for veh in (Vehicle.SCOOTER_AUTO, Vehicle.SUV))]
    )
    nodes = sorted(max(nx.strongly_connected_components(cars), key=len))
    rng = random.Random(seed)
    rows = []
    replay = []
    from controlled_evaluation import legacy_plan_route

    old_plan = legacy_plan_route()
    for i in range(100):
        a, b = rng.sample(nodes, 2)
        vehicle = Vehicle.SCOOTER_AUTO if i % 2 == 0 else Vehicle.SUV
        baseline = astar(graph, a, b, ReferenceCost("V3", snapshot_at=0), 0, vehicle)
        index = len(baseline.edges) // 2
        edge = baseline.edges[index]
        onset = max(0.001, baseline.arrival_times[index] - 1)
        depth = 0.32 if i % 4 else 0.55
        overlay = ForecastOverlay(
            {edge: [(onset, HazardState(depth)), (onset + 90, None)]}
        )
        for model in ("V3", "V3-TD"):
            start = time.perf_counter()
            route = plan_route(
                a,
                b,
                0,
                vehicle,
                graph=graph,
                overlay=overlay,
                cost_model=model,
                k_alternatives=0,
            )
            elapsed = (time.perf_counter() - start) * 1000
            critical = sum(
                (state := overlay.get(e, t)) is not None
                and state.depth_m >= vehicle.h_safe  # QĐ2 / F-0001
                for e, t in zip(route.edges, route.arrival_times)
            )
            assert critical == 0
            if model == "V3":
                old = old_plan(
                    a, b, 0, vehicle, graph=graph, overlay=overlay, k_alternatives=0
                )
                identical = old.to_dict() == route.to_dict()
                # F-0004: V3 now reroutes when the arrival-time verifier rejects a
                # mid-trip closure. Routes round 0 already returned are unchanged;
                # only round-0 NO_SAFE_ROUTE outcomes may become verified OK routes.
                assert identical or (
                    old.status != RouteStatus.OK and route.status == RouteStatus.OK
                )
                replay.append(
                    dict(
                        simulation=True,
                        pair=i,
                        vehicle=vehicle.value,
                        round0_status=old.status.value,
                        current_status=route.status.value,
                        identical_result=identical,
                        round0_completed=old.status == RouteStatus.OK,
                        source="2c06742 api.py replay; current graph and forecast held fixed",
                    )
                )
            rows.append(
                dict(
                    simulation=True,
                    scenario="S2 onset and recession",
                    pair=i,
                    vehicle=vehicle.value,
                    model=model,
                    status=route.status.value,
                    completed=route.status == RouteStatus.OK,
                    critical_returned=critical,
                    eta_s=route.total_time_s if route.status == RouteStatus.OK else "",
                    latency_ms=elapsed,
                    onset_s=onset,
                    recession_s=onset + 90,
                    depth_m=depth,
                )
            )
    write("td_trips.csv", rows)
    write("legacy_snapshot_replay.csv", replay)
    summary = []
    for model in ("V3", "V3-TD"):
        own = [r for r in rows if r["model"] == model]
        summary.append(
            dict(
                simulation=True,
                model=model,
                trips=len(own),
                completed=sum(r["completed"] for r in own),
                critical_returned=sum(r["critical_returned"] for r in own),
                p50_ms=float(np.percentile([r["latency_ms"] for r in own], 50)),
                p95_ms=float(np.percentile([r["latency_ms"] for r in own], 95)),
            )
        )
    write("td_summary.csv", summary)
    return summary
