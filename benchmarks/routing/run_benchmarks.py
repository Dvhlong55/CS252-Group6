"""Reproduce simulated M10 evidence offline: python benchmarks/routing/run_benchmarks.py --seed 42.

No real trip logs: every truth duration is a seeded synthetic observation.
Unsafe baseline trips are censored (not assigned an invented finite travel time).
Wall-clock/RSS numbers naturally vary; paths, scenario draws and truth are seeded.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import random
import time
import tracemalloc
from statistics import mean, median
from typing import Any

import matplotlib
import networkx as nx
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from smartroute.routing.access import advance_access, road_access
from smartroute.routing.alternatives import alternatives, overlap_fraction
from smartroute.routing.costs import ReferenceCost
from smartroute.routing.graph_builder import ROOT, load_graph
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
from smartroute.routing.verify import verify_route

OUT = ROOT / "docs/routing/evidence"


def write_csv(name: str, rows: list[dict[str, Any]]) -> None:
    with (OUT / name).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def markdown(rows: list[dict[str, Any]]) -> str:
    headers = list(rows[0])

    def fmt(value: Any) -> str:
        return f"{value:.3f}" if isinstance(value, float) else str(value)

    return (
        "| "
        + " | ".join(headers)
        + " |\n| "
        + " | ".join("---" for _ in headers)
        + " |\n"
        + "\n".join(
            "| " + " | ".join(fmt(row[h]) for h in headers) + " |" for row in rows
        )
        + "\n"
    )


def simulated_truth(
    graph: nx.MultiDiGraph,
    route: RouteResult,
    vehicle: Vehicle,
    hazards: dict,
    congestion_factor: float,
    seed: int,
) -> tuple[float, int, int]:
    """Independent evaluator loaded from the precommitted truth parameter file."""
    from truth import simulated_truth as independent_truth

    return independent_truth(graph, route, vehicle, hazards, congestion_factor, seed)


def infinity_demo() -> dict[str, Any]:
    """Finite penalty permits an unsafe shortcut when every safe detour costs more."""
    g = nx.MultiDiGraph()
    g.add_weighted_edges_from([(0, 1, 1), (1, 3, 1e6), (0, 2, 600001), (2, 3, 600001)])

    def cost(e, d, t, v):
        return d["weight"], CostBreakdown(d["weight"])

    finite = dijkstra(g, 0, 3, cost, 0, Vehicle.SCOOTER_AUTO)
    g[1][3][0]["weight"] = math.inf
    forbidden = dijkstra(g, 0, 3, cost, 0, Vehicle.SCOOTER_AUTO)
    return dict(
        water_m=0.35,
        clearance_m=0.20,
        finite_penalty_s=1e6,
        finite_choice_unsafe=(1, 3, 0) in finite.edges,
        finite_cost_s=finite.total_time_s,
        infinity_choice_unsafe=(1, 3, 0) in forbidden.edges,
        infinity_cost_s=forbidden.total_time_s,
    )


def scenarios(
    graph: nx.MultiDiGraph, seed: int, count: int
) -> tuple[list[dict[str, Any]], list[int]]:
    from kpis import completion_metrics

    rng = random.Random(seed)
    cars = graph.edge_subgraph(
        [(u, v, k) for u, v, k, d in graph.edges(keys=True, data=True) if d["car_ok"]]
    )
    nodes = sorted(max(nx.strongly_connected_components(cars), key=len))
    records = []
    for scenario, cf in [("S1", 0.9), ("S2", 0.6), ("S3", 0.8)]:
        pairs = [rng.sample(nodes, 2) for _ in range(count)]
        hazards = {}
        if scenario != "S1":
            for i, (source, target) in enumerate(pairs):
                baseline = astar(
                    graph, source, target, ReferenceCost("V1"), 0, Vehicle.SCOOTER_AUTO
                )
                if baseline.edges:
                    candidates = [
                        e
                        for e in baseline.edges
                        if any(
                            name in str(graph.get_edge_data(*e).get("name", ""))
                            for name in (
                                "Nguyễn Hữu Cảnh",
                                "Ung Văn Khiêm",
                                "Bình Quới",
                                "Thanh Đa",
                            )
                        )
                    ]
                    chosen = rng.choice(candidates or baseline.edges)
                    hazards[chosen] = (
                        0.32 if i % 4 else 0.55,
                        scenario == "S3" and i % 2 == 0,
                    )
        states = {
            e: HazardState(depth, frozenset({"CLOSED"}) if closed else frozenset())
            for e, (depth, closed) in hazards.items()
        }
        overlay = DictOverlay(states, decay_per_min=0, ttl_s=1e9)
        for i, (source, target) in enumerate(pairs):
            for vehicle in (Vehicle.SCOOTER_AUTO, Vehicle.SUV):
                for model in ("V1", "V2", "V3"):
                    cost = ReferenceCost(
                        model, overlay=overlay, snapshot_at=0, congestion_factor=cf,
                        queue_factor=SCENARIO_QUEUE_FACTOR,
                    )
                    route = astar(graph, source, target, cost, 0, vehicle)
                    from truth import PARAMS, evaluate_route

                    for regime in PARAMS["regimes"]:
                        truth_cf = PARAMS["scenario_cf"][scenario]
                        evaluation = (
                            evaluate_route(
                                graph,
                                route,
                                vehicle,
                                hazards,
                                truth_cf,
                                seed + i,
                                regime,
                            )
                            if route.status == RouteStatus.OK
                            else dict(
                                total_s=math.inf,
                                critical=0,
                                closures=0,
                                drive_s=0,
                                signal_s=0,
                                hazard_s=0,
                            )
                        )
                        truth, critical, closed = (
                            evaluation[key]
                            for key in ("total_s", "critical", "closures")
                        )
                        if model == "V3" and route.status == RouteStatus.OK:
                            assert (
                                verify_route(
                                    graph, route, cost, 0, vehicle, overlay=overlay
                                ).status
                                == RouteStatus.OK
                            )
                            if regime == "T-base":
                                assert critical == closed == 0
                        eta = route.total_time_s
                        mape = (
                            abs(eta - truth) / truth * 100
                            if math.isfinite(truth) and truth > 0
                            else None
                        )
                        records.append(
                            dict(
                                scenario=scenario,
                                truth_regime=regime,
                                pair=i,
                                source=source,
                                target=target,
                                vehicle=vehicle.value,
                                model=model,
                                status=route.status.value,
                                predicted_s=eta if math.isfinite(eta) else "",
                                simulated_s=truth if math.isfinite(truth) else "",
                                mape_pct=mape if mape is not None else "",
                                distance_m=route.distance_m,
                                critical_encounters=critical,
                                closed_encounters=closed,
                                model_cf=cf,
                                simulated=True,
                                path_hash=hashlib.sha256(
                                    str(route.edges).encode()
                                ).hexdigest(),
                                drive_s=route.breakdown.drive_s,
                                signal_s=route.breakdown.signal_s,
                                hazard_s=route.breakdown.hazard_s,
                                truth_drive_s=evaluation["drive_s"]
                                if math.isfinite(truth)
                                else "",
                                truth_signal_s=evaluation["signal_s"]
                                if math.isfinite(truth)
                                else "",
                                truth_hazard_s=evaluation["hazard_s"]
                                if math.isfinite(truth)
                                else "",
                                error_drive_pct=100
                                * (route.breakdown.drive_s - evaluation["drive_s"])
                                / truth
                                if math.isfinite(truth) and truth > 0
                                else "",
                                error_signal_pct=100
                                * (route.breakdown.signal_s - evaluation["signal_s"])
                                / truth
                                if math.isfinite(truth) and truth > 0
                                else "",
                                error_hazard_pct=100
                                * (route.breakdown.hazard_s - evaluation["hazard_s"])
                                / truth
                                if math.isfinite(truth) and truth > 0
                                else "",
                            )
                        )
        print(f"{scenario}: simulated {count} OD x 2 vehicles x 3 models", flush=True)
    write_csv("scenario_trips.csv", records)
    from error_analysis import summarize

    summarize(records, write_csv)
    base = {
        (r["truth_regime"], r["scenario"], r["pair"], r["vehicle"]): r
        for r in records
        if r["model"] == "V1"
    }
    summary = []
    for regime in ("T-base", "T-perturbed", "T-adversarial"):
        for scenario in ("S1", "S2", "S3"):
            for model in ("V1", "V2", "V3"):
                rows = [
                    r
                    for r in records
                    if r["scenario"] == scenario
                    and r["model"] == model
                    and r["truth_regime"] == regime
                ]
                completed = [r for r in rows if r["simulated_s"] != ""]
                saved = []
                overhead = []
                for r in completed:
                    b = base[
                        (r["truth_regime"], r["scenario"], r["pair"], r["vehicle"])
                    ]
                    if b["simulated_s"] != "":
                        saved.append(
                            100
                            * (b["simulated_s"] - r["simulated_s"])
                            / b["simulated_s"]
                        )
                    if b["distance_m"] > 0:
                        overhead.append(100 * (r["distance_m"] / b["distance_m"] - 1))
                summary.append(
                    dict(
                        scenario=scenario,
                        truth_regime=regime,
                        model=model,
                        trips=len(rows),
                        completed=len(completed),
                        mean_sim_s=mean(r["simulated_s"] for r in completed)
                        if completed
                        else "",
                        median_sim_s=median(r["simulated_s"] for r in completed)
                        if completed
                        else "",
                        saved_vs_v1_pct=mean(saved) if saved else "",
                        paired_safe_n=len(saved),
                        mape_pct=mean(r["mape_pct"] for r in completed)
                        if completed
                        else "",
                        **completion_metrics(rows),
                        closures=sum(r["closed_encounters"] for r in rows),
                        distance_overhead_pct=mean(overhead) if overhead else "",
                    )
                )
    write_csv("scenario_summary.csv", summary)
    worst = []
    for model in ("V1", "V2", "V3"):
        candidates = sorted(
            (r for r in records if r["model"] == model),
            key=lambda r: (
                r["critical_encounters"] + r["closed_encounters"],
                r["mape_pct"] if r["mape_pct"] != "" else -1,
            ),
            reverse=True,
        )[:10]
        for row in candidates:
            from error_analysis import category

            worst.append(
                {
                    **row,
                    "cause_category": category(row),
                    "cause": "Largest absolute signed component discrepancy; simulation accounting, not field causal identification",
                }
            )
    write_csv("worst_cases.csv", worst)
    from collections import Counter

    counts = Counter((r["model"], r["cause_category"]) for r in worst)
    write_csv(
        "error_categories.csv",
        [dict(model=m, category=c, count=n) for (m, c), n in sorted(counts.items())],
    )
    ranks = []
    for regime in ("T-base", "T-perturbed", "T-adversarial"):
        values = []
        for model in ("V1", "V2", "V3"):
            cohort = [
                r
                for r in records
                if r["truth_regime"] == regime and r["model"] == model
            ]
            complete = [r for r in cohort if r["simulated_s"] != ""]
            values.append(
                dict(
                    simulation=True,
                    truth_regime=regime,
                    model=model,
                    safe_completion_rate=len(complete) / len(cohort),
                    critical_trips=sum(r["critical_encounters"] > 0 for r in cohort),
                    mape_pct=mean(r["mape_pct"] for r in complete),
                )
            )
        values.sort(
            key=lambda r: (
                -r["safe_completion_rate"],
                r["critical_trips"],
                r["mape_pct"],
            )
        )
        ranks.extend(
            {
                **row,
                "rank": i + 1,
                "rank_rule": "safe completion descending; critical trips ascending; MAPE ascending",
            }
            for i, row in enumerate(values)
        )
    write_csv("rank_stability.csv", ranks)
    return summary, nodes


ACCESS_PHASES = (0, 1, 2)


def flattened(graph: nx.MultiDiGraph, cost: Any, vehicle: Vehicle) -> nx.DiGraph:
    """Static I1 baseline over the engine's (node, access phase) states (F-0023).

    Nodes are (osm_node, phase) with the same destination-access rule as
    search.py (advance_access): destination-only roads may form a prefix and/or
    a suffix, never a shortcut between public roads. Plain node flattening let
    I1 take illegal shortcuts, so I1 and I2 optimised different problems.
    """
    simple = nx.DiGraph()
    simple.add_nodes_from((n, p) for n in sorted(graph) for p in ACCESS_PHASES)
    for e in sorted(graph.edges(keys=True)):
        data = graph.get_edge_data(*e)
        value, _ = cost(e, data, 0, vehicle)
        if not math.isfinite(value):
            continue
        access = road_access(data, vehicle)
        for phase in ACCESS_PHASES:
            nxt = advance_access(phase, access)
            if nxt < 0:
                continue
            a, b = (e[0], phase), (e[1], nxt)
            if not simple.has_edge(a, b) or value < simple[a][b]["weight"]:
                simple.add_edge(a, b, weight=value, key=e[2])
    return simple


def flat_shortest_paths(
    simple: nx.DiGraph, source: int, target: int, k: int
) -> list[list[tuple[int, int]]]:
    """Up to k NetworkX (Yen) shortest (node, phase) paths, ending in any phase."""
    sink = ("sink", target)
    simple.add_edges_from(((target, p), sink, {"weight": 0.0}) for p in ACCESS_PHASES)
    try:
        paths = nx.shortest_simple_paths(simple, (source, 0), sink, weight="weight")
        return [path[:-1] for path in itertools.islice(paths, k)]
    finally:
        simple.remove_node(sink)


def flat_shortest_path(simple: nx.DiGraph, source: int, target: int) -> list[tuple[int, int]]:
    """NetworkX shortest (node, phase) path from phase 0 to the target in any phase."""
    sink = ("sink", target)
    simple.add_edges_from(((target, p), sink, {"weight": 0.0}) for p in ACCESS_PHASES)
    try:
        return nx.shortest_path(simple, (source, 0), sink, weight="weight")[:-1]
    finally:
        simple.remove_node(sink)


def route_from_nodes(
    graph: nx.MultiDiGraph, simple: nx.DiGraph, states: list[tuple[int, int]]
) -> RouteResult:
    """Rebuild a RouteResult from a flattened (node, phase) path."""
    nodes = [n for n, _ in states]
    edges = [(a[0], b[0], simple[a][b]["key"]) for a, b in zip(states, states[1:])]
    elapsed = 0.0
    arrivals = [0.0]
    for a, b in zip(states, states[1:]):
        elapsed += simple[a][b]["weight"]
        arrivals.append(elapsed)
    return RouteResult(
        RouteStatus.OK,
        nodes=nodes,
        edges=edges,
        distance_m=sum(graph.get_edge_data(*e)["length"] for e in edges),
        total_time_s=elapsed,
        breakdown=CostBreakdown(elapsed),
        arrival_times=arrivals,
    )


def algorithm_tracks(
    graph: nx.MultiDiGraph, nodes: list[int], seed: int, count: int
) -> tuple[Any, ...]:
    rng = random.Random(seed)
    pairs = [rng.sample(nodes, 2) for _ in range(count)]
    vehicle = Vehicle.SCOOTER_AUTO
    cost = ReferenceCost("V3", snapshot_at=0, congestion_factor=0.6)
    start = time.perf_counter()
    compiled = compile_snapshot(graph, cost, 0, vehicle)
    compile_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    simple = flattened(graph, cost, vehicle)
    flatten_ms = (time.perf_counter() - start) * 1000
    methods = {
        "I1 NetworkX static": lambda a, b: route_from_nodes(
            graph, simple, flat_shortest_path(simple, a, b)
        ),
        "I2 Dijkstra": lambda a, b: dijkstra(graph, a, b, cost, 0, vehicle),
        "I3 A*": lambda a, b: astar(graph, a, b, cost, 0, vehicle),
        "I4 A* compiled": lambda a, b: astar(graph, a, b, compiled, 0, vehicle),
    }
    records = []
    mem = []
    for name, run in methods.items():
        for i, (source, target) in enumerate(pairs):
            start = time.perf_counter()
            r = run(source, target)
            latency = (time.perf_counter() - start) * 1000
            records.append(
                dict(
                    iteration=name,
                    pair=i,
                    source=source,
                    target=target,
                    cost_s=r.total_time_s,
                    latency_ms=latency,
                    expanded=r.nodes_expanded if not name.startswith("I1") else "",
                    setup_ms=compile_ms
                    if name.startswith("I4")
                    else flatten_ms
                    if name.startswith("I1")
                    else 0,
                )
            )
        tracemalloc.start()
        run(*pairs[len(pairs) // 2])
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        mem.append(
            dict(
                iteration=name,
                query_allocation_peak_bytes=peak,
                measurement="one representative query; excluded from latency samples",
            )
        )
        print(name, "complete", flush=True)
    oracle = {
        r["pair"]: r["cost_s"] for r in records if r["iteration"] == "I2 Dijkstra"
    }
    for row in records:
        row["identical_cost_vs_I2"] = math.isclose(
            row["cost_s"], oracle[row["pair"]], abs_tol=1e-7
        )
        assert row["identical_cost_vs_I2"]
    write_csv("algorithm_queries.csv", records)
    write_csv("algorithm_memory.csv", mem)
    summary = []
    for name in methods:
        rows = [r for r in records if r["iteration"] == name]
        summary.append(
            dict(
                iteration=name,
                p50_ms=float(np.percentile([r["latency_ms"] for r in rows], 50)),
                p95_ms=float(np.percentile([r["latency_ms"] for r in rows], 95)),
                mean_expanded=mean(r["expanded"] for r in rows)
                if not name.startswith("I1")
                else "not instrumented",
                setup_ms=rows[0]["setup_ms"],
                identical_cost=True,
            )
        )
    write_csv("algorithm_summary.csv", summary)
    return summary, pairs, compiled, simple


def track_comparisons(
    graph: nx.MultiDiGraph, pairs: list, cost: Any, simple: nx.DiGraph
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = []
    for i, (source, target) in enumerate(pairs[:20]):
        best = astar(graph, source, target, cost, 0, Vehicle.SCOOTER_AUTO)
        start = time.perf_counter()
        found = alternatives(graph, best, cost, 0, Vehicle.SCOOTER_AUTO)
        penalty_ms = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        yen = [
            route_from_nodes(graph, simple, p)
            for p in flat_shortest_paths(simple, source, target, 3)
        ]
        yen_ms = (time.perf_counter() - start) * 1000
        for method, values, elapsed in [
            ("penalty", found, penalty_ms),
            ("Yen", yen[1:], yen_ms),
        ]:
            rows.append(
                dict(
                    pair=i,
                    method=method,
                    latency_ms=elapsed,
                    candidates=len(values),
                    diverse_accepted=sum(
                        overlap_fraction(graph, best, r) < 0.7
                        and r.total_time_s <= 1.5 * best.total_time_s
                        for r in values
                    ),
                    mean_overlap=mean(overlap_fraction(graph, best, r) for r in values)
                    if values
                    else "",
                )
            )
    write_csv("alternative_tracks.csv", rows)
    drive = load_graph(ROOT / "data/graphs/binh_thanh_drive.graphml.gz")
    common = sorted(set(graph) & set(drive))
    rng = random.Random(42)
    graph_rows = []
    for i in range(20):
        source, target = rng.sample(common, 2)
        for track, g in [("G-A", drive), ("G-B", graph)]:
            r = astar(g, source, target, ReferenceCost("V2"), 0, Vehicle.SCOOTER_AUTO)
            graph_rows.append(
                dict(
                    pair=i,
                    track=track,
                    source=source,
                    target=target,
                    nodes=len(g),
                    edges=g.number_of_edges(),
                    distance_m=r.distance_m,
                    eta_s=r.total_time_s,
                )
            )
    write_csv("graph_tracks.csv", graph_rows)
    write_csv("infinity_vs_penalty.csv", [infinity_demo()])
    return rows, graph_rows


# The controlled S1-S3 experiment pins C_edge per scenario (cf). It pins C_queue
# the same way, to the constant 1/1.2 signal multiplier the frozen evidence was
# produced with, so docs/routing/evidence stays reproducible after QĐ8 added a
# time-of-day C_queue(t) to the live router.
SCENARIO_QUEUE_FACTOR = 1 / 1.2


def monte_carlo(
    graph: nx.MultiDiGraph,
    source: int,
    target: int,
    edge: tuple[int, int, int],
    *,
    seed: int = 42,
    runs: int = 1000,
) -> list[dict[str, Any]]:
    """Exploratory depth uncertainty: fixed route, Gaussian water +/- noise, seconds."""
    vehicle = Vehicle.SCOOTER_AUTO
    rng = random.Random(seed)
    choices = {}
    for label, depth in [("expected depth", 0.16), ("depth +5cm margin", 0.21)]:
        overlay = DictOverlay({edge: HazardState(depth)}, decay_per_min=0)
        cost = ReferenceCost(
            "V3", overlay=overlay, snapshot_at=0, congestion_factor=0.6,
            queue_factor=SCENARIO_QUEUE_FACTOR,
        )
        choices[label] = astar(graph, source, target, cost, 0, vehicle)
    rows = []
    for run in range(runs):
        depth = max(0, rng.gauss(0.16, 0.06))
        cf = rng.uniform(0.5, 0.7)
        for label, route in choices.items():
            duration, critical, _ = simulated_truth(
                graph, route, vehicle, {edge: (depth, False)}, cf, seed + run
            )
            rows.append(
                dict(
                    run=run,
                    policy=label,
                    depth_m=depth,
                    simulated_s=duration if math.isfinite(duration) else "",
                    critical=critical,
                )
            )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--pairs", type=int, default=50)
    args = parser.parse_args()
    if args.pairs < 50:
        parser.error("At least 50 pairs per scenario are required")
    started = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    graph = load_graph()
    from patterns import generate as graph_patterns

    graph_patterns(graph, write_csv, OUT)
    summary, nodes = scenarios(graph, args.seed, args.pairs)
    from graph_utility import benchmark as graph_utility

    graph_utility(graph, write_csv)
    from controlled_evaluation import benchmark as controlled_benchmark

    controlled_benchmark(write_csv, OUT)
    from dynamic_i1 import benchmark as changing_context

    changing_context(graph, nodes, args.seed, write_csv)
    from td_benchmark import benchmark as temporal_benchmark

    temporal_benchmark(graph, write_csv, args.seed)
    alg, pairs, cost, simple = algorithm_tracks(graph, nodes, args.seed, 50)
    alt, tracks = track_comparisons(graph, pairs, cost, simple)
    alt_summary = [
        dict(
            method=m,
            mean_ms=mean(r["latency_ms"] for r in alt if r["method"] == m),
            mean_diverse=mean(r["diverse_accepted"] for r in alt if r["method"] == m),
        )
        for m in ("penalty", "Yen")
    ]
    write_csv("alternative_summary.csv", alt_summary)
    graph_summary = [
        dict(
            track=t,
            nodes=next(r["nodes"] for r in tracks if r["track"] == t),
            edges=next(r["edges"] for r in tracks if r["track"] == t),
            mean_eta_s=mean(r["eta_s"] for r in tracks if r["track"] == t),
        )
        for t in ("G-A", "G-B")
    ]
    write_csv("graph_summary.csv", graph_summary)
    text = "# Simulated benchmark evidence\n\nNo real trips. Frozen independent truth regimes are simulation, not empirical calibration; T-base retains copied assumptions while adversarial uses lognormal speeds and continuous quadratic flood drag. Unsafe/no-route cases are censored; saved-time percentages use only paired safe trips. I1/I4 setup is separately reported; I4 reuses one immutable context across 50 OD pairs. Memory samples exclude instrumentation from latency.\n\n"
    for title, rows in [
        ("Cost-model iterations", summary),
        ("Algorithm iterations", alg),
        ("Alternative tracks (20 pairs)", alt_summary),
        ("Graph tracks (20 shared pairs)", graph_summary),
    ]:
        text += "## " + title + "\n\n" + markdown(rows) + "\n"
    (OUT / "BENCHMARKS.md").write_text(text)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for model in ("V1", "V2", "V3"):
        rows = [
            r for r in summary if r["model"] == model and r["truth_regime"] == "T-base"
        ]
        axes[0].plot(
            [r["scenario"] for r in rows],
            [r["mean_sim_s"] for r in rows],
            marker="o",
            label=model,
        )
    axes[0].set_title("SIMULATION: completed-trip mean")
    axes[0].set_ylabel("Seconds (different completed subsets)")
    axes[0].legend()
    axes[1].bar([r["iteration"].split()[0] for r in alg], [r["p95_ms"] for r in alg])
    axes[1].set_title("Query p95, setup excluded")
    axes[1].set_ylabel("ms")
    fig.tight_layout()
    fig.savefig(OUT / "iterations.png", dpi=150)
    plt.close(fig)
    before = json.loads((OUT / "performance_initial.json").read_text())
    after = json.loads((OUT / "performance.json").read_text())
    write_csv(
        "loader_before_after.csv",
        [
            dict(
                iteration=label,
                load_s=p["load_s"],
                peak_rss_mb=p["peak_rss_mb"],
                p50_ms=p["p50_ms"],
                p95_ms=p["p95_ms"],
            )
            for label, p in [
                ("whole-XML initial", before),
                ("streamed and settled-edge pruning", after),
            ]
        ],
    )
    mc = monte_carlo(
        graph, 366419346, 14086099584, (366419346, 12437015526, 0), seed=args.seed
    )
    write_csv("monte_carlo.csv", mc)
    mc_summary = []
    fig, ax = plt.subplots(figsize=(7, 4))
    for policy in ("expected depth", "depth +5cm margin"):
        rows = [r for r in mc if r["policy"] == policy]
        finite = [r["simulated_s"] for r in rows if r["simulated_s"] != ""]
        mc_summary.append(
            dict(
                policy=policy,
                runs=len(rows),
                critical_probability=sum(r["critical"] > 0 for r in rows) / len(rows),
                mean_safe_eta_s=mean(finite),
                p95_safe_eta_s=float(np.percentile(finite, 95)),
            )
        )
        ax.hist(finite, bins=25, alpha=0.6, label=policy)
    ax.set_title("EXPLORATORY SIMULATION: ETA of safe completions")
    ax.set_xlabel("Seconds")
    ax.set_ylabel("Runs")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "monte_carlo.png", dpi=150)
    plt.close(fig)
    write_csv("monte_carlo_summary.csv", mc_summary)
    with (OUT / "BENCHMARKS.md").open("a") as stream:
        stream.write(
            "\n## Exploratory uncertainty: one fixed corridor, 1,000 seeded draws\n\n"
            + markdown(mc_summary)
            + "\nGaussian depth mean 0.16 m, sigma 0.06 m; congestion factor uniform [0.5,0.7]; stochastic signal arrivals. This is synthetic sensitivity analysis, not calibrated risk.\n"
        )
    duration = time.perf_counter() - started
    (OUT / "benchmark_manifest.json").write_text(
        json.dumps(
            dict(
                seed=args.seed,
                scenario_pairs=args.pairs,
                wall_s=duration,
                simulation=True,
                graph_sha256=json.loads(
                    (ROOT / "data/graphs/binh_thanh.meta.json").read_text()
                )["sha256"],
            ),
            indent=2,
        )
        + "\n"
    )
    from kpis import generate

    generate()
    from reporting import generate as generate_report

    generate_report()
    from defense_demo import save_demo

    save_demo(graph)
    duration = time.perf_counter() - started
    manifest_path = OUT / "benchmark_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["wall_s"] = duration
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Complete in {duration:.2f} seconds. See {OUT}/BENCHMARKS.md", flush=True)
    assert duration < 600, "Benchmark exceeds ten-minute target"


if __name__ == "__main__":
    main()
