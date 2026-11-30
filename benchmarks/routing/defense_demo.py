"""Three-minute narrated demo; real cached roads, explicitly simulated flood inputs."""

import json
import math
import socket

from smartroute.routing import plan_route
from smartroute.routing.graph_builder import ROOT, load_graph
from smartroute.routing.stubs import DictOverlay
from smartroute.routing.temporal import ForecastOverlay
from smartroute.routing.types import HazardState, RouteStatus, Vehicle

EDGE = (366419346, 12437015526, 0)
TARGET = 14086099584


def run_demo(graph=None):
    graph = load_graph() if graph is None else graph
    overlay = DictOverlay({EDGE: HazardState(0.32)}, decay_per_min=0)
    results = {}
    for name, vehicle in [("scooter", Vehicle.SCOOTER_AUTO), ("suv", Vehicle.SUV)]:
        results[name] = plan_route(
            EDGE[0], TARGET, 0, vehicle, graph=graph, overlay=overlay, k_alternatives=0
        )
    source = 10118771791
    dry = plan_route(
        source, TARGET, 0, Vehicle.SCOOTER_AUTO, graph=graph, k_alternatives=0
    )
    assert EDGE in dry.edges and dry.edges.index(EDGE) > 0
    onset = dry.arrival_times[dry.edges.index(EDGE)] - 0.01
    forecast = ForecastOverlay({EDGE: [(onset, HazardState(0.32)), (onset + 90, None)]})
    for name, model in [("snapshot_midtrip", "V3"), ("td_midtrip", "V3-TD")]:
        results[name] = plan_route(
            source,
            TARGET,
            0,
            Vehicle.SCOOTER_AUTO,
            graph=graph,
            overlay=forecast,
            cost_model=model,
            k_alternatives=0,
        )
    assert results["scooter"].status == results["suv"].status == RouteStatus.OK
    assert EDGE not in results["scooter"].edges and EDGE in results["suv"].edges
    # F-0004: the departure snapshot misses the mid-trip flood, the verifier
    # rejects that path at arrival time, and V3 reroutes around the edge.
    assert (
        results["snapshot_midtrip"].status == RouteStatus.OK
        and EDGE not in results["snapshot_midtrip"].edges
        and any("Rerouted around" in x for x in results["snapshot_midtrip"].explanation)
    )
    assert (
        results["td_midtrip"].status == RouteStatus.OK
        and EDGE not in results["td_midtrip"].edges
    )
    return results


def save_demo(graph=None):
    from kpis import write

    results = run_demo(graph)
    out = ROOT / "docs/routing/evidence"
    for file, names in [
        ("demo_vehicle_clearance.txt", ["scooter", "suv"]),
        ("demo_midtrip.txt", ["snapshot_midtrip", "td_midtrip"]),
    ]:
        content = "SIMULATION — real cached OSM roads; synthetic 0.32 m flood. Not field measurement.\n"
        content += "\n".join(
            name
            + "\n"
            + json.dumps(
                results[name].to_dict(), ensure_ascii=False, indent=2, allow_nan=False
            )
            for name in names
        )
        (out / file).write_text(content + "\n")
    rows = [
        dict(
            simulation=True,
            case=name,
            status=r.status.value,
            eta_s=r.total_time_s if math.isfinite(r.total_time_s) else "",
            distance_m=r.distance_m,
            max_depth_m=r.max_depth_m,
            crosses_demo_edge=EDGE in r.edges,
            graph="committed real OSM",
        )
        for name, r in results.items()
    ]
    write("demo_manifest.csv", rows)
    for row in rows:
        print(row)
    return results


if __name__ == "__main__":

    def blocked(*args, **kwargs):
        raise RuntimeError("Demo must remain offline")

    socket.create_connection = socket.getaddrinfo = blocked
    socket.socket.connect = socket.socket.connect_ex = socket.socket.sendto = blocked
    save_demo()
