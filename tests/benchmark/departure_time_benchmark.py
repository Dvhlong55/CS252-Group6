"""W9: Departure-Time Optimization benchmark (leave later -> shallower water -> shorter / feasible trip).

Method
    The ground-truth flood of a W8 scenario (SC1-SC3 yaml) is reported once, at t0 (peak). We then
    ask the router for the same trip at departures t0 + offset (default 0..180 min). The overlay
    decays each report as depth * exp(-decay_per_min * age) (CONFIG overlay.decay_per_min, the
    project's own decay model) and drops it below the flood threshold or after the TTL.
    The overlay feed is treated as alive at every departure (updated_at = departure), so the
    comparison is not confounded with the DEGRADED_DATA staleness rule.

    For every (scenario, depth, vehicle, OD) and offset we record status, flooded segments on the
    chosen route (depth at departure >= flood threshold), unsafe segments (depth >= vehicle h_safe),
    travel time, and arrival_s = wait + travel. Best departure = the earliest ARRIVAL among the
    offsets whose status is OK and whose route has no unsafe segment.

What this does and does not show
    The effect of waiting comes from the assumed exponential decay, not from measured drainage.
    So the numbers describe how the optimiser behaves under that model, they do not prove that
    real water recedes that fast. Depths are the hand-set values of the W8 scenarios.
    The search itself is a plain loop over offsets (no separate departure-time module is needed).

Run from the repository root (needs feat/osm-routing):
    python tests/benchmark/departure_time_benchmark.py tests/benchmark/scenarios/SC3_deep_babachieu_thanhda.yaml
    python tests/benchmark/departure_time_benchmark.py a.yaml b.yaml --offsets 0 15 30 60 90 120 180
Output: tests/evaluation_results/W9_departure_<scenario>.csv and W9_departure_summary.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_benchmark as rb  # noqa: E402  (W8 helpers: build_truth, score, GRAPHS, ICT)

from smartroute.routing import api, graph_builder  # noqa: E402
from smartroute.routing.config import CONFIG  # noqa: E402
from smartroute.routing.stubs import DictOverlay  # noqa: E402
from smartroute.routing.types import Vehicle  # noqa: E402

DEFAULT_OFFSETS_MIN = (0, 15, 30, 60, 90, 120, 180)
FLOOD_THRESHOLD_M = float(CONFIG["flood"]["threshold_m"])


def flooded_segments(edges, truth, t) -> int:
    """Segments of the route whose decayed depth at time t is at or above the flood threshold."""
    n = 0
    for e in edges:
        st = truth.get(e, t)
        if st is not None and st.depth_m >= FLOOD_THRESHOLD_M:
            n += 1
    return n


def best_departure(rows):
    """Pick the earliest-arrival row that is OK and has no unsafe segment; None if there is none."""
    ok = [r for r in rows if r["status"] == "OK" and r["unsafe_edges"] == 0]
    return min(ok, key=lambda r: r["arrival_s"]) if ok else None


def summarise_group(rows):
    """One summary row for the offsets of one (scenario, depth, vehicle, OD). Pure function."""
    now = next(r for r in rows if r["offset_min"] == 0)
    best = best_departure(rows)
    safe = [r for r in rows if r["status"] == "OK" and r["unsafe_edges"] == 0]
    fast = min(safe, key=lambda r: r["travel_s"]) if safe else None
    s = dict(scenario=now["scenario"], depth_m=now["depth_m"], vehicle=now["vehicle"], od=now["od"],
             now_status=now["status"], now_unsafe_edges=now["unsafe_edges"],
             now_flooded_segments=now["flooded_segments"], now_arrival_s=now["arrival_s"],
             now_travel_s=now["travel_s"],
             min_travel_s=fast["travel_s"] if fast else "",
             min_travel_offset_min=fast["offset_min"] if fast else "")
    if best is None:
        s.update(best_offset_min="", best_arrival_s="", best_flooded_segments="", arrival_change_s="",
                 verdict="no safe departure within the window")
    else:
        change = ""
        if now["status"] == "OK" and now["unsafe_edges"] == 0 and now["arrival_s"] != "":
            change = round(best["arrival_s"] - now["arrival_s"], 1)  # negative = arrive earlier
        verdict = ("leaving now is already best" if best["offset_min"] == 0 else
                   "waiting makes a safe trip possible" if change == "" else
                   "waiting arrives earlier" if change < 0 else "waiting arrives later")
        s.update(best_offset_min=best["offset_min"], best_arrival_s=best["arrival_s"],
                 best_flooded_segments=best["flooded_segments"], arrival_change_s=change, verdict=verdict)
    return s


def run_scenario(path, graphs, offsets_min):
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    t0 = datetime.fromisoformat(spec["depart_at_ict"]).replace(tzinfo=rb.ICT).timestamp()
    detail, summary = [], []
    for depth in spec["ground_truth"]["depth_variants_m"]:
        for vname in spec["vehicles"]:
            vehicle = Vehicle[vname]
            graph = graphs[vehicle.car_like]
            truth, n_edges = rb.build_truth(graph, set(spec["ground_truth"]["streets"]), depth, t0)
            for od in spec["od_pairs"]:
                group = []
                for off in offsets_min:
                    dep = t0 + off * 60
                    feed = DictOverlay(truth.entries, updated_at=dep)  # fresh feed, report still from t0
                    r = api.plan_route(tuple(od["origin"]), tuple(od["destination"]), dep, vehicle,
                                       graph=graph, overlay=feed, k_alternatives=0)
                    row = dict(scenario=spec["id"], depth_m=depth, vehicle=vname, od=od["id"], offset_min=off,
                               status=r.status.value, unsafe_edges="", flooded_segments="", max_depth_m="",
                               travel_s="", arrival_s="")
                    if r.edges:
                        unsafe, maxd, travel = rb.score(graph, r.edges, feed, vehicle, dep)
                        row.update(unsafe_edges=unsafe, max_depth_m=round(maxd, 2),
                                   flooded_segments=flooded_segments(r.edges, feed, dep),
                                   travel_s=round(travel, 1), arrival_s=round(off * 60 + travel, 1))
                    group.append(row)
                detail += group
                summary.append(summarise_group(group))
    return spec["id"], detail, summary


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("scenarios", nargs="+")
    ap.add_argument("--offsets", type=int, nargs="+", default=list(DEFAULT_OFFSETS_MIN),
                    help="minutes after the flood report; must include 0")
    args = ap.parse_args(argv)
    if 0 not in args.offsets:
        print("error: --offsets must include 0 (the leave-now baseline)")
        return 2
    graphs = {car: graph_builder.load_graph(p) for car, p in rb.GRAPHS.items()}
    all_summary = []
    for p in args.scenarios:
        sid, detail, summary = run_scenario(p, graphs, sorted(set(args.offsets)))
        write_csv(rb.OUT / f"W9_departure_{sid}.csv", detail)
        all_summary += summary
        print(f"{sid}: {len(detail)} rows")
    write_csv(rb.OUT / "W9_departure_summary.csv", all_summary)
    print(f"decay_per_min={CONFIG['overlay']['decay_per_min']}  ttl_s={CONFIG['overlay']['ttl_s']}  "
          f"flood_threshold_m={FLOOD_THRESHOLD_M}")
    for s in all_summary:
        print(s["scenario"], s["depth_m"], s["vehicle"], s["od"], "| now:", s["now_status"],
              s["now_flooded_segments"], "flooded |", s["verdict"], "| best +", s["best_offset_min"], "min",
              "| arrival change s:", s["arrival_change_s"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
