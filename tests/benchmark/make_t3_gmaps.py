"""Week 10 Table 3: SmartRoute (sedan, flood depth 0 m) vs Google Maps ETA.

Input : data/gmaps_ground_truth/w10_eta_60_trips.csv  (60 trips, 30/11/2026 17:21-17:33 ICT,
        taken from SmartRoute_Doi_sanh_Google_Maps_Binh_Thanh.pdf attachments)
Output: tests/evaluation_results/w10/T3_gmaps_eta.{csv,md,png}
Run   : python tests/benchmark/make_t3_gmaps.py   (from the repo root)
Google ETA is an integer number of minutes under live traffic, so this measures agreement
with Google Maps, not error against stopwatch travel times.
"""
import pathlib
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "data/gmaps_ground_truth/w10_eta_60_trips.csv"
OUT = ROOT / "tests/evaluation_results/w10"
OUT.mkdir(parents=True, exist_ok=True)

d = pd.read_csv(SRC, encoding="utf-8-sig")
ok = d[d.smartroute_trang_thai == "OK"].copy()
ok["sr_min"] = ok.smartroute_eta_giay / 60.0
ok["ape"] = (ok.sr_min - ok.google_eta_phut).abs() / ok.google_eta_phut * 100.0
na = d[d.smartroute_trang_thai != "OK"]

order = ["under0.5", "0.5-1.5", "1.5-3", "3-6"]
label = {"under0.5": "< 0.5 km", "0.5-1.5": "0.5-1.5 km", "1.5-3": "1.5-3 km", "3-6": "3-6 km"}
rows = []
for k in order:
    s = ok[ok.nhom_khoang_cach_km == k]
    rows.append({"group": label[k], "n_ok": len(s), "mape_pct": round(s.ape.mean(), 2),
                 "median_ape_pct": round(s.ape.median(), 2),
                 "mean_signed_diff_min": round((s.sr_min - s.google_eta_phut).mean(), 2)})
rows.append({"group": "All (OK trips)", "n_ok": len(ok), "mape_pct": round(ok.ape.mean(), 2),
             "median_ape_pct": round(ok.ape.median(), 2),
             "mean_signed_diff_min": round((ok.sr_min - ok.google_eta_phut).mean(), 2)})
t = pd.DataFrame(rows)
t.to_csv(OUT / "T3_gmaps_eta.csv", index=False)

wape = (ok.sr_min - ok.google_eta_phut).abs().sum() / ok.google_eta_phut.sum() * 100.0
shorter = int((ok.sr_min < ok.google_eta_phut).sum())
lines = ["| distance group | trips (OK) | MAPE % | median APE % | mean (SmartRoute - Google) min |",
         "|---|---|---|---|---|"]
for r in rows:
    lines.append(f"| {r['group']} | {r['n_ok']} | {r['mape_pct']:.2f} | {r['median_ape_pct']:.2f} | {r['mean_signed_diff_min']:+.2f} |")
lines += ["",
          f"Trips: {len(d)}; SmartRoute returned a route for {len(ok)}; NO_SAFE_ROUTE for {len(na)} "
          f"({', '.join(na.ma_chuyen)}), excluded from MAPE. SmartRoute ETA lower than Google in {shorter}/{len(ok)} trips; "
          f"weighted APE {wape:.2f} %.",
          "",
          "Source: data/gmaps_ground_truth/w10_eta_60_trips.csv (Google Maps, DRIVE, 'leave now', read 30/11/2026 17:21-17:33 ICT; "
          "SmartRoute sedan, flood depth 0 m, build demo_fix 7dd1a47). Single evening window, one day. Google ETA is rounded to whole minutes "
          "under live traffic: this is agreement with Google Maps, not error against measured travel times, and it is not the simulated-truth MAPE of Table 2."]
(OUT / "T3_gmaps_eta.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

blue, orange = "#0072B2", "#E69F00"
fig, ax = plt.subplots(1, 2, figsize=(11, 4.4), dpi=150)
a = ax[0]
mx = max(ok.google_eta_phut.max(), ok.sr_min.max()) * 1.05
a.plot([0, mx], [0, mx], color="#777777", lw=1, ls="--", label="y = x (perfect agreement)")
a.scatter(ok.google_eta_phut, ok.sr_min, s=22, color=blue, alpha=.85, label=f"trip (n={len(ok)})")
a.set_xlim(0, mx); a.set_ylim(0, mx)
a.set_xlabel("Google Maps ETA (min, live traffic)"); a.set_ylabel("SmartRoute ETA (min)")
a.set_title("ETA per trip: SmartRoute vs Google Maps"); a.legend(frameon=False, fontsize=8)
b = ax[1]
x = range(len(rows) - 1)
b.bar(x, [r["mape_pct"] for r in rows[:-1]], color=blue, width=.6)
for i, r in enumerate(rows[:-1]):
    b.text(i, r["mape_pct"] + .5, f"{r['mape_pct']:.1f}%\n(n={r['n_ok']})", ha="center", fontsize=8)
b.axhline(rows[-1]["mape_pct"], color=orange, lw=1.5, label=f"overall MAPE {rows[-1]['mape_pct']:.2f}%")
b.set_xticks(list(x)); b.set_xticklabels([r["group"] for r in rows[:-1]])
b.set_ylim(0, max(r["mape_pct"] for r in rows) * 1.35)
b.set_ylabel("MAPE vs Google Maps ETA (%)"); b.set_xlabel("Straight-line trip distance")
b.set_title("MAPE by distance group"); b.legend(frameon=False, fontsize=8)
fig.suptitle("Table 3: SmartRoute sedan (0 m flood depth) vs Google Maps, Binh Thanh, 30/11/2026 17:21-17:33 "
             f"({len(na)} NO_SAFE_ROUTE excluded)", fontsize=9)
fig.tight_layout(rect=(0, 0, 1, .94))
fig.savefig(OUT / "T3_gmaps_eta.png")
print(t.to_string(index=False)); print("wape", round(wape, 2), "shorter", shorter)
