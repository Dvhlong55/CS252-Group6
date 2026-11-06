"""CSV-backed claims. Road KPIs remain simulation diagnostics, never field validation."""

import csv
import json
import re
from pathlib import Path
from statistics import mean

OUT = Path(__file__).resolve().parents[2] / "docs/routing/evidence"


def completion_metrics(rows):
    n = len(rows)
    completed = [r for r in rows if r["simulated_s"] != ""]
    safe = [
        r
        for r in completed
        if not r["critical_encounters"] and not r["closed_encounters"]
    ]
    return dict(
        critical_trips=sum(r["critical_encounters"] > 0 for r in rows),
        critical_edge_encounters=sum(r["critical_encounters"] for r in rows),
        completion_rate=len(completed) / n,
        safe_completion_rate=len(safe) / n,
    )


def write(name, rows):
    with (OUT / name).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def generate():
    rows = list(csv.DictReader((OUT / "scenario_trips.csv").open()))
    # Preserve the baseline-regime KPI series when independent regimes are added.
    rows = [r for r in rows if r.get("truth_regime", "T-base") == "T-base"]
    base = {
        (r["scenario"], r["pair"], r["vehicle"]): r for r in rows if r["model"] == "V1"
    }
    v3 = [r for r in rows if r["model"] == "V3"]
    safe = [r for r in v3 if r["simulated_s"] != ""]
    paired = [
        (r, base[r["scenario"], r["pair"], r["vehicle"]])
        for r in safe
        if base[r["scenario"], r["pair"], r["vehicle"]]["simulated_s"] != ""
    ]
    savings = [
        100
        * (float(b["simulated_s"]) - float(r["simulated_s"]))
        / float(b["simulated_s"])
        for r, b in paired
    ]
    perf = json.loads((OUT / "performance.json").read_text())
    metrics = dict(
        simulation=True,
        trips=len(v3),
        completed=len(safe),
        safe_completion_rate=len(safe) / len(v3),
        v1_safe_completion_rate=sum(r["simulated_s"] != "" for r in base.values())
        / len(base),
        mape_pct=mean(float(r["mape_pct"]) for r in safe),
        critical_trips=sum(int(r["critical_encounters"]) > 0 for r in v3),
        critical_edge_encounters=sum(int(r["critical_encounters"]) for r in v3),
        critical_trip_pct=100
        * sum(int(r["critical_encounters"]) > 0 for r in v3)
        / len(v3),
        saving_pct=mean(savings),
        paired_safe_n=len(paired),
        p95_ms=perf["p95_ms"],
    )
    write("kpi_metrics.csv", [metrics])
    specs = [
        ("ETA MAPE", "≤8%", "mape_pct", 0, 8),
        ("Critical trips", "0%", "critical_trip_pct", 0, 0),
        ("Travel-time saving", "15–25%", "saving_pct", 15, 25),
        ("Engine p95", "≤200 ms", "p95_ms", 0, 200),
    ]
    score = []
    for kpi, target, field, lo, hi in specs:
        measured = metrics[field]
        meets = lo <= measured <= hi
        status = (
            ("MET" if field == "p95_ms" else "NOT MEASURABLE IN SIMULATION")
            if meets
            else "NOT MET"
        )
        score.append(
            dict(
                kpi=kpi,
                target=target,
                measured=measured,
                status=status,
                source="kpi_metrics.csv",
                source_row=2,
                field=field,
                lower=lo,
                upper=hi,
                revised_target="unchanged; field validation pending"
                if field != "p95_ms"
                else "unchanged",
            )
        )
    write("kpi_scorecard.csv", score)
    analysis = []
    for scenario in ("S1", "S2", "S3"):
        group = [(r, b) for r, b in paired if r["scenario"] == scenario]
        cohort = [r for r in v3 if r["scenario"] == scenario]
        analysis.append(
            dict(
                simulation=True,
                scenario=scenario,
                trips=len(cohort),
                paired_safe_n=len(group),
                excluded_from_saving=len(cohort) - len(group),
                same_route_n=sum(
                    r.get("path_hash") == b.get("path_hash") for r, b in group
                ),
                mean_paired_saving_pct=mean(
                    100
                    * (float(b["simulated_s"]) - float(r["simulated_s"]))
                    / float(b["simulated_s"])
                    for r, b in group
                )
                if group
                else "",
                mean_distance_increase_pct=mean(
                    100 * (float(r["distance_m"]) / float(b["distance_m"]) - 1)
                    for r, b in group
                )
                if group
                else "",
            )
        )
    write("kpi_analysis.csv", analysis)
    text = "<!-- KPI START -->\n### KPI scorecard\n\nTravel-time values below are **simulation** (T-base). Latency is a local machine measurement.\n\n"
    text += f"Simulation: V3 safely completes {len(safe)}/{len(v3)} trips; V1 completes {sum(r['simulated_s'] != '' for r in base.values())}/{len(base)}.\n"
    text += "\n| KPI | Original target | Measured | Status | CSV source | Revised target / explanation |\n|---|---|---|---|---|---|\n"
    for r in score:
        text += f"| {r['kpi']} | {r['target']} | {r['measured']:.3f} | {r['status']} | [kpi_metrics.csv row 2, {r['field']}](evidence/kpi_metrics.csv) | {r['revised_target']} |\n"
    text += "\nSavings use paired safe trips only. Unsafe V1 trips have no invented duration.\n"
    text += f"Only {len(paired)}/{len(v3)} trips enter savings; the rest measure availability, not speed improvement.\n"
    text += "[Per-scenario analysis](evidence/kpi_analysis.csv) counts identical routes and distance increases.\nThe data support censoring and longer safety detours; they do not isolate grid density or congestion amplitude as causes.\n<!-- KPI END -->"
    report = OUT.parent / "REPORT_graph_routing.md"
    body = report.read_text()
    if "<!-- KPI START -->" in body:
        body = re.sub(
            r"<!-- KPI START -->.*?<!-- KPI END -->", lambda _: text, body, flags=re.S
        )
    else:
        body = body.replace("## 2.", text + "\n\n## 2.", 1)
    report.write_text(body)


if __name__ == "__main__":
    generate()
