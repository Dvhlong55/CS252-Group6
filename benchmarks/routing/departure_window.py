"""QĐ17 evidence: 9-slot departure sweep (delta 15 min, window 120 min) on the FastAPI app.

Same dates, departure times, OD pairs and vehicles as tests/benchmark/
departure_advisor_benchmark.py (Week 10 T4), but in-process through
/api/departure_advisor of the deployed FastAPI app, which now routes every slot
with routing.departures.plan_departures (V3-TD) and recommends the earliest arrival.
Demo hydrology (live=0). Simulation, not field data.

Run:  PYTHONPATH=src python benchmarks/routing/departure_window.py
Out:  tests/evaluation_results/w10/T4b_departure_window.{csv,md}
"""

from __future__ import annotations

import csv
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from fastapi.testclient import TestClient  # noqa: E402

from smartroute.db import Database  # noqa: E402
from smartroute.web import RuntimeResources, WebSettings, create_app  # noqa: E402

OUT = ROOT / "tests/evaluation_results/w10"
DATES = ["2025-11-06", "2025-11-03"]
TIMES = ["16:30", "17:00", "17:30", "18:00"]
ODS = [("hang_xanh", "ftu2"), ("ba_chieu", "thanh_da"), ("ung_van_khiem", "hang_xanh"), ("landmark81", "ftu2")]
VEHICLES = [("SCOOTER_AUTO", 20), ("SUV", 50)]


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    settings = WebSettings(env="production", db_path=tmp / "bench.db", allow_live_network=False,
                           rate_limit_hazards_per_10m=10_000, rate_limit_routes_per_min=10_000)
    client = TestClient(create_app(settings=settings, resources=RuntimeResources(settings, db=Database(tmp / "bench.db"))))
    rows = []
    for date in DATES:
        for clock in TIMES:
            for orig, dest in ODS:
                for tier, h_cm in VEHICLES:
                    started = time.perf_counter()
                    data = client.get("/api/departure_advisor", params={
                        "orig": orig, "dest": dest, "date": date, "time": clock, "tier": tier,
                        "vehicle": tier, "h_safe": str(h_cm), "live": "0",
                    }).json()
                    elapsed_ms = (time.perf_counter() - started) * 1000
                    slots = data["slots"]
                    base = slots[0]
                    best = next((s for s in slots if s.get("is_golden")), None)
                    ok = best is not None and base.get("arrive_at") is not None
                    rows.append({
                        "date": date, "leave_at": clock, "od": f"{orig}->{dest}", "vehicle": tier,
                        "slots": len(slots), "base_status": base["status"],
                        "base_eta_min": base.get("eta_minutes"), "base_n_flood": base.get("n_flood"),
                        "best_time": best["time"] if best else None,
                        "best_eta_min": best["eta_minutes"] if best else None,
                        "best_n_flood": best.get("n_flood") if best else None,
                        "arrival_saved_min": data.get("arrival_saved_min") if ok else None,
                        "eta_saved_min": data.get("eta_saved_min"),
                        "sweep_ms": round(elapsed_ms, 1),
                    })
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "T4b_departure_window.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    def num(key):
        return [r[key] for r in rows if isinstance(r[key], (int, float))]

    eta_saved = num("eta_saved_min")
    arr_saved = num("arrival_saved_min")
    flood_cut = [r["base_n_flood"] - r["best_n_flood"] for r in rows
                 if isinstance(r["base_n_flood"], int) and isinstance(r["best_n_flood"], int)]
    sweep = num("sweep_ms")
    summary = {
        "queries": len(rows),
        "slots_per_query": sorted({r["slots"] for r in rows}),
        "recommend_leave_now_pct": round(100 * sum(r["best_time"] == r["leave_at"] for r in rows) / len(rows), 1),
        "mean_arrival_saved_min": round(statistics.mean(arr_saved), 2) if arr_saved else None,
        "mean_in_vehicle_eta_saved_min": round(statistics.mean(eta_saved), 2) if eta_saved else None,
        "mean_flood_points_avoided": round(statistics.mean(flood_cut), 2) if flood_cut else None,
        "sweep_p50_ms": round(statistics.median(sweep), 1),
        "sweep_p95_ms": round(sorted(sweep)[int(0.95 * (len(sweep) - 1))], 1),
    }
    md = "| metric | value |\n|---|---|\n" + "".join(f"| {k} | {v} |\n" for k, v in summary.items())
    md += (
        "\nSource: benchmarks/routing/departure_window.py, in-process FastAPI /api/departure_advisor, "
        "demo hydrology (live=0), 2 dates x 4 departure times x 4 OD pairs x 2 vehicles. "
        "Recommended slot = earliest arrival t0 + ETA among verified slots (QĐ17). "
        "arrival_saved = arrival(leave now) - arrival(best); sweep_ms covers all 9 plan_route calls "
        "plus hydrology. Simulation, not field data.\n"
    )
    (OUT / "T4b_departure_window.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
