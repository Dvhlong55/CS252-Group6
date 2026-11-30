"""W9 charts from tests/evaluation_results/W9_departure_*.csv (run departure_time_benchmark.py first).

Chart 1: in-vehicle travel time vs departure offset for the stress depths. A cross marks
         NO_SAFE_ROUTE (no safe route exists at that departure).
Output : plan/figures-like folder is not assumed; PNGs go to tests/evaluation_results/figures/.
Usage  : python tests/benchmark/make_charts_w9.py
"""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "tests/evaluation_results"
FIG = RES / "figures"
CASES = [("SC2", "0.32", "SC2: Nguyễn Gia Trí + D5, 0.32 m (stress)"),
         ("SC3", "0.3", "SC3: Bình Quới / Thanh Đa, 0.30 m")]


def load(sid):
    with (RES / f"W9_departure_{sid}.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, len(CASES), figsize=(11, 4), sharey=True)
    markers = {"SCOOTER_AUTO": "o", "SEDAN": "s", "MOTORBIKE_MANUAL": "^", "SUV": "D"}
    for ax, (sid, depth, title) in zip(axes, CASES):
        rows = [r for r in load(sid) if float(r["depth_m"]) == float(depth)]
        for veh, mk in markers.items():
            pts = sorted((int(r["offset_min"]), r["status"], r["travel_s"]) for r in rows if r["vehicle"] == veh)
            xs = [o for o, s, t in pts if s == "OK"]
            ys = [float(t) for o, s, t in pts if s == "OK"]
            line, = ax.plot(xs, ys, marker=mk, label=veh, alpha=0.8)
            for o, s, _ in pts:
                if s != "OK":
                    ax.scatter([o], [0], marker="x", color=line.get_color(), s=60)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("Departure offset after flood report (min)")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("In-vehicle travel time (s)   x = NO_SAFE_ROUTE")
    axes[0].legend(fontsize=8)
    fig.suptitle("Departure-time sweep under the assumed decay model (hand-set depths)", fontsize=11)
    fig.tight_layout()
    out = FIG / "W9_departure_travel_time.png"
    fig.savefig(out, dpi=150)
    print("wrote", out)


if __name__ == "__main__":
    main()
