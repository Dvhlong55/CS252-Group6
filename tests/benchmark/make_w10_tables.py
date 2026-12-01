"""Week 10 Tables 1 and 2 (+ charts) built from the routing evidence CSVs on this branch.

Nothing here is re-simulated: every number is read from docs/routing/evidence/*.csv, the files
written by `python benchmarks/routing/run_benchmarks.py --seed 42`. The evidence is SIMULATION
(seeded synthetic truth regimes), not real trips, and its MAPE is against that simulated truth,
not against Google Maps.

Run from the repository root:
    python tests/benchmark/make_w10_tables.py
Output: tests/evaluation_results/w10/  (T1_*.csv|md|png, T2_*.csv|md|png)
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT / "docs/routing/evidence"
OUT = ROOT / "tests/evaluation_results/w10"
SLA_P95_MS = 50.0  # target stated in the Week 10 assignment


def read(name):
    with (EV / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(name, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def write_md(name, rows, note):
    cols = list(rows[0])
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    lines += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    (OUT / name).write_text("\n".join(lines) + "\n\n" + note + "\n", encoding="utf-8")


def f1(x):
    return round(float(x), 1)


# ---------------------------------------------------------------- Table 1: latency
def table1():
    static = read("algorithm_summary.csv")
    dynamic = read("dynamic_i1_summary.csv")
    exp = {r["iteration"]: r["mean_expanded"] for r in static}
    dij = float(exp["I2 Dijkstra"])
    rows = []
    for r in static:
        e = r["mean_expanded"]
        red = "" if e == "not instrumented" else round((dij - float(e)) / dij * 100, 1)
        rows.append({
            "iteration": r["iteration"], "regime": "static overlay",
            "p50_ms": f1(r["p50_ms"]), "p95_ms": f1(r["p95_ms"]),
            "mean_nodes_expanded": e if e == "not instrumented" else round(float(e)),
            "expanded_reduction_vs_I2_pct": red,
            "p95_under_50ms": "yes" if float(r["p95_ms"]) < SLA_P95_MS else "no",
        })
    for r in dynamic:
        rows.append({
            "iteration": r["method"], "regime": "overlay changes every query (setup included)",
            "p50_ms": f1(r["p50_ms"]), "p95_ms": f1(r["p95_ms"]),
            "mean_nodes_expanded": "not recorded", "expanded_reduction_vs_I2_pct": "",
            "p95_under_50ms": "yes" if float(r["p95_ms"]) < SLA_P95_MS else "no",
        })
    write_csv("T1_latency.csv", rows)
    write_md("T1_latency.md", rows,
             "Source: docs/routing/evidence/algorithm_summary.csv and dynamic_i1_summary.csv (seed 42, simulation workload). "
             "Wall-clock values vary by machine. The 50 ms target is met only in the static-overlay regime; "
             "when the overlay changes on every query the p95 is above 50 ms for every method.")
    s = [r for r in rows if r["regime"] == "static overlay"]
    labels = [r["iteration"] for r in s]
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    x = range(len(s))
    ax[0].bar([i - 0.2 for i in x], [r["p50_ms"] for r in s], 0.4, label="p50")
    ax[0].bar([i + 0.2 for i in x], [r["p95_ms"] for r in s], 0.4, label="p95")
    ax[0].axhline(SLA_P95_MS, color="red", ls="--", lw=1, label="50 ms target")
    ax[0].set_xticks(list(x), labels, rotation=15, fontsize=8)
    ax[0].set_ylabel("Query latency (ms)")
    ax[0].set_title("Latency, static overlay")
    ax[0].legend(fontsize=8)
    ex = [(r["iteration"], r["mean_nodes_expanded"]) for r in s if r["mean_nodes_expanded"] != "not instrumented"]
    ax[1].bar([e[0] for e in ex], [e[1] for e in ex], color="#4c78a8")
    for i, e in enumerate(ex):
        ax[1].text(i, e[1], str(e[1]), ha="center", va="bottom", fontsize=8)
    ax[1].set_ylabel("Mean nodes expanded")
    ax[1].set_title("Search effort (I1 not instrumented)")
    ax[1].tick_params(axis="x", labelsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "T1_latency.png", dpi=150)
    plt.close(fig)
    return rows


# ---------------------------------------------------------------- Table 2: model evolution
def table2():
    summary = read("scenario_summary.csv")
    trips = read("scenario_trips.csv")
    status = Counter((r["scenario"], r["truth_regime"], r["model"], r["status"]) for r in trips)
    rows = []
    for r in summary:
        if r["scenario"] != "S2":
            continue
        key = (r["scenario"], r["truth_regime"], r["model"])
        n = int(r["trips"])
        no_safe = status[(*key, "NO_SAFE_ROUTE")]
        rows.append({
            "truth_regime": r["truth_regime"], "model": r["model"], "trips": n,
            "safe_completion_pct": round(float(r["safe_completion_rate"]) * 100, 1),
            "hydrolock_risk_pct": round(int(r["critical_trips"]) / n * 100, 1),
            "no_safe_route_pct": round(no_safe / n * 100, 1),
            "eta_mape_pct": f1(r["mape_pct"]),
            "mape_paired_n": r["paired_safe_n"],
        })
    write_csv("T2_model_evolution_S2.csv", rows)
    write_md("T2_model_evolution_S2.md", rows,
             "Source: docs/routing/evidence/scenario_summary.csv and scenario_trips.csv (S2, 100 trips per cell, seed 42). "
             "SIMULATION: truth durations are seeded synthetic regimes; MAPE is against that simulated truth, not against Google Maps. "
             "hydrolock_risk_pct = trips whose route contains at least one edge at or above the critical depth. "
             "no_safe_route_pct = trips the router refused (status NO_SAFE_ROUTE). "
             "MAPE is computed on the same paired set of trips for all three models (paired_n), so it is comparable across V1-V3. "
             "Under the adversarial regime (lognormal speeds, quadratic flood drag) V3's MAPE is about twice its T-base value.")
    regimes = ["T-base", "T-perturbed", "T-adversarial"]
    fig, ax = plt.subplots(1, 3, figsize=(12, 4), sharey=False)
    metrics = [("safe_completion_pct", "Safe completion (%)"), ("hydrolock_risk_pct", "Hydrolock-risk trips (%)"),
               ("eta_mape_pct", "ETA MAPE vs simulated truth (%)")]
    for a, (m, title) in zip(ax, metrics):
        for j, reg in enumerate(regimes):
            vals = [next(r[m] for r in rows if r["truth_regime"] == reg and r["model"] == mo) for mo in ("V1", "V2", "V3")]
            a.bar([i + (j - 1) * 0.27 for i in range(3)], vals, 0.27, label=reg)
        a.set_xticks(range(3), ["V1", "V2", "V3"])
        a.set_title(title, fontsize=10)
    ax[0].legend(fontsize=8)
    fig.suptitle("Model evolution, scenario S2 (simulation, seed 42)", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / "T2_model_evolution_S2.png", dpi=150)
    plt.close(fig)
    return rows


# ---------------------------------------------------------------- Table 4: departure advisor
def table4():
    import statistics as st

    src = OUT / "T4_departure_advisor.csv"
    if not src.exists():
        print("T4 skipped: run departure_advisor_benchmark.py first")
        return []
    raw = [r for r in csv.DictReader(src.open(encoding="utf-8"))]
    num = lambda v: float(v) if v not in ("", "n/a", "n/a (placeholder)") else None
    rows = []
    for date in sorted({r["date"] for r in raw}):
        for t in sorted({r["base_time"] for r in raw}):
            g = [r for r in raw if r["date"] == date and r["base_time"] == t]
            if not g:
                continue
            base_eta = [num(r["base_eta_min"]) for r in g if num(r["base_eta_min"]) is not None]
            best_eta = [num(r["best_eta_min"]) for r in g if num(r["best_eta_min"]) is not None]
            wait = [num(r["wait_min"]) for r in g]
            d2d = [num(r["door_to_door_delta_min"]) for r in g if num(r["door_to_door_delta_min"]) is not None]
            sav = [num(r["base_eta_min"]) - num(r["best_eta_min"]) for r in g
                   if num(r["base_eta_min"]) is not None and num(r["best_eta_min"]) is not None]
            st_base = Counter(r["base_status"] for r in g)
            rows.append({
                "date": date, "leave_at": t, "queries": len(g),
                "base_status": ", ".join(f"{k} x{v}" for k, v in sorted(st_base.items())),
                "median_base_max_flood_cm": st.median(num(r["base_max_flood_cm"]) for r in g),
                "median_in_vehicle_eta_now_min": round(st.median(base_eta), 1),
                "median_in_vehicle_eta_at_best_min": round(st.median(best_eta), 1),
                "median_in_vehicle_saving_min": round(st.median(sav), 1),
                "median_wait_min": st.median(wait),
                "median_door_to_door_delta_min": round(st.median(d2d), 1),
                "recommends_leaving_now_pct": round(sum(w == 0 for w in wait) / len(wait) * 100),
                "recommends_window_end_pct": round(sum(w == max(wait) for w in wait) / len(wait) * 100),
            })
    write_csv("T4_departure_advisor_summary.csv", rows)
    write_md("T4_departure_advisor_summary.md", rows,
             "Source: tests/benchmark/departure_advisor_benchmark.py, real /api/departure_advisor on this branch "
             "(4 OD pairs x 2 vehicles per row, horizon 180 min, step 15 min, live=0). "
             "Engine: demo hydrology (date/time model), the M5 forecaster was not active in the measuring environment, "
             "so wet-edge counts are 0 and flood depth is reported as max_flood_cm. "
             "in_vehicle saving = ETA(now) - ETA(best slot); door_to_door_delta = wait + ETA(best) - ETA(now), "
             "so a positive value means the recommended departure arrives LATER than leaving now. "
             "The advisor ranks slots by in-vehicle ETA and does not charge for waiting.")
    fig, ax = plt.subplots(figsize=(9, 4))
    labels = [f"{r['date'][5:]} {r['leave_at']}" for r in rows]
    x = range(len(rows))
    ax.bar([i - 0.2 for i in x], [r["median_in_vehicle_saving_min"] for r in rows], 0.4, label="in-vehicle saving (min)")
    ax.bar([i + 0.2 for i in x], [r["median_door_to_door_delta_min"] for r in rows], 0.4, color="#d62728",
           label="door-to-door delta (min, + = arrive later)")
    ax.set_xticks(list(x), labels, rotation=20, fontsize=8)
    ax.set_ylabel("Minutes (median of 8 queries)")
    ax.set_title("Departure advisor: recommended slot vs leaving now")
    ax.set_ylim(0, max(r["median_door_to_door_delta_min"] for r in rows) * 1.25)
    ax.legend(fontsize=8, loc="upper center", ncol=2)
    fig.tight_layout()
    fig.savefig(OUT / "T4_departure_advisor.png", dpi=150)
    plt.close(fig)
    return rows


if __name__ == "__main__":
    t1, t2 = table1(), table2()
    table4()
    for r in t1:
        print(r)
    for r in t2:
        print(r)
    print("wrote", OUT)
