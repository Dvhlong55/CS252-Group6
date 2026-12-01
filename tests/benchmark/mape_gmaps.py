"""W9: MAPE between SmartRoute ETA and Google Maps ground truth.

Input : data/gmaps_ground_truth/gmaps_trips.csv  (collected by hand, one row per trip)
        tests/benchmark/place_coords.csv         (place name -> lat/lon, filled by hand)
Output: tests/evaluation_results/W9_mape_rows.csv      (one row per trip)
        tests/evaluation_results/W9_mape_summary.csv   (per time slot / weather group)

Run from the repository root (needs feat/osm-routing):
    python tests/benchmark/mape_gmaps.py
    python tests/benchmark/mape_gmaps.py --csv path/to/trips.csv --coords path/to/coords.csv

What is compared
    SmartRoute: plan_route(...).total_time_s under cost model V3, departing at the date and
    time written in the CSV, with an EMPTY hazard overlay (no live flood feed exists for a past
    trip). Google Maps: gmaps_eta_min as typed by the collector (live traffic included).
    So the dry rows measure the base ETA model; the flood rows mix in effects SmartRoute is not
    given (live traffic, real water depth), and are reported separately and never merged.

Rows that cannot be scored are listed, not guessed: unknown place name, unparsable time, missing
or non-positive ETA, or a router status other than OK. Rows are never dropped silently.

Optional CSV column `mode` (or `vehicle`): "Xe máy" / "Ô tô" or a Vehicle name. Without it the
default vehicle is used (--vehicle, default SCOOTER_AUTO). The shared CSV has no such column yet.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import statistics
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

ICT = timezone(timedelta(hours=7))
OUT = ROOT / "tests/evaluation_results"
DEFAULT_CSV = ROOT / "data/gmaps_ground_truth/gmaps_trips.csv"
DEFAULT_COORDS = ROOT / "tests/benchmark/place_coords.csv"

MODE_ALIASES = {  # normalised text -> Vehicle name
    "xe may": "SCOOTER_AUTO",
    "motorbike": "SCOOTER_AUTO",
    "o to": "SEDAN",
    "car": "SEDAN",
}
SLOTS = ("Sáng", "Trưa", "Chiều")


def norm(text: str) -> str:
    """Lower-case, accent-free, single-spaced key for place and mode lookup."""
    t = unicodedata.normalize("NFD", text or "")
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").replace("đ", "d").replace("Đ", "D")
    return re.sub(r"\s+", " ", t.lower()).strip()


def parse_departure(date: str, time_slot: str):
    """'2026-11-26' + 'Sáng (07:45)' -> epoch seconds in ICT, or None."""
    m = re.search(r"(\d{1,2}):(\d{2})", time_slot or "")
    if not m:
        return None
    try:
        d = datetime.strptime((date or "").strip(), "%Y-%m-%d")
        d = d.replace(hour=int(m.group(1)), minute=int(m.group(2)), tzinfo=ICT)
    except ValueError:
        return None
    return d.timestamp()


def slot_name(time_slot: str) -> str:
    for s in SLOTS:
        if (time_slot or "").strip().startswith(s):
            return s
    return "Khác"


def group_name(weather: str) -> str:
    """Dry vs wet/flood group. The wet group is 'Mưa ...' or 'Triều cường'."""
    w = norm(weather)
    return "dry" if w.startswith("kho") else "wet"


def load_coords(path: Path) -> dict[str, tuple[float, float]]:
    out: dict[str, tuple[float, float]] = {}
    if not path.exists():
        return out
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            try:
                out[norm(r["name"])] = (float(r["lat"]), float(r["lon"]))
            except (KeyError, ValueError, TypeError):
                continue
    return out


def ape(pred_min: float, truth_min: float) -> float:
    """Absolute percentage error in %, truth must be > 0."""
    return abs(pred_min - truth_min) / truth_min * 100.0


def summarise(rows: list[dict]) -> list[dict]:
    """MAPE, signed bias and n per (group, slot) plus an 'all' slot per group. Pure function."""
    out = []
    for grp in ("dry", "wet"):
        for slot in (*SLOTS, "Khác", "all"):
            sel = [r for r in rows if r["status"] == "scored" and r["group"] == grp
                   and (slot == "all" or r["slot"] == slot)]
            if not sel:
                continue
            apes = [r["ape_pct"] for r in sel]
            errs = [(r["smartroute_eta_min"] - r["gmaps_eta_min"]) / r["gmaps_eta_min"] * 100 for r in sel]
            out.append(dict(group=grp, slot=slot, n=len(sel),
                            mape_pct=round(statistics.mean(apes), 1),
                            median_ape_pct=round(statistics.median(apes), 1),
                            bias_pct=round(statistics.mean(errs), 1)))
    return out


def score_rows(trips, coords, default_vehicle, plan=None, graphs=None):
    """Turn raw CSV rows into scored rows. `plan(origin, dest, t, vehicle)` returns
    (status, eta_min) and is injectable so the logic is testable without the graphs."""
    from smartroute.routing.types import Vehicle  # local import: keeps pure helpers import-light

    rows = []
    for t in trips:
        base = dict(id=t.get("id", ""), collector=t.get("collector", ""), date=t.get("date", ""),
                    time_slot=t.get("time_slot", ""), slot=slot_name(t.get("time_slot", "")),
                    group=group_name(t.get("weather", "")), weather=t.get("weather", ""),
                    origin=t.get("origin", ""), destination=t.get("destination", ""),
                    gmaps_eta_min="", smartroute_eta_min="", ape_pct="", vehicle="", status="", reason="")
        try:
            gm = float(str(t.get("gmaps_eta_min", "")).replace(",", "."))
        except ValueError:
            gm = float("nan")
        mode = norm(t.get("mode") or t.get("vehicle") or "")
        vname = MODE_ALIASES.get(mode, (t.get("vehicle") or "").strip().upper() or default_vehicle)
        if vname not in Vehicle.__members__:
            vname = default_vehicle
        base["vehicle"] = vname
        o, d = coords.get(norm(t.get("origin", ""))), coords.get(norm(t.get("destination", "")))
        dep = parse_departure(t.get("date", ""), t.get("time_slot", ""))
        reason = None
        if not (gm > 0 and math.isfinite(gm)):
            reason = "gmaps_eta_min missing or not positive"
        elif o is None or d is None:
            miss = [n for n, c in (("origin", o), ("destination", d)) if c is None]
            reason = "no coordinates for " + " and ".join(miss) + " (add to place_coords.csv)"
        elif dep is None:
            reason = "cannot parse date/time_slot"
        if reason:
            base.update(status="skipped", reason=reason)
            rows.append(base)
            continue
        base["gmaps_eta_min"] = gm
        status, eta_min = plan(o, d, dep, Vehicle[vname], graphs)
        if status != "OK":
            base.update(status="skipped", reason=f"router status {status}")
            rows.append(base)
            continue
        base.update(status="scored", smartroute_eta_min=round(eta_min, 2), ape_pct=round(ape(eta_min, gm), 1))
        rows.append(base)
    return rows


def real_plan(origin, dest, dep, vehicle, graphs):
    from smartroute.routing import api
    from smartroute.routing.stubs import DictOverlay

    graph = graphs[vehicle.car_like]
    r = api.plan_route(origin, dest, dep, vehicle, graph=graph,
                       overlay=DictOverlay({}, updated_at=dep), k_alternatives=0)
    return r.status.value, r.total_time_s / 60.0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    ap.add_argument("--coords", type=Path, default=DEFAULT_COORDS)
    ap.add_argument("--vehicle", default="SCOOTER_AUTO")
    ap.add_argument("--out-dir", type=Path, default=OUT)
    args = ap.parse_args(argv)
    if not args.csv.exists():
        print(f"error: {args.csv} not found (it lives on origin/main: merge main into this branch)")
        return 2
    from smartroute.routing import graph_builder
    from run_benchmark import GRAPHS  # same two graph files as the W8 benchmark

    with args.csv.open(encoding="utf-8-sig", newline="") as f:
        trips = list(csv.DictReader(f))
    coords = load_coords(args.coords)
    graphs = {car: graph_builder.load_graph(p) for car, p in GRAPHS.items()}
    rows = score_rows(trips, coords, args.vehicle, plan=real_plan, graphs=graphs)
    summary = summarise(rows)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / "W9_mape_rows.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])) if rows else None
        if w:
            w.writeheader()
            w.writerows(rows)
    with (args.out_dir / "W9_mape_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["group", "slot", "n", "mape_pct", "median_ape_pct", "bias_pct"])
        w.writeheader()
        w.writerows(summary)

    scored = sum(r["status"] == "scored" for r in rows)
    print(f"{len(rows)} trips read, {scored} scored, {len(rows) - scored} skipped")
    for r in rows:
        if r["status"] == "skipped":
            print(f"  skipped id={r['id']}: {r['reason']}")
    for s in summary:
        print(f"  {s['group']:>3} {s['slot']:<6} n={s['n']:<3} MAPE={s['mape_pct']}%  median={s['median_ape_pct']}%  bias={s['bias_pct']:+}%")
    if scored < 10:
        print("note: fewer than 10 scored trips: treat the MAPE as an illustration, not a result")
    return 0


if __name__ == "__main__":
    sys.exit(main())
