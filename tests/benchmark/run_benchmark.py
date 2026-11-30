"""S1-S3 benchmark: hazard-blind (Before) vs hazard-aware (After) routing.

Before and After both use cost model V3 at the same departure time, so the only
difference is whether the router sees the flood overlay. Both routes are then
scored against the same hand-set ground truth.

Run from the repository root (needs feat/osm-routing):
    python tests/benchmark/run_benchmark.py tests/benchmark/scenarios/S1_binh_quoi_tide.yaml
    python tests/benchmark/run_benchmark.py a.yaml b.yaml c.yaml   # one CSV per scenario

Optional scenario fields (all may be absent; the corresponding columns stay empty):
    signals: [{name, lat, lon, radius_m (default 60), delay_s}]
        Hand-set design delays, NOT derived from a Webster model. A signal counts
        for a route when at least one route node lies within radius_m of it.
        Adds {before,after}_signal_delay_s and {before,after}_eta_with_signal_s.
    pothole: <anything>
        The pothole API is not in this base, so it is not benchmarked; the
        runner only reports pothole_modelled = False.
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

# Graph files: binh_thanh = motorbike graph, binh_thanh_drive = car graph.
# (Bao's README labels them G-B / G-A; those labels are about road filters and are
# unrelated to the report's G-A / G-B 'graph state' tracks, so we avoid them here.)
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
        if depth >= vehicle.h_safe:  # QĐ2: H >= H_safe is unsafe
            unsafe += 1
        seconds, _ = cost((u, v, k), graph.edges[u, v, k], t0, vehicle)
        total += seconds
    return unsafe, max_depth, total


def fmt(x):
    return "" if x is None else ("inf" if math.isinf(x) else f"{x:.1f}")


def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000.0 * math.asin(math.sqrt(a))


def parse_signals(spec):
    """Return a list of validated signal dicts; malformed entries are skipped with a warning."""
    raw = spec.get("signals")
    if not raw:
        return []
    out = []
    for i, s in enumerate(raw):
        try:
            out.append(dict(name=str(s.get("name", f"signal{i + 1}")),
                            lat=float(s["lat"]), lon=float(s["lon"]),
                            radius_m=float(s.get("radius_m", 60)),
                            delay_s=float(s["delay_s"])))
        except (KeyError, TypeError, ValueError, AttributeError):
            print(f"warning: signals[{i}] skipped (needs name, lat, lon, delay_s)")
    return out


def signal_nodes(graph, signals):
    """For each signal, the set of graph nodes within its radius."""
    return [{n for n, d in graph.nodes(data=True)
             if haversine_m(sig["lat"], sig["lon"], d["y"], d["x"]) <= sig["radius_m"]}
            for sig in signals]


def route_signal_delay(edges, signals, near_nodes):
    """Sum delay_s of signals whose radius holds at least one node of the route."""
    nodes = {u for u, _, _ in edges} | {v for _, v, _ in edges}
    return sum(sig["delay_s"] for sig, near in zip(signals, near_nodes) if nodes & near)


def run_scenario(path, graphs):
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    t0 = datetime.fromisoformat(spec["depart_at_ict"]).replace(tzinfo=ICT).timestamp()
    empty = DictOverlay({}, updated_at=t0)
    rows, latencies = [], []
    gt = spec["ground_truth"]
    signals = parse_signals(spec)
    has_pothole_key = "pothole" in spec
    if has_pothole_key:
        print(f"{spec['id']}: pothole not benchmarked (API not in base)")
    near = {}
    if signals:
        for car, g in graphs.items():
            near[car] = signal_nodes(g, signals)
            for sig, nodes in zip(signals, near[car]):
                if not nodes:
                    print(f"warning: signal '{sig['name']}' has no node within {sig['radius_m']:g} m "
                          f"in the {'drive' if car else 'motorbike'} graph")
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
                extra = {}
                for tag, r in (("before", before), ("after", after)):
                    row[f"{tag}_status"] = r.status.value
                    extra[f"{tag}_signal_delay_s"] = ""
                    extra[f"{tag}_eta_with_signal_s"] = ""
                    if r.edges:
                        unsafe, maxd, t = score(graph, r.edges, truth, vehicle, t0)
                        row[f"{tag}_unsafe_edges"] = unsafe
                        row[f"{tag}_max_depth_m"] = round(maxd, 2)
                        row[f"{tag}_time_true_s"] = fmt(t)
                        row[f"{tag}_dist_m"] = round(r.distance_m)
                        if signals:
                            delay = route_signal_delay(r.edges, signals, near[vehicle.car_like])
                            extra[f"{tag}_signal_delay_s"] = fmt(delay)
                            extra[f"{tag}_eta_with_signal_s"] = fmt(t + delay)
                    else:
                        row.update({f"{tag}_unsafe_edges": "", f"{tag}_max_depth_m": "",
                                    f"{tag}_time_true_s": "", f"{tag}_dist_m": ""})
                # New columns go last so the original column order is untouched.
                row["pothole_modelled"] = False if has_pothole_key else ""
                for key in ("before_signal_delay_s", "before_eta_with_signal_s",
                            "after_signal_delay_s", "after_eta_with_signal_s"):
                    row[key] = extra[key]
                rows.append(row)
    if not rows:
        print(f"{spec['id']}: no rows produced (check vehicles / od_pairs / depth_variants_m)")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    out_csv = OUT / f"{spec['id']}_results.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    lat = sorted(latencies[2:])  # drop the first (cold) pair
    print(f"wrote {out_csv} ({len(rows)} rows)")
    if lat:
        p95 = lat[max(0, math.ceil(0.95 * len(lat)) - 1)]
        print(f"latency ms: n={len(lat)} p50={statistics.median(lat):.1f} p95={p95:.1f}")
    else:
        print("latency ms: n/a (too few routes after dropping the cold pair)")
    for r in rows:
        print(r["depth_m"], r["vehicle"], r["od"],
              "| before", r["before_status"], r["before_unsafe_edges"], r["before_time_true_s"],
              "| after", r["after_status"], r["after_unsafe_edges"], r["after_time_true_s"])


def main(paths) -> int:
    graphs = {car: graph_builder.load_graph(p) for car, p in GRAPHS.items()}
    failed = 0
    for path in paths:
        try:
            run_scenario(path, graphs)
        except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as exc:
            failed += 1
            print(f"error: {path}: {type(exc).__name__}: {exc} "
                  "(missing required field? needs id, depart_at_ict, ground_truth, od_pairs, vehicles)")
    return 1 if failed else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: run_benchmark.py scenario.yaml [more.yaml ...]")
    sys.exit(main(sys.argv[1:]))
