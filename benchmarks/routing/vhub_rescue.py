"""QĐ18 evidence: how many S2/S3 NO_SAFE_ROUTE trips a V_hub transfer completes.

Rebuilds exactly the seeded S1-S3 hazards of run_benchmarks.scenarios (seed 42,
same RNG call order), re-runs V3 for every trip, and for each NO_SAFE_ROUTE trip
calls routing.multimodal.plan_multimodal on the same overlay (leg 1 with the
traveller's H_safe, leg 2 with an SUV-class 0.50 m vehicle, 10 min transfer).
CLOSED edges stay closed for every vehicle. Simulation only, not field data.

Run:  PYTHONPATH=src python benchmarks/routing/vhub_rescue.py [--pairs 50]
Out:  tests/evaluation_results/w10/T5_vhub_rescue.{csv,md}
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from smartroute.routing.api import default_graph, plan_route  # noqa: E402
from smartroute.routing.costs import ReferenceCost  # noqa: E402
from smartroute.routing.multimodal import HUBS, plan_multimodal  # noqa: E402
from smartroute.routing.search import astar  # noqa: E402
from smartroute.routing.stubs import DictOverlay  # noqa: E402
from smartroute.routing.types import HazardState, RouteStatus, Vehicle  # noqa: E402

OUT = ROOT / "tests/evaluation_results/w10"
NAMES = ("Nguyễn Hữu Cảnh", "Ung Văn Khiêm", "Bình Quới", "Thanh Đa")


def scenario_hazards(graph: nx.MultiDiGraph, seed: int, count: int):
    """Same RNG sequence as run_benchmarks.scenarios: yields (scenario, pairs, overlay)."""
    rng = random.Random(seed)
    cars = graph.edge_subgraph(
        [(u, v, k) for u, v, k, d in graph.edges(keys=True, data=True) if d["car_ok"]]
    )
    nodes = sorted(max(nx.strongly_connected_components(cars), key=len))
    for scenario in ("S1", "S2", "S3"):
        pairs = [rng.sample(nodes, 2) for _ in range(count)]
        hazards = {}
        if scenario != "S1":
            for i, (source, target) in enumerate(pairs):
                baseline = astar(graph, source, target, ReferenceCost("V1"), 0, Vehicle.SCOOTER_AUTO)
                if baseline.edges:
                    candidates = [
                        e for e in baseline.edges
                        if any(n in str(graph.get_edge_data(*e).get("name", "")) for n in NAMES)
                    ]
                    chosen = rng.choice(candidates or baseline.edges)
                    hazards[chosen] = (0.32 if i % 4 else 0.55, scenario == "S3" and i % 2 == 0)
        states = {
            e: HazardState(depth, frozenset({"CLOSED"}) if closed else frozenset())
            for e, (depth, closed) in hazards.items()
        }
        yield scenario, pairs, DictOverlay(states, decay_per_min=0, ttl_s=1e9)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    graph = default_graph()
    rows = []
    for scenario, pairs, overlay in scenario_hazards(graph, args.seed, args.pairs):
        if scenario == "S1":
            continue
        trips = no_safe = rescued = 0
        extra_min = []
        for source, target in pairs:
            for vehicle in (Vehicle.SCOOTER_AUTO, Vehicle.SUV):
                trips += 1
                direct = plan_route(source, target, 0.0, vehicle, graph=graph, overlay=overlay, k_alternatives=0)
                if direct.status != RouteStatus.NO_SAFE_ROUTE:
                    continue
                no_safe += 1
                plan = plan_multimodal(source, target, 0.0, vehicle, graph=graph, overlay=overlay)
                if plan.get("mode") == "multimodal":
                    rescued += 1
                    extra_min.append(plan["total_time_s"] / 60.0)
        rows.append({
            "scenario": scenario,
            "trips": trips,
            "v3_no_safe_route": no_safe,
            "completed_before_pct": round(100 * (trips - no_safe) / trips, 1),
            "rescued_by_vhub": rescued,
            "completed_after_pct": round(100 * (trips - no_safe + rescued) / trips, 1),
            "median_multimodal_min": round(sorted(extra_min)[len(extra_min) // 2], 1) if extra_min else None,
            "hubs": len(HUBS),
        })
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "T5_vhub_rescue.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    header = "| " + " | ".join(rows[0]) + " |\n|" + "---|" * len(rows[0]) + "\n"
    body = "".join("| " + " | ".join(str(v) for v in r.values()) + " |\n" for r in rows)
    note = (
        "\nSource: benchmarks/routing/vhub_rescue.py. Same seeded S2/S3 hazards as "
        "docs/routing/evidence/scenario_summary.csv (seed 42, 50 OD pairs x scooter/SUV). "
        "V3 here is the live plan_route (depart epoch 0), so its NO_SAFE_ROUTE count can differ "
        "slightly from the frozen evidence. A trip is rescued when plan_multimodal finds a verified "
        "two-leg route through one of the 5 fixed hubs (10 min transfer, leg 2 at H_safe 0.50 m). "
        "CLOSED edges block every vehicle. Simulation, not field data.\n"
    )
    (OUT / "T5_vhub_rescue.md").write_text(header + body + note, encoding="utf-8")
    print(header + body + note)


if __name__ == "__main__":
    main()
