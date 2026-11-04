"""S1-S3 benchmark: hazard-blind (Before) vs hazard-aware (After) routing.

Before and After both use cost model V3 at the same departure time, so the only
difference is whether the router sees the flood overlay. Both routes are then
scored against the same hand-set ground truth.

Run from the repository root (needs feat/osm-routing):
    python tests/benchmark/run_benchmark.py tests/benchmark/scenarios/S1_binh_quoi_tide.yaml
"""

from __future__ import annotations

import csv
import math
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from smartroute.routing import api, graph_builder  # noqa: E402
from smartroute.routing.costs import ReferenceCost  # noqa: E402
from smartroute.routing.stubs import DictOverlay  # noqa: E402
from smartroute.routing.types import HazardState, Vehicle  # noqa: E402

# Bao's README: binh_thanh = motorbike graph (G-B), binh_thanh_drive = car graph (G-A).
GRAPHS = {
    False: ROOT / "data/graphs/elevation/binh_thanh.graphml.gz",
    True: ROOT / "data/graphs/elevation/binh_thanh_drive.graphml.gz",
}
OUT = ROOT / "tests/evaluation_results"
ICT = timezone(timedelta(hours=7))


def street_name(data) -> str:
    name = data.get("name")
    if isinstance(name, list):
        return " / ".join(name)
    return name or ""


def build_truth(graph, streets, depth_m, t0):
    entries = {
        (u, v, k): HazardState(depth_m=depth_m, t_report=t0)
        for u, v, k, d in graph.edges(keys=True, data=True)
        if street_name(d) in streets
    }
    return DictOverlay(entries, updated_at=t0), len(entries)


def score(graph, edges, truth, vehicle, t0):
    """Score a fixed route against the ground truth, at departure snapshot t0."""
    cost = ReferenceCost("V3", overlay=truth, snapshot_at=t0)
    unsafe, max_depth, total = 0, 0.0, 0.0
    for u, v, k in edges:
        state = truth.get((u, v, k), t0)
        depth = state.depth_m if state else 0.0
        max_depth = max(max_depth, depth)
        if depth > vehicle.h_safe:
            unsafe += 1
        seconds, _ = cost((u, v, k), graph.edges[u, v, k], t0, vehicle)
        total += seconds
    return unsafe, max_depth, total


def fmt(x):
    return "" if x is None else ("inf" if math.isinf(x) else f"{x:.1f}")


def main(path: str) -> None:
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    t0 = datetime.fromisoformat(spec["depart_at_ict"]).replace(tzinfo=ICT).timestamp()
    graphs = {car: graph_builder.load_graph(p) for car, p in GRAPHS.items()}
    empty = DictOverlay({}, updated_at=t0)
    rows, latencies = [], []
    gt = spec["ground_truth"]
    for depth in gt["depth_variants_m"]:
        for vname in spec["vehicles"]:
            vehicle = Vehicle[vname]
            graph = graphs[vehicle.car_like]
            truth, n_edges = build_truth(graph, set(gt["streets"]), depth, t0)
            for od in spec["od_pairs"]:
                args = (tuple(od["origin"]), tuple(od["destination"]), t0, vehicle)
                before = api.plan_route(*args, graph=graph, overlay=empty, k_alternatives=0)
                after = api.plan_route(*args, graph=graph, overlay=truth, k_alternatives=0)
                latencies += [before.latency_ms, after.latency_ms]
                row = dict(scenario=spec["id"], depth_m=depth, graph="drive" if vehicle.car_like else "motorbike",
                           flooded_edges=n_edges,
                           vehicle=vname, h_safe_m=vehicle.h_safe, od=od["id"])
                for tag, r in (("before", before), ("after", after)):
                    row[f"{tag}_status"] = r.status.value
                    if r.edges:
                        unsafe, maxd, t = score(graph, r.edges, truth, vehicle, t0)
                        row[f"{tag}_unsafe_edges"] = unsafe
                        row[f"{tag}_max_depth_m"] = round(maxd, 2)
                        row[f"{tag}_time_true_s"] = fmt(t)
                        row[f"{tag}_dist_m"] = round(r.distance_m)
                    else:
                        row.update({f"{tag}_unsafe_edges": "", f"{tag}_max_depth_m": "",
                                    f"{tag}_time_true_s": "", f"{tag}_dist_m": ""})
                rows.append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    out_csv = OUT / f"{spec['id']}_results.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    lat = sorted(latencies[2:])  # drop the first (cold) pair
    p95 = lat[max(0, math.ceil(0.95 * len(lat)) - 1)]
    print(f"wrote {out_csv} ({len(rows)} rows)")
    print(f"latency ms: n={len(lat)} p50={statistics.median(lat):.1f} p95={p95:.1f}")
    for r in rows:
        print(r["depth_m"], r["vehicle"], r["od"],
              "| before", r["before_status"], r["before_unsafe_edges"], r["before_time_true_s"],
              "| after", r["after_status"], r["after_unsafe_edges"], r["after_time_true_s"])


if __name__ == "__main__":
    main(sys.argv[1])
