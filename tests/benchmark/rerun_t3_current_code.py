"""Table 3b: re-run the SmartRoute side of the 30/11/2026 Google Maps comparison on current code.

Google ETAs and trip coordinates are the 30/11 readings in data/gmaps_ground_truth/w10_eta_60_trips.csv;
SmartRoute (sedan, no flood overlay, departure = the 30/11 minute) is recomputed with plan_route.
Run: python tests/benchmark/rerun_t3_current_code.py --src <path to repo whose src/ is evaluated>
Writes tests/evaluation_results/w10/T3b_gmaps_eta_current_code.{csv,md} (per trip + summary).
"""
import argparse, csv, datetime as dt, pathlib, statistics as st, sys

ap = argparse.ArgumentParser()
ap.add_argument("--src", default=".", help="repo root whose src/ is evaluated")
ap.add_argument("--build", default="", help="label, e.g. demo_fix dcc1a22")
a = ap.parse_args()
sys.path.insert(0, str(pathlib.Path(a.src).resolve() / "src"))
from smartroute.routing.api import plan_route  # noqa: E402
from smartroute.routing.types import Vehicle  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
rows = list(csv.DictReader(open(ROOT / "data/gmaps_ground_truth/w10_eta_60_trips.csv", encoding="utf-8-sig")))
out_rows = []
for r in rows:
    ep = dt.datetime.fromisoformat(r["khoi_hanh_smartroute_ict"]).timestamp()
    x = plan_route((float(r["vi_do_di"]), float(r["kinh_do_di"])), (float(r["vi_do_den"]), float(r["kinh_do_den"])), ep, Vehicle.SEDAN)
    g = float(r["google_eta_phut"]); ok = x.status.name == "OK"; sr = x.total_time_s / 60 if ok else None
    out_rows.append(dict(ma_chuyen=r["ma_chuyen"], distance_group=r["nhom_khoang_cach_km"], google_eta_min=g,
        status_30_11_build=r["smartroute_trang_thai"], status_now=x.status.name,
        smartroute_eta_min_now=round(sr, 3) if ok else "", ape_pct_now=round(abs(sr - g) / g * 100, 2) if ok else ""))
out = ROOT / "tests/evaluation_results/w10"
with open(out / "T3b_gmaps_eta_current_code.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out_rows[0])); w.writeheader(); w.writerows(out_rows)

lab = {"under0.5": "< 0.5 km", "0.5-1.5": "0.5-1.5 km", "1.5-3": "1.5-3 km", "3-6": "3-6 km"}
def mape(rs, k): v = [float(x[k]) for x in rs if x[k] != ""]; return (len(v), st.mean(v)) if v else (0, float("nan"))
old = {r["ma_chuyen"]: r for r in rows}
lines = ["| distance group | trips | MAPE % (30/11 build, trips with a route) | MAPE % (current code, all trips) |", "|---|---|---|---|"]
for k, name in lab.items():
    g = [x for x in out_rows if x["distance_group"] == k]
    n_old = [x for x in g if x["status_30_11_build"] == "OK"]
    o = st.mean(float(old[x["ma_chuyen"]]["sai_so_tuyet_doi_phan_tram"]) for x in n_old)
    n, m = mape(g, "ape_pct_now"); lines.append(f"| {name} | {len(g)} | {o:.2f} (n={len(n_old)}) | {m:.2f} (n={n}) |")
n, m = mape(out_rows, "ape_pct_now"); apes = [float(x["ape_pct_now"]) for x in out_rows if x["ape_pct_now"] != ""]
o_all = st.mean(float(r["sai_so_tuyet_doi_phan_tram"]) for r in rows if r["smartroute_trang_thai"] == "OK")
diffs = [float(x["smartroute_eta_min_now"]) - float(x["google_eta_min"]) for x in out_rows if x["smartroute_eta_min_now"] != ""]
lines.append(f"| All | {len(out_rows)} | {o_all:.2f} (n=56) | {m:.2f} (n={n}) |")
lines += ["", f"Current code: {n}/{len(out_rows)} trips return a route (30/11 build: 56/60; NO_SAFE_ROUTE on A1R, R1_2, R2_1, S1_OD1). "
          f"Median APE {st.median(apes):.2f} %, mean (SmartRoute - Google) {st.mean(diffs):+.2f} min, SmartRoute lower on {sum(d < 0 for d in diffs)}/{len(diffs)}.",
          "", f"Build evaluated: {a.build or a.src}. Google ETAs are the 30/11/2026 17:21-17:33 readings (integer minutes, live traffic); only the SmartRoute side is recomputed, "
          "so this measures agreement with Google Maps, not travel-time error, and the traffic state is not re-observed."]
(out / "T3b_gmaps_eta_current_code.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
