"""W9: Multi-Modal Hub Transfer benchmark harness (safe-completion rate before / after V_hub).

Baseline (measured here): for every (scenario, depth, vehicle, OD) of the W8 scenarios, plan_route
with the hazard overlay and count how many trips end in NO_SAFE_ROUTE. safe completion =
trips with status OK / all trips.

After V_hub: only measured if the hub module exists. The harness looks for
    smartroute.routing.hub.plan_with_hub(origin, destination, depart_at, vehicle, *, graph, overlay)
returning an object with .status (RouteStatus) . If the module is missing the 'after' columns stay
empty and the report says so. Nothing is simulated or assumed in its place.

The baseline rate depends entirely on the hand-set scenario depths, so it is NOT the sprint
sheet's 9 %: report it as 'rate on the W8 stress scenarios'.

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
from smartroute.routing.types import Vehicle  # noqa: E402


def load_hub_planner():
    """Return plan_with_hub or None when the hub module has not been merged."""
    try:
        from smartroute.routing import hub  # type: ignore
        return getattr(hub, "plan_with_hub", None)
    except ImportError:
        return None


def rate(rows, key):
    """Share of rows whose `key` status is OK, ignoring rows where the key is empty."""
    vals = [r[key] for r in rows if r[key] != ""]
    return (sum(v == "OK" for v in vals) / len(vals), len(vals)) if vals else (None, 0)


def run(paths, planner):
    graphs = {car: graph_builder.load_graph(p) for car, p in rb.GRAPHS.items()}
    rows = []
    for path in paths:
        spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        t0 = datetime.fromisoformat(spec["depart_at_ict"]).replace(tzinfo=rb.ICT).timestamp()
        for depth in spec["ground_truth"]["depth_variants_m"]:
            for vname in spec["vehicles"]:
                vehicle = Vehicle[vname]
                graph = graphs[vehicle.car_like]
                truth, _ = rb.build_truth(graph, set(spec["ground_truth"]["streets"]), depth, t0)
                for od in spec["od_pairs"]:
                    o, d = tuple(od["origin"]), tuple(od["destination"])
                    base = api.plan_route(o, d, t0, vehicle, graph=graph, overlay=truth, k_alternatives=0)
                    row = dict(scenario=spec["id"], depth_m=depth, vehicle=vname, od=od["id"],
                               baseline_status=base.status.value, hub_status="")
                    if planner is not None and base.status.value != "OK":
                        row["hub_status"] = planner(o, d, t0, vehicle, graph=graph, overlay=truth).status.value
                    elif planner is not None:
                        row["hub_status"] = "OK"  # already completable without a transfer
                    rows.append(row)
    return rows


def main(argv=None) -> int:
    paths = argv if argv is not None else sys.argv[1:]
    if not paths:
        print("usage: hub_benchmark.py scenario.yaml [more.yaml ...]")
        return 2
    planner = load_hub_planner()
    rows = run(paths, planner)
    rb.OUT.mkdir(parents=True, exist_ok=True)
    with (rb.OUT / "W9_hub.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    b, n = rate(rows, "baseline_status")
    print(f"baseline safe completion: {b:.1%} of {n} trips (NO_SAFE_ROUTE = {n - round(b * n)})")
    if planner is None:
        print("hub module not found (smartroute.routing.hub.plan_with_hub): 'after' not measured")
    else:
        a, m = rate(rows, "hub_status")
        print(f"with V_hub safe completion: {a:.1%} of {m} trips")
    return 0


if __name__ == "__main__":
    sys.exit(main())
