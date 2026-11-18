"""Build the two W8 charts directly from tests/evaluation_results/SC{1,2,3}_results.csv.
No numbers are typed by hand. Usage: python3 tests/benchmark/make_charts.py [out_dir]
Prints a plotted-value vs CSV-cell table (markdown) to stdout."""
import csv, math, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "tests" / "evaluation_results"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "figures"
OUT.mkdir(parents=True, exist_ok=True)
BEFORE, AFTER = "#0072B2", "#E69F00"   # Okabe-Ito blue / orange (CVD-safe)
INK, MUTED = "#222222", "#666666"
plt.rcParams.update({"font.size": 13, "axes.edgecolor": MUTED, "axes.spines.top": False,
                     "axes.spines.right": False, "font.family": "DejaVu Sans"})

def load(sc):
    with open(RES / f"{sc}_results.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows):
        r["_line"] = i + 2  # CSV line number (header = 1)
    return rows

def num(s):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None

log = []  # (chart, label, plotted, csv file:line:column, csv cell)

# ---------- Chart 1: unsafe edges ----------
def chart1():
    data = {sc: load(sc) for sc in ("SC2", "SC3")}
    panels = []
    for sc, rows in data.items():
        depths = sorted({float(r["depth_m"]) for r in rows}, reverse=True)  # worst case first
        panels += [(sc, d, [r for r in rows if float(r["depth_m"]) == d]) for d in depths]
    fig, axes = plt.subplots(2, 2, figsize=(16, 11), sharey=True)
    axes = axes.flatten()
    ymax = max(float(r["before_unsafe_edges"]) for _, _, rs in panels for r in rs)
    for ax, (sc, d, rs) in zip(axes, panels):
        w = 0.38
        for i, r in enumerate(rs):
            b = num(r["before_unsafe_edges"]); fname = f"{sc}_results.csv"
            ax.bar(i - w/2 - 0.01, b, w, color=BEFORE, label="Before (shortest route, flood ignored)")
            ax.text(i - w/2 - 0.01, b + 0.25, f"{b:.0f}", ha="center", fontsize=12, color=INK)
            log.append(("1", f"{sc} {d} m {r['vehicle']} Before", b, f"{fname}:{r['_line']}:before_unsafe_edges", r["before_unsafe_edges"]))
            x = i + w/2 + 0.01
            if r["after_status"] == "NO_SAFE_ROUTE":
                # Marker lives in a separate status band BELOW the zero line, so its height is not a count.
                ax.plot([x], [-ymax * 0.12], marker="X", ms=15, color=AFTER, mec=INK, mew=1.2,
                        ls="none", clip_on=False, label="After: NO_SAFE_ROUTE (no route returned; plotted in status band, not a count)")
                ax.text(x, -ymax * 0.20, "NO_SAFE_\nROUTE", ha="center", va="top",
                        fontsize=9, color=INK, fontweight="bold")
                log.append(("1", f"{sc} {d} m {r['vehicle']} After", "marker NO_SAFE_ROUTE", f"{fname}:{r['_line']}:after_status", r["after_status"]))
            else:
                a = num(r["after_unsafe_edges"])
                ax.bar(x, a, w, color=AFTER, label="After (flood-aware plan_route)")
                ax.text(x, a + 0.25, f"{a:.0f}", ha="center", fontsize=12, color=INK)
                log.append(("1", f"{sc} {d} m {r['vehicle']} After", a, f"{fname}:{r['_line']}:after_unsafe_edges", r["after_unsafe_edges"]))
        ax.set_xticks(range(len(rs)))
        ax.set_xticklabels([f"{r['vehicle']}\n(h_safe {r['h_safe_m']} m)" for r in rs], fontsize=10.5)
        ax.set_title(f"{sc} - hand-set depth {d:g} m", fontsize=13, color=INK, loc="left")
        ax.set_ylim(-ymax * 0.42, ymax * 1.3); ax.set_yticks(range(0, int(ymax) + 1, 2))
        ax.axhspan(-ymax * 0.42, 0, color="#f1f1f1", zorder=0); ax.axhline(0, color=MUTED, lw=1.0)
        ax.text(0.01, 0.005, "status band: After result when no route is returned (marker height is not a count)",
                transform=ax.transAxes, fontsize=8.5, color=MUTED, style="italic", va="bottom")
        ax.yaxis.grid(True, color="#dddddd", lw=0.8); ax.set_axisbelow(True)
    axes[0].set_ylabel("Unsafe edges traversed (count)"); axes[2].set_ylabel("Unsafe edges traversed (count)")
    h, l = {}, []
    for ax in axes:
        for hh, ll in zip(*ax.get_legend_handles_labels()):
            h.setdefault(ll, hh)
    fig.legend(h.values(), h.keys(), loc="upper center", ncol=3, frameon=False, fontsize=12, bbox_to_anchor=(0.5, 1.0))
    fig.suptitle("", y=1)
    fig.text(0.01, 0.004, "Unsafe edge = edge deeper than the vehicle's h_safe. Flood depths are hand-set assumptions, not measurements.\n"
             "Worst-case depth variant shown first in each scenario. "
             "X markers sit in the grey status band below zero: marker height is not a count.", fontsize=10, color=MUTED)
    fig.tight_layout(rect=(0, 0.045, 1, 0.95))
    fig.savefig(OUT / "W8_unsafe_edges.png", dpi=200); plt.close(fig)

# ---------- Chart 2: ETA ----------
def chart2():
    sel = []
    for sc in ("SC1", "SC2", "SC3"):
        for r in load(sc):
            if r["before_status"] == "OK" and r["after_status"] == "OK" and all(
                    num(r[c]) is not None for c in ("before_time_true_s", "after_time_true_s",
                                                    "before_eta_with_signal_s", "after_eta_with_signal_s")):
                sel.append((sc, r))
    n = len(sel)
    fig, axes = plt.subplots(1, 2, figsize=(18, 0.62 * n + 3.2), sharey=True)
    specs = [("time_true_s", "True travel time (s)", "before_time_true_s", "after_time_true_s"),
             ("eta_with_signal_s", "ETA with signal delay (s)", "before_eta_with_signal_s", "after_eta_with_signal_s")]
    for ax, (_, title, bc, ac) in zip(axes, specs):
        for i, (sc, r) in enumerate(sel):
            y = n - 1 - i; h = 0.38
            for off, col, c, color in ((+h/2, "Before", bc, BEFORE), (-h/2, "After", ac, AFTER)):
                v = num(r[c]); fname = f"{sc}_results.csv"
                ax.barh(y + off, v, h, color=color, label=col)
                ax.text(v + 6, y + off, f"{v:.1f}", va="center", fontsize=9.5, color=INK)
                log.append(("2", f"{sc} {float(r['depth_m']):g} m {r['vehicle']} {col} {c.split('_',1)[1]}", v, f"{fname}:{r['_line']}:{c}", r[c]))
        ax.set_title(title, fontsize=13, color=INK, loc="left")
        ax.set_xlabel("Seconds (s)"); ax.set_xlim(0, 800)
        ax.xaxis.grid(True, color="#dddddd", lw=0.8); ax.set_axisbelow(True)
    axes[0].set_yticks(range(n))
    axes[0].set_yticklabels([f"{sc} {float(r['depth_m']):g} m | {r['vehicle']}" for sc, r in reversed(sel)], fontsize=10.5)
    h, l = axes[0].get_legend_handles_labels()
    d = dict(zip(l, h))
    fig.legend(d.values(), ["Before (shortest route, flood ignored)" if k == "Before" else "After (flood-aware plan_route)" for k in d],
               loc="upper center", ncol=2, frameon=False, fontsize=12, bbox_to_anchor=(0.5, 1.0))
    fig.text(0.01, 0.005, "Only rows where both Before and After routes exist with finite time are shown (NO_SAFE_ROUTE / inf rows excluded). "
             "Signal delays (SC1/SC2: 45 s, SC3: 40 s) are hand-set design values from the sprint sheet, not Webster-computed; "
             "ETA = true time + delay.", fontsize=9.5, color=MUTED, wrap=True)
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    fig.savefig(OUT / "W8_eta_before_after.png", dpi=200); plt.close(fig)

chart1(); chart2()
print("| chart | bar | plotted | CSV location | CSV cell | match |\n|---|---|---|---|---|---|")
for ch, lab, pv, loc, cell in log:
    ok = (pv == "marker NO_SAFE_ROUTE" and cell == "NO_SAFE_ROUTE") or (not isinstance(pv, str) and abs(pv - float(cell)) < 1e-9)
    print(f"| {ch} | {lab} | {pv} | {loc} | {cell} | {'OK' if ok else 'MISMATCH'} |")
