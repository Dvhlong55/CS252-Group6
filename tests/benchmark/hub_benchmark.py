"""Measure direct and hub-assisted safe completion on the W8 stress scenarios.

Both planners receive the same graph, vehicle, origin, destination, departure
and flood overlay. QĐ18 returns a direct trip, a two-leg transfer, or no route.
The CSV records the measured status and durations for each available leg.

Run from the repository root:
    python tests/benchmark/hub_benchmark.py tests/benchmark/scenarios/SC*.yaml
Output: tests/evaluation_results/W9_hub.csv
"""

from __future__ import annotations

import csv
import sys
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_benchmark as rb  # noqa: E402

from smartroute.routing import api, graph_builder  # noqa: E402
from smartroute.routing.multimodal import plan_multimodal  # noqa: E402
from smartroute.routing.types import RouteStatus, Vehicle  # noqa: E402


def hub_fields(result):
    """Flatten a QĐ18 itinerary for the CSV, leaving unavailable times empty."""
    hub = result["hub"]
    legs = result.get("legs", [])
    total_time_s = result.get("total_time_s")
    if result["mode"] == "direct":
        legs = [result["direct"]]
        total_time_s = legs[0]["total_time_s"]

    return {
        "hub_status": result["status"],
        "mode": result["mode"],
        "hub_name": hub["name"] if hub else None,
        "leg_count": len(legs),
        "leg1_time_s": legs[0]["total_time_s"] if legs else None,
        "transfer_s": hub["transfer_s"] if hub else None,
        "leg2_time_s": legs[1]["total_time_s"] if len(legs) == 2 else None,
        "total_time_s": total_time_s,
    }


def run(paths, planner=plan_multimodal):
    graphs = {car: graph_builder.load_graph(p) for car, p in rb.GRAPHS.items()}
    rows = []
    for path in paths:
        spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        depart_at = datetime.fromisoformat(spec["depart_at_ict"]).replace(tzinfo=rb.ICT).timestamp()
        for depth in spec["ground_truth"]["depth_variants_m"]:
            for vname in spec["vehicles"]:
                vehicle = Vehicle[vname]
                graph = graphs[vehicle.car_like]
                truth, _ = rb.build_truth(graph, set(spec["ground_truth"]["streets"]), depth, depart_at)
                for od in spec["od_pairs"]:
                    origin, destination = tuple(od["origin"]), tuple(od["destination"])
                    direct = api.plan_route(origin, destination, depart_at, vehicle,
                                            graph=graph, overlay=truth, k_alternatives=0)
                    itinerary = planner(origin, destination, depart_at, vehicle, graph=graph, overlay=truth)
                    rows.append({
                        "scenario": spec["id"], "depth_m": depth, "vehicle": vname, "od": od["id"],
                        "baseline_status": direct.status.value, **hub_fields(itinerary),
                    })
    return rows


def main(argv=None) -> int:
    paths = argv if argv is not None else sys.argv[1:]
    if not paths:
        print("usage: hub_benchmark.py scenario.yaml [more.yaml ...]")
        return 2
    rows = run(paths)
    if not rows:
        print("no trips in the supplied scenarios")
        return 2
    rb.OUT.mkdir(parents=True, exist_ok=True)
    with (rb.OUT / "W9_hub.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for label, key in (("baseline", "baseline_status"), ("with V_hub", "hub_status")):
        completed = sum(row[key] == RouteStatus.OK.value for row in rows)
        print(f"{label} safe completion: {completed}/{len(rows)} ({completed / len(rows):.1%})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
