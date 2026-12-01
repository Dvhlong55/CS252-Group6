"""Graph size, load time, memory and search latency per routing area.

Each area is measured in a fresh subprocess so peak RSS is that area's alone.
Same protocol as report_latency.py (seeded OD pairs from the scooter public
core, depart 2026-11-21 17:30 ICT, no overlay, search only, min of repeats).

Run:  PYTHONPATH=src python benchmarks/routing/area_scaling.py [--pairs 50]
Out:  tests/evaluation_results/citywide/area_scaling.{json,md}
"""

from __future__ import annotations

import argparse
import gc
import json
import platform
import random
import statistics
import subprocess
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "tests/evaluation_results/citywide"
DEPART = 1795257000.0


def _rss_mib() -> float:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("size", wintypes.DWORD),
                ("page_fault_count", wintypes.DWORD),
                ("peak_working_set", ctypes.c_size_t),
                ("working_set", ctypes.c_size_t),
                ("peak_paged_pool", ctypes.c_size_t),
                ("paged_pool", ctypes.c_size_t),
                ("peak_nonpaged_pool", ctypes.c_size_t),
                ("nonpaged_pool", ctypes.c_size_t),
                ("pagefile_usage", ctypes.c_size_t),
                ("peak_pagefile_usage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters(size=ctypes.sizeof(ProcessMemoryCounters))
        current_process = ctypes.windll.kernel32.GetCurrentProcess
        current_process.restype = wintypes.HANDLE
        query = ctypes.windll.psapi.GetProcessMemoryInfo
        query.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD]
        if not query(current_process(), ctypes.byref(counters), counters.size):
            raise ctypes.WinError()
        return counters.peak_working_set / 2**20

    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 2**20 if sys.platform == "darwin" else peak / 1024


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    k = (len(ordered) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)


