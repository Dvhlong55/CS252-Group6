"""Week 10 Table 4: Departure-Time Advisor, measured on the real /api/departure_advisor endpoint.

The script imports server.py from this branch, serves it on a local port in a thread, and queries
the endpoint over HTTP (live=0, so no network is used). For each (date, base time, OD, vehicle) it
records the slot at "leave now" and the slot the advisor marks optimal (is_golden).

Honest-reading notes, written into the output:
  * The advisor sets eta=60.0 min as a PLACEHOLDER when a slot is NO_SAFE_ROUTE and ranks that slot
    last. If "leave now" is NO_SAFE_ROUTE, its time_saved_min compares a real ETA against that
    placeholder, so we report it as 'n/a (placeholder)' and never as minutes saved.
  * door_to_door_delta_min = (wait + best ETA) - base ETA, only when both ETAs are real.
  * Depths come from the demo hydrology model (date/time driven), not from observations.

Run from the repository root:  python tests/benchmark/departure_advisor_benchmark.py
Output: tests/evaluation_results/w10/T4_departure_advisor.csv|md|png
"""

from __future__ import annotations

import csv
import json
import os
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
os.environ.setdefault("HOST", "127.0.0.1")
OUT = ROOT / "tests/evaluation_results/w10"
PORT = 5719

DATES = ["2025-11-06", "2025-11-03"]          # 06/11/2025 = tide-peak day used in W8; 03/11 = comparison day
TIMES = ["16:30", "17:00", "17:30", "18:00"]
ODS = [("hang_xanh", "ftu2"), ("ba_chieu", "thanh_da"), ("ung_van_khiem", "hang_xanh"), ("landmark81", "ftu2")]
VEHICLES = [("SCOOTER_AUTO", "scooter 20 cm"), ("SUV", "SUV 50 cm")]
HORIZON, STEP = 180, 15


def start_server():
    import server
    from http.server import ThreadingHTTPServer

    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), server.SmartRouteHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    time.sleep(1.0)
    return httpd


def query(**p):
    p.update(live="0", horizon_min=str(HORIZON), step_min=str(STEP))
    with urlopen(f"http://127.0.0.1:{PORT}/api/departure_advisor?{urlencode(p)}", timeout=120) as r:
        return json.load(r)


def summarise(date, time_, orig, dest, veh, label, data):
    slots = data["slots"]
    base = slots[0]
    best = next((s for s in slots if s.get("is_golden")), base)
    real = lambda s: s["status"] != "NO_SAFE_ROUTE" and s["eta_minutes"] is not None
    saved = data["time_saved_min"] if (real(base) and real(best)) else "n/a (placeholder)"
    d2d = round(best["offset_min"] + best["eta_minutes"] - base["eta_minutes"], 1) if (real(base) and real(best)) else "n/a"
    return {
        "date": date, "base_time": time_, "od": f"{orig}->{dest}", "vehicle": label,
        "m5_engine": data.get("m5_engine", ""),
        "base_status": base["status"], "base_eta_min": base["eta_minutes"] if real(base) else "n/a",
        "base_max_flood_cm": base["max_flood_cm"], "base_wet_edges": base["m5_wet_edge_count"],
        "best_time": best["time"], "wait_min": best["offset_min"], "best_status": best["status"],
        "best_eta_min": best["eta_minutes"] if real(best) else "n/a",
        "best_max_flood_cm": best["max_flood_cm"], "best_wet_edges": best["m5_wet_edge_count"],
        "reported_time_saved_min": saved, "door_to_door_delta_min": d2d,
    }


def merge():
    """Concatenate T4_part_*.csv (written by chunked runs) into T4_departure_advisor.csv."""
    rows, cols = [], None
    for p in sorted(OUT.glob("T4_part_*.csv")):
        with p.open(encoding="utf-8", newline="") as f:
            rd = csv.DictReader(f)
            cols = cols or rd.fieldnames
            rows += list(rd)
    with (OUT / "T4_departure_advisor.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, restval="")
        w.writeheader()
        w.writerows(rows)
    print("merged", len(rows), "rows")


def main(dates=None, times=None, part=None):
    OUT.mkdir(parents=True, exist_ok=True)
    start_server()
    rows = []
    for date in dates or DATES:
        for t in times or TIMES:
            for orig, dest in ODS:
                for veh, label in VEHICLES:
                    try:
                        data = query(date=date, time=t, orig=orig, dest=dest, veh=veh, tier=veh)
                        rows.append(summarise(date, t, orig, dest, veh, label, data))
                    except Exception as exc:  # keep going, record the failure
                        rows.append({"date": date, "base_time": t, "od": f"{orig}->{dest}", "vehicle": label,
                                     "base_status": f"ERROR {type(exc).__name__}"})
    cols = list(next(r for r in rows if "best_time" in r))
    name = f"T4_part_{part}.csv" if part else "T4_departure_advisor.csv"
    with (OUT / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, restval="")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "queries ->", name)


if __name__ == "__main__":
    # usage: (no args = everything) | --part DATE T1,T2 | --merge   (chunks keep each run short)
    if len(sys.argv) > 1 and sys.argv[1] == "--merge":
        merge()
    elif len(sys.argv) > 3 and sys.argv[1] == "--part":
        main([sys.argv[2]], sys.argv[3].split(","), f"{sys.argv[2]}_{sys.argv[3].replace(',', '-').replace(':', '')}")
    else:
        main()
    os._exit(0)
