"""Empirical A* + Heuristic vs. Dijkstra benchmark for ClaimFinal (Section 9).

Measures on the same 50 seeded Binh Thanh OD pairs (seed=42, evening peak):
  - Nodes expanded (junctions popped from priority queue)
  - Edges evaluated (number of directed road-segment cost calls)
  - Median (p50) and slowest 5% (p95) search latency in ms
  - Exact optimality parity vs. Dijkstra (max |ETA_A* - ETA_Dijkstra|)

Run:  python benchmarks/routing/astar_vs_dijkstra_claimfinal.py
Out:  tests/evaluation_results/w10/claimfinal_astar_vs_dijkstra.{csv,md}
"""

from __future__ import annotations

import csv
import random
import statistics
import sys
from pathlib import Path
from time import perf_counter
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from smartroute.routing.api import _public_core  # noqa: E402
from smartroute.routing.costs import ReferenceCost, signal_delay_table  # noqa: E402
from smartroute.routing.graph_builder import load_graph  # noqa: E402
from smartroute.routing.search import astar, dijkstra  # noqa: E402
from smartroute.routing.types import RouteStatus, Vehicle  # noqa: E402

DEPART = 1795257000.0  # 2026-11-21 17:30 ICT (evening peak)
OUT_DIR = ROOT / "tests" / "evaluation_results" / "w10"


class CountingCostWrapper:
    """Transparent wrapper counting directed edge evaluations without altering costs."""

    def __init__(self, inner: ReferenceCost) -> None:
        self._inner = inner
        self.objective_unit = getattr(inner, "objective_unit", "s")
        self.heuristic_scale = getattr(inner, "heuristic_scale", 1.0)
        self.edge_evals = 0

    def __call__(self, edge: Any, data: dict[str, Any], t: float, vehicle: Vehicle) -> tuple[float, Any]:
        self.edge_evals += 1
        return self._inner(edge, data, t, vehicle)


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    k = (len(ordered) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)


def main(n_pairs: int = 50, seed: int = 42, repeats: int = 3) -> None:
    graph_path = ROOT / "data" / "graphs" / "binh_thanh.graphml.gz"
    graph = load_graph(graph_path)
    vehicle = Vehicle.SCOOTER_AUTO
    core = sorted(_public_core(graph, vehicle))
    rng = random.Random(seed)
    pairs = [tuple(rng.sample(core, 2)) for _ in range(n_pairs)]
    table = signal_delay_table(graph)

    configs = [
        ("I2: Dijkstra (early stop)", dijkstra, None),
        ("I3: A* + Heuristic (time-dependent)", astar, None),
        ("I4: A* + Heuristic + Precomputed D_base", astar, table),
    ]

    dijkstra_etas: dict[tuple[int, int], float] = {}
    summary_rows: list[dict[str, Any]] = []

    for label, fn, sig_table in configs:
        base_cost = ReferenceCost("V3", snapshot_at=DEPART, signal_table=sig_table)
        # Warm-up
        for s, t in pairs[:3]:
            fn(graph, s, t, base_cost, DEPART, vehicle)

        latencies_ms: list[float] = []
        nodes_list: list[int] = []
        edges_list: list[int] = []
        max_eta_diff = 0.0

        for s, t in pairs:
            # 1) Measure edge evaluations cleanly on one pass
            counter = CountingCostWrapper(base_cost)
            res = fn(graph, s, t, counter, DEPART, vehicle)
            nodes_list.append(res.nodes_expanded)
            edges_list.append(counter.edge_evals)

            # 2) Measure uninstrumented search latency (best of repeats)
            best_ms = float("inf")
            for _ in range(repeats):
                t0 = perf_counter()
                res_timed = fn(graph, s, t, base_cost, DEPART, vehicle)
                best_ms = min(best_ms, (perf_counter() - t0) * 1000.0)
            latencies_ms.append(best_ms)

            if res_timed.status == RouteStatus.OK:
                if fn is dijkstra:
                    dijkstra_etas[(s, t)] = res_timed.total_time_s
                elif (s, t) in dijkstra_etas:
                    max_eta_diff = max(max_eta_diff, abs(res_timed.total_time_s - dijkstra_etas[(s, t)]))

        summary_rows.append({
            "config": label,
            "pairs": n_pairs,
            "mean_nodes": round(statistics.mean(nodes_list), 1),
            "median_nodes": round(statistics.median(nodes_list), 1),
            "mean_edges": round(statistics.mean(edges_list), 1),
            "median_edges": round(statistics.median(edges_list), 1),
            "p50_ms": round(percentile(latencies_ms, 0.50), 2),
            "p95_ms": round(percentile(latencies_ms, 0.95), 2),
            "max_eta_diff_s": round(max_eta_diff, 6),
        })

    base_nodes = summary_rows[0]["mean_nodes"]
    base_edges = summary_rows[0]["mean_edges"]
    base_p50 = summary_rows[0]["p50_ms"]
    for row in summary_rows:
        row["node_reduction_pct"] = round((1.0 - row["mean_nodes"] / base_nodes) * 100.0, 1)
        row["edge_reduction_pct"] = round((1.0 - row["mean_edges"] / base_edges) * 100.0, 1)
        row["p50_speedup_pct"] = round((1.0 - row["p50_ms"] / base_p50) * 100.0, 1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = OUT_DIR / "claimfinal_astar_vs_dijkstra.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)

    md_lines = [
        "# ClaimFinal Benchmark: A* + Heuristic vs. Dijkstra (Binh Thanh Graph)",
        "",
        f"- **Graph:** Binh Thanh motorbike graph (`{graph.number_of_nodes():,}` nodes, `{graph.number_of_edges():,}` directed edges)",
        f"- **Workload:** {n_pairs} seeded OD pairs (`seed={seed}`), vehicle=`SCOOTER_AUTO`, departure=`17:30 ICT`",
        "",
        "| Algorithm | Mean Nodes Expanded | Mean Edges Evaluated | Edge Reduction | Median (p50 ms) | Slowest 5% (p95 ms) | Max ETA Diff vs Dijkstra |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in summary_rows:
        md_lines.append(
            f"| {r['config']} | {r['mean_nodes']:,.1f} ({-r['node_reduction_pct']:+.1f}%) | "
            f"{r['mean_edges']:,.1f} | -{r['edge_reduction_pct']:.1f}% | "
            f"{r['p50_ms']:.2f} ms | {r['p95_ms']:.2f} ms | {r['max_eta_diff_s']:.6f} s |"
        )
    md_path = OUT_DIR / "claimfinal_astar_vs_dijkstra.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print("\n".join(md_lines))


if __name__ == "__main__":
    main()