def measure(area_id: str, pairs_n: int, repeats: int, seed: int) -> dict:
    from shapely import intersects_xy

    from smartroute.routing.api import _public_core
    from smartroute.routing.areas import get_area
    from smartroute.routing.boundary import load_boundary
    from smartroute.routing.costs import ReferenceCost, signal_delay_table
    from smartroute.routing.graph_builder import load_graph
    from smartroute.routing.search import astar, dijkstra, great_circle_m
    from smartroute.routing.types import RouteStatus, Vehicle

    spec = get_area(area_id)
    path = spec.motorbike_graph
    gc.collect()
    rss_before = _rss_mib()
    started = perf_counter()
    graph = load_graph(path)
    load_s = perf_counter() - started
    rss_loaded = _rss_mib()
    vehicle = Vehicle.SCOOTER_AUTO
    core = sorted(_public_core(graph, vehicle))
    district = load_boundary(area=area_id)[0]
    within = intersects_xy(
        district,
        [graph.nodes[n]["x"] for n in core],
        [graph.nodes[n]["y"] for n in core],
    )
    core = [node for node, inside in zip(core, within) if inside]
    rng = random.Random(seed)
    pairs = [tuple(rng.sample(core, 2)) for _ in range(pairs_n)]
    table = signal_delay_table(graph)
    rows = []
    for name, search, signal_table in (
        ("Dijkstra (on-the-fly signal)", dijkstra, None),
        ("A* (departure snapshot, cached signal delays)", astar, table),
    ):
        cost = ReferenceCost("V3", snapshot_at=DEPART, signal_table=signal_table)
        for s, t in pairs[:3]:
            search(graph, s, t, cost, DEPART, vehicle)
        times, expanded, ok = [], [], 0
        for s, t in pairs:
            best = float("inf")
            for _ in range(repeats):
                t0 = perf_counter()
                result = search(graph, s, t, cost, DEPART, vehicle)
                best = min(best, (perf_counter() - t0) * 1000)
            times.append(best)
            expanded.append(result.nodes_expanded)
            ok += result.status == RouteStatus.OK
        rows.append(
            {
                "configuration": name,
                "p50_ms": round(statistics.median(times), 2),
                "p95_ms": round(percentile(times, 0.95), 2),
                "max_ms": round(max(times), 2),
                "mean_nodes_expanded": round(statistics.mean(expanded), 1),
                "routes_ok": ok,
            }
        )
    # End-to-end facade: coordinate snapping (cached geographic index), search, verification; no alternatives.
    from smartroute.routing.api import plan_route

    coords = [
        (
            (graph.nodes[s]["y"], graph.nodes[s]["x"]),
            (graph.nodes[t]["y"], graph.nodes[t]["x"]),
        )
        for s, t in pairs
    ]
    plan_route(*coords[0], DEPART, vehicle, graph=graph, k_alternatives=0)
    times, ok = [], 0
    for origin, destination in coords:
        best = float("inf")
        for _ in range(repeats):
            t0 = perf_counter()
            result = plan_route(
                origin, destination, DEPART, vehicle, graph=graph, k_alternatives=0
            )
            best = min(best, (perf_counter() - t0) * 1000)
        times.append(best)
        ok += result.status in (RouteStatus.OK, RouteStatus.DEGRADED_DATA)
    rows.append(
        {
            "configuration": "plan_route end-to-end (coords, k=0)",
            "p50_ms": round(statistics.median(times), 2),
            "p95_ms": round(percentile(times, 0.95), 2),
            "max_ms": round(max(times), 2),
            "mean_nodes_expanded": None,
            "routes_ok": ok,
        }
    )
    crow = [
        great_circle_m(
            graph.nodes[s]["y"],
            graph.nodes[s]["x"],
            graph.nodes[t]["y"],
            graph.nodes[t]["x"],
        )
        for s, t in pairs
    ]
    return {
        "area_id": area_id,
        "graph_file": str(path.relative_to(ROOT)),
        "file_mib": round(path.stat().st_size / 2**20, 2),
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "load_s": round(load_s, 2),
        "rss_before_load_mib": round(rss_before, 1),
        "peak_rss_after_load_mib": round(rss_loaded, 1),
        "peak_rss_end_mib": round(_rss_mib(), 1),
        "pairs": pairs_n,
        "repeats_min_of": repeats,
        "seed": seed,
        "od_crow_km_p50": round(statistics.median(crow) / 1000, 2),
        "od_crow_km_max": round(max(crow) / 1000, 2),
        "search": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--areas", nargs="+", default=["binh_thanh", "hcmc"])
    parser.add_argument("--pairs", type=int, default=50)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--child", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        print(json.dumps(measure(args.child, args.pairs, args.repeats, args.seed)))
        return
    results = []
    for area in args.areas:
        out = subprocess.check_output(
            [
                sys.executable,
                __file__,
                "--child",
                area,
                "--pairs",
                str(args.pairs),
                "--repeats",
                str(args.repeats),
                "--seed",
                str(args.seed),
            ],
            text=True,
        )
        results.append(json.loads(out.strip().splitlines()[-1]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "area_scaling.json").write_text(json.dumps(results, indent=2) + "\n")
    lines = [
        "| area | nodes | edges | file MiB | load s | peak RSS MiB | search | p50 ms | p95 ms | max ms | nodes expanded |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        for s in r["search"]:
            lines.append(
                f"| {r['area_id']} | {r['nodes']:,} | {r['edges']:,} | {r['file_mib']} | {r['load_s']} | "
                f"{r['peak_rss_after_load_mib']} | {s['configuration']} | {s['p50_ms']} | {s['p95_ms']} | "
                f"{s['max_ms']} | {s['mean_nodes_expanded']} |"
            )
    lines.append(
        f"\nMachine: {platform.machine()} {platform.platform()}, Python {platform.python_version()}. "
        f"{args.pairs} seeded OD pairs (seed {args.seed}) per area from the in-district scooter public core, "
        "depart 2026-11-21 17:30 ICT, no overlay, search only, min of "
        f"{args.repeats} runs. Peak RSS is the OS-reported high-water mark of a fresh process after load_graph.\n"
    )
    text = "\n".join(lines)
    (OUT / "area_scaling.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
