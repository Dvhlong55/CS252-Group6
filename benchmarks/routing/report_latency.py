"""Latency evidence for the final report (QĐ1, QĐ2, section 2.3 KPI 1, section 5.1).

Same seeded OD pairs for every configuration on the Binh Thanh graph:
  1. Dijkstra (early stop), signal cycle read per edge (on-the-fly)
  2. Time-dependent A*, signal cycle read per edge (on-the-fly)
  3. Time-dependent A* + memoized D_base[v] table (QĐ2), the live plan_route path
Search only (no snapping, verification or alternatives). Wall clock varies by machine.

Run:  PYTHONPATH=src python benchmarks/routing/report_latency.py [--pairs 200] [--repeats 3]
Out:  tests/evaluation_results/w10/T1b_report_latency.{csv,md}
"""

from __future__ import annotations

import argparse
import csv
import os
import platform
import random
import statistics
import subprocess
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from smartroute.routing.api import _public_core, default_graph  # noqa: E402
from smartroute.routing.costs import ReferenceCost, signal_delay_table  # noqa: E402
from smartroute.routing.search import astar, dijkstra  # noqa: E402
from smartroute.routing.types import RouteStatus, Vehicle  # noqa: E402

DEPART = 1795257000.0  # 2026-11-21 17:30 ICT (evening peak)
OUT = ROOT / "tests/evaluation_results/w10"


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    k = (len(ordered) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)


def cpu_name() -> str:
    try:
        return subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
    except Exception:
        return platform.processor() or platform.machine()


def ram_gib() -> float | None:
    try:
        return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True)) / 2**30
    except Exception:
        try:
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
        except Exception:
            return None


def machine_line(cpu: str, ram: float | None, python: str) -> str:
    ram_txt = f"{ram:.0f} GiB RAM" if ram is not None else "RAM unknown"
    return f"Machine: {cpu}, {ram_txt}, Python {python}. "


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=200)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    graph = default_graph()
    vehicle = Vehicle.SCOOTER_AUTO
    core = sorted(_public_core(graph, vehicle))
    rng = random.Random(args.seed)
    pairs = [tuple(rng.sample(core, 2)) for _ in range(args.pairs)]
    table = signal_delay_table(graph)
    configs = [
        ("Dijkstra (on-the-fly signal)", dijkstra, None),
        ("TD-A* (on-the-fly signal)", astar, None),
        ("TD-A* + D_base memo (plan_route)", astar, table),
    ]
    rows = []
    reference: dict[tuple[int, int, bool], float] = {}
    for name, search, signal_table in configs:
        cost = ReferenceCost("V3", snapshot_at=DEPART, signal_table=signal_table)
        for s, t in pairs[:5]:  # warm-up
            search(graph, s, t, cost, DEPART, vehicle)
        times, expanded = [], []
        for s, t in pairs:
            best = float("inf")
            for _ in range(args.repeats):
                started = perf_counter()
                result = search(graph, s, t, cost, DEPART, vehicle)
                best = min(best, (perf_counter() - started) * 1000)
            times.append(best)
            expanded.append(result.nodes_expanded)
            if result.status == RouteStatus.OK:
                key = (s, t, signal_table is None)
                if key in reference:
                    assert abs(reference[key] - result.total_time_s) < 1e-6, (name, key)
                else:
                    reference[key] = result.total_time_s
        rows.append({
            "configuration": name,
            "pairs": len(pairs),
            "repeats_min_of": args.repeats,
            "p50_ms": round(statistics.median(times), 2),
            "p95_ms": round(percentile(times, 0.95), 2),
            "p99_ms": round(percentile(times, 0.99), 2),
            "mean_nodes_expanded": round(statistics.mean(expanded), 1),
        })
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "T1b_report_latency.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    ram = ram_gib()
    header = "| " + " | ".join(rows[0]) + " |\n|" + "---|" * len(rows[0]) + "\n"
    body = "".join("| " + " | ".join(str(v) for v in r.values()) + " |\n" for r in rows)
    note = (
        "\n" + machine_line(cpu_name(), ram, platform.python_version()) +
        f"Graph: {graph.number_of_nodes():,} nodes, {graph.number_of_edges():,} edges. "
        f"{len(pairs)} seeded OD pairs (seed {args.seed}) from the scooter public core, "
        f"depart 2026-11-21 17:30 ICT, no flood overlay; each pair timed {args.repeats} times, "
        "minimum kept. Search only (no snapping, verification or alternatives). "
        "Dijkstra and A* return identical costs on every pair; the memoized table keys the "
        "cycle by node (most important incident road), so its costs can differ from the "
        "per-edge on-the-fly cycle on mixed-class junctions.\n"
    )
    (OUT / "T1b_report_latency.md").write_text(header + body + note, encoding="utf-8")
    print(header + body + note)


if __name__ == "__main__":
    main()
