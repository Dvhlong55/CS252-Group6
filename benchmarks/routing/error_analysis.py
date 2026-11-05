"""Per-trip accounting decomposition; no changes to truth draws, costs or route choices."""

from statistics import mean


def category(row):
    if row["closed_encounters"]:
        return "closure"
    if row["critical_encounters"]:
        return "depth_clearance"
    if row["simulated_s"] == "":
        return "no_route"
    labels = {
        "drive": "speed_congestion",
        "signal": "signal_phase",
        "hazard": "flood_drag",
    }
    component = max(labels, key=lambda k: abs(row["error_" + k + "_pct"]))
    return labels[component]


def summarize(records, write):
    rows = []
    for regime in ("T-base", "T-perturbed", "T-adversarial"):
        for model in ("V1", "V2", "V3"):
            cohort = [
                r
                for r in records
                if r["truth_regime"] == regime
                and r["model"] == model
                and r["simulated_s"] != ""
            ]
            row = dict(
                simulation=True,
                truth_regime=regime,
                model=model,
                safe_trips=len(cohort),
                mape_pct=mean(r["mape_pct"] for r in cohort),
            )
            for component in ("drive", "signal", "hazard"):
                row["mean_signed_" + component + "_pct"] = mean(
                    r["error_" + component + "_pct"] for r in cohort
                )
                row["mean_abs_" + component + "_pct"] = mean(
                    abs(r["error_" + component + "_pct"]) for r in cohort
                )
            for r in cohort:
                assert (
                    abs(
                        abs(
                            sum(
                                r["error_" + k + "_pct"]
                                for k in ("drive", "signal", "hazard")
                            )
                        )
                        - r["mape_pct"]
                    )
                    < 1e-7
                )
            rows.append(row)
    write("error_components_summary.csv", rows)
    rows = []
    base = {
        (r["scenario"], r["pair"], r["vehicle"]): r
        for r in records
        if r["truth_regime"] == "T-base" and r["model"] == "V1"
    }
    for scenario in ("S1", "S2", "S3", "All"):
        cohort = [
            r
            for r in records
            if r["truth_regime"] == "T-base"
            and r["model"] == "V3"
            and (scenario == "All" or r["scenario"] == scenario)
        ]
        pairs = [
            (r, base[r["scenario"], r["pair"], r["vehicle"]])
            for r in cohort
            if r["simulated_s"] != ""
            and base[r["scenario"], r["pair"], r["vehicle"]]["simulated_s"] != ""
        ]
        row = dict(
            simulation=True,
            scenario=scenario,
            total_trips=len(cohort),
            paired_safe_n=len(pairs),
            excluded_n=len(cohort) - len(pairs),
        )
        contributions = {k: [] for k in ("drive", "signal", "hazard")}
        totals = []
        for r, b in pairs:
            for key in contributions:
                contributions[key].append(
                    100
                    * (b["truth_" + key + "_s"] - r["truth_" + key + "_s"])
                    / b["simulated_s"]
                )
            total = 100 * (b["simulated_s"] - r["simulated_s"]) / b["simulated_s"]
            assert (
                abs(sum(values[-1] for values in contributions.values()) - total) < 1e-7
            )
            totals.append(total)
        row.update(
            {key + "_saving_pct": mean(values) for key, values in contributions.items()}
        )
        row["total_saving_pct"] = mean(totals)
        rows.append(row)
    write("saving_components.csv", rows)
