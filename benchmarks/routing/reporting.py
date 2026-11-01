"""Regenerate the concise lecturer report from current CSV evidence, never hand-copy scores."""

import csv
import json
import re
from pathlib import Path

from doc_checks import prose_metrics
from kpis import write

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/routing/evidence"
DOC = OUT.parent


def rows(name):
    return list(csv.DictReader((OUT / name).open()))


def table(name, columns, selected=None):
    records = rows(name) if selected is None else selected
    text = (
        "| "
        + " | ".join(label for _, label in columns)
        + " |\n| "
        + " | ".join("---" for _ in columns)
        + " |\n"
    )
    for row in records:
        values = []
        for key, _ in columns:
            value = str(row[key])
            try:
                number = float(value)
                value = f"{number:.3f}" if number != int(number) else str(int(number))
            except ValueError:
                pass
            values.append(value)
        text += "| " + " | ".join(values) + " |\n"
    return text + f"\nSource: [{name}](evidence/{name}).\n"


def generate():
    k = rows("kpi_metrics.csv")[0]
    p = rows("graph_patterns.csv")[0]
    perf = json.loads((OUT / "performance.json").read_text())
    tdperf = json.loads((OUT / "performance_td.json").read_text())
    cov = json.loads((OUT / "coverage.json").read_text())
    gates = sorted(OUT.glob("*_gate.txt"), key=lambda f: f.stat().st_mtime)
    gate = gates[-1]
    tests = max(map(int, re.findall(r"(\d+) passed", gate.read_text())), default=0)
    quality = [
        dict(metric="offline_tests_passed", value=tests, source=gate.name),
        dict(
            metric="coverage_pct",
            value=cov["totals"]["percent_covered"],
            source="coverage.json",
        ),
    ]
    for name in ("search", "costs", "verify"):
        quality.append(
            dict(
                metric=name + "_coverage_pct",
                value=cov["files"][f"src/smartroute/routing/{name}.py"]["summary"][
                    "percent_covered"
                ],
                source="coverage.json",
            )
        )
    for key in ("pairs", "p50_ms", "p95_ms", "load_s", "peak_rss_mb"):
        quality.append(dict(metric=key, value=perf[key], source="performance.json"))
    for name in ("safety_sweep", "safety_sweep_td"):
        sweep = json.loads((OUT / (name + ".json")).read_text())
        quality.extend(
            dict(metric=name + "_" + key, value=sweep[key], source=name + ".json")
            for key in ("cases", "returned_routes", "violations")
        )
    write("quality_metrics.csv", quality)
    from smartroute.routing.adapters import Integrations
    from smartroute.routing.costs import flood_cost

    signal_delay = Integrations().signal

    write(
        "reference_examples.csv",
        [
            dict(
                example="signal",
                base_s=0,
                depth_m=0,
                clearance_m=0,
                result_s=signal_delay(90, 30, 1.2),
            ),
            dict(
                example="flood",
                base_s=96,
                depth_m=0.30,
                clearance_m=0.50,
                result_s=flood_cost(96, 0.30, 0.50),
            ),
        ],
    )
    write(
        "performance_summary.csv",
        [
            dict(
                mode=mode,
                pairs=value["pairs"],
                p50_ms=value["p50_ms"],
                p95_ms=value["p95_ms"],
                load_s=value["load_s"],
                peak_rss_mib=value["peak_rss_mb"],
            )
            for mode, value in [("V3", perf), ("V3-TD", tdperf)]
        ],
    )
    base = [r for r in rows("rank_stability.csv") if r["truth_regime"] == "T-base"]
    independent = [r for r in rows("rank_stability.csv") if r["model"] == "V3"]
    comparisons = [
        dict(
            fix="F1 area km²",
            round0="30.243 bbox",
            final="20.697 GADM",
            source="boundary_before_after.csv",
            comparability="same geographic validation; OSM footprint remains incomplete",
        ),
        dict(
            fix="F3 truth regimes",
            round0="one shared-assumption regime",
            final="three frozen regimes",
            source="rank_stability.csv",
            comparability="new boundary/access changes OD pool; not causal before/after",
        ),
        dict(
            fix="F4 snap within 50 m",
            round0="not measured",
            final="; ".join(
                f"{r['track']} {float(r['within_50m_pct']):.3f}%"
                for r in rows("graph_coverage.csv")
            ),
            source="graph_coverage.csv",
            comparability="600 common corridor proxies; independent buildings unavailable",
        ),
        dict(
            fix="F5 dynamic I1",
            round0="setup excluded",
            final=rows("dynamic_i1_summary.csv")[0]["p50_ms"]
            + " ms median including setup",
            source="dynamic_i1_summary.csv",
            comparability="new within-run changing-overlay control, 50 pairs",
        ),
        dict(
            fix="F6 mid-trip completion",
            round0="TD absent; not benchmarked",
            final="snapshot "
            + rows("td_summary.csv")[0]["completed"]
            + "/100; TD "
            + rows("td_summary.csv")[1]["completed"]
            + "/100",
            source="td_summary.csv",
            comparability="same 100 current pairs and forecast for both modes",
        ),
    ]
    write("fix_before_after.csv", comparisons)
    old = (DOC / "REPORT_graph_routing.md").read_text()
    score = re.search(r"<!-- KPI START -->.*?<!-- KPI END -->", old, re.S).group(0)
    text = f"""# SmartRoute M2/M8: safety, access and honest evaluation

Nguyễn Thái Bảo · Group 6 · CSC10014 Computational Thinking.
All travel-time and hazard outcomes below are **simulation**. Local latency and OSM counts are measurements of this implementation.

## 1. Executive summary and problem contract

Three results define this delivery:

- V3 safely completes {k["completed"]}/{k["trips"]} T-base trips, versus {round(float(k["v1_safe_completion_rate"]) * int(k["trips"]))}/{k["trips"]} for V1. [Simulation counts](evidence/kpi_metrics.csv).
- Both model-input safety sweeps have zero violations across their 500 cases. [Snapshot](evidence/safety_sweep.json), [TD](evidence/safety_sweep_td.json).
- Measured p95 is {perf["p95_ms"]:.3f} ms for snapshot and {tdperf["p95_ms"]:.3f} ms for TD. Each uses 200 pairs. [Latency](evidence/performance_summary.csv).

{score}

Independent adversarial truth still produces substantial ETA error. Zero encounters in the final sample does not prove real-world safety.
An earlier cohort contained one critical V3 trip; both cohorts remain visible in Section 5.

**Input/output.** `plan_route(origin, destination, depart_at, vehicle, *, cost_model="V3", algorithm="astar", overlay=None, k_alternatives=2, graph=None)`.
Endpoints are OSM IDs or latitude/longitude degrees; departure is epoch seconds.
Output includes keyed edges, geometry, metres, seconds, breakdown, arrival epochs, alternatives and status.
Statuses are `OK`, `DEGRADED_DATA`, `NO_SAFE_ROUTE`, and `INVALID_INPUT`.
[API contract](../../src/smartroute/routing/api.py) preserves the teammate bridges in [INTEGRATION](INTEGRATION.md).

**Boundary.** GADM supplies the former district polygon; the projected buffer preserves local detours and excludes adjacent east-bank districts.
[Boundary before/after](evidence/boundary_before_after.csv) records area and graph size. [Extent](evidence/graph_extent.png) exposes incomplete Thanh Đa road coverage.
The runtime is offline. Non-goals are live ingestion, empirical traffic calibration, legal turn-by-turn navigation, city-wide coverage, and hydrodynamic prediction.

## 2. Four CT pillars: decisions and iterations

### Decomposition

**Hard problem.** Topology, configuration, feeds and request state change at different rates.
**Initial candidates.** A live monolith; cached topology plus mutable overlays; cached topology plus immutable request contexts.
**Decision.** Choose immutable contexts and a separate verifier. Reject the monolith because the runtime must work offline.
Reject shared mutable state because updates could change a search halfway through relaxation.
**Trade-off.** Copying or compiling a context costs time. Cached I1 wins repeated static queries; custom A* avoids full reconstruction for changing contexts.
**Iterations.** The loader history below shows memory pressure and the move to streaming.

{table("loader_before_after.csv", [("iteration", "Loader"), ("load_s", "Load s"), ("peak_rss_mb", "Peak MiB")])}

The historical graph was larger. [Round0 loader evidence](evidence/round0/loader_before_after.csv) isolates the earlier implementation comparison.
Do not attribute every final memory reduction to streaming.
**Next.** Version feed snapshots explicitly and acquire the missing road coverage.

### Pattern Recognition

**Hard problem.** OSM attributes are heterogeneous; nominal road classes hide important access and cost differences.
**Initial candidates.** Use drive-only topology and uniform speeds; retain motorbike alleys with class defaults and explicit quality flags.
**Decision.** Choose the latter. Reject uniform speeds because missing tags cannot justify invented observations.
Reject drive-only coverage when it increases endpoint snapping distances in the declared sample.
**Trade-off.** G-B uses more memory and search time for better local access; the sample remains a corridor proxy.
**Iterations.** Compare G-A and G-B on identical sampled points, rather than only mean ETA.

{table("graph_coverage.csv", [("track", "Graph"), ("within_50m_pct", "Within 50 m %"), ("within_100m_pct", "Within 100 m %"), ("mean_snap_m", "Mean snap m"), ("reachable_pct", "Reachable %"), ("peak_rss_mib", "Peak MiB"), ("p95_ms", "Query p95 ms")])}

| Actual pattern | Design consequence | Evidence |
|---|---|---|
| {p["maxspeed_missing_edges"]}/{p["edges"]} missing maxspeed | Configurable defaults; calibration remains necessary | graph_patterns.csv row 2 |
| {p["service_edges"]} service and {p["residential_edges"]} residential edges | Compare alley-aware topology | highway_distribution.csv |
| {p["signal_nodes"]} signals; {p["pilot_signal_nodes"]} inside polygon, density {float(p["signal_density_per_km2"]):.3f}/km² | Preserve signal nodes and charge incoming edges | graph_patterns.csv row 2 |
| {p["parallel_pairs"]} parallel directed pairs | Keep `(u,v,key)` throughout search and verification | graph_patterns.csv row 2 |
| Directed degree distribution is concentrated at small degrees | Use sparse adjacency and a heap | degree_distribution.csv |
| {p["car_forbidden_edges"]} car-forbidden edges | Apply per-vehicle pruning | graph_patterns.csv row 2 |

Sources: [counts](evidence/graph_patterns.csv), [highway distribution](evidence/highway_distribution.csv), [degrees](evidence/degree_distribution.csv).
![Actual cached OSM patterns](evidence/graph_patterns.png)
**Next.** Replace corridor proxies with independent building or residential-land-use origins.

### Abstraction

**Hard problem.** Travel time is uncertain, while clearance is a non-negotiable feasibility constraint.
**Initial candidates.** A very large finite hazard penalty; hard infinity; detailed lane/turn states instead of junction states.
**Decision.** Choose keyed junction edges and infinity. Reject finite penalties because sufficiently long detours make unsafe shortcuts cheaper.
Defer lane/turn expansion because the current inputs lack complete restrictions.
**Trade-off.** Simpler states preserve explainability but cannot certify legal turn navigation.
**Iterations.** Simulation progresses from distance-only V1 to static-time V2 and hazard-aware V3.

{table("rank_stability.csv", [("model", "Model"), ("safe_completion_rate", "Safe completion fraction"), ("mape_pct", "MAPE %")], base)}

Simulation counterexample: [infinity versus penalty](evidence/infinity_vs_penalty.csv) records the unsafe finite choice and safe infinity choice.
**Next.** Calibrate uncertainty before claiming field ETA or clearance reliability.

Use `G=(V,E,W(t))`: edges are directed OSM keys; length is metres, speed is m/s, depth is metres, and weights are seconds.
V1 minimizes metres while still reporting ETA in seconds.

```text
W_eff = Length/(Speed_base × CF(t)) + d_signal + ΔW_hazard
CF_speed ∈ (0,1]; d_signal = R²/(2C) × CF_signal; C = R + G
R=90, G=30, CF_signal=1.2 -> 40.5 seconds
H < 0.05: W_base
0.05 <= H <= H_safe: W_base × [1 + 2.0(H-0.05)/(H_safe-0.05)]
H > H_safe or H > 0.50 or CLOSED: infinity
H_safe: scooter .20, sedan .25, manual motorbike .30, SUV .50 metres
W_base=96, H=.30, H_safe=.50 -> 202.67 seconds
```

Speed congestion and signal queue multipliers are distinct quantities.
[Worked formula rows](evidence/reference_examples.csv) and [cost tests](../../tests/routing/test_costs.py) check the exact policy.

| Dropped detail | Consequence |
|---|---|
| Lane and turn state | Some legal restrictions cannot be represented |
| Signal coordination | Expected delay misses correlated arrival phases |
| Calibrated elevation | Water estimates cannot inherit DEM certainty |
| Within-edge water evolution | Entry-time safety is not a whole-traversal guarantee |
| Parking and access walks | Road ETA excludes last-metre access time |
| Unknown future feed changes | Verification cannot certify unseen events |

### Algorithm Design

**Hard problem.** Find reproducible safe routes while costs can change before arrival.
**Initial candidates.** Cached NetworkX; callable Dijkstra; geometric A*; compiled snapshots; FIFO forecast envelopes.
**Decision.** Keep A* as the public core. Dijkstra remains the oracle; cached NetworkX remains useful for static batches.
A* expands fewer nodes in the measured workload; Dijkstra avoids reliance on geometric heuristics.
Reject unconditional compilation because each changed context repays its setup cost.
Reject raw non-FIFO decay because one settled label can miss a better later arrival.
**Trade-off.** TD improves forecast completion but costs more time and keeps forbidden edges closed within a request.
**Iterations.** Simulation workload, measured local query latency; static setup is listed separately.

{table("algorithm_summary.csv", [("iteration", "Iteration"), ("p50_ms", "p50 ms"), ("p95_ms", "p95 ms"), ("setup_ms", "Setup ms")])}

Simulation workload with a changed overlay, vehicle and departure each query; setup is included.

{table("dynamic_i1_summary.csv", [("method", "Method"), ("pairs", "Pairs"), ("p50_ms", "p50 ms"), ("p95_ms", "p95 ms")])}

Simulation alternative search: choose bounded penalties over Yen because they yield more accepted diverse routes in this workload.

{table("alternative_summary.csv", [("method", "Alternative method"), ("mean_ms", "Mean ms"), ("mean_diverse", "Mean diverse routes")])}

**Next.** Add an explicit waiting-state algorithm if reopening roads during a request becomes necessary.

## 3. Contracts, flowchart and sequence

The diagram maps each sub-module to its source file, contract and update layer.

```mermaid
{(DOC / "diagrams/flowchart.mmd").read_text()}```

```mermaid
{(DOC / "diagrams/sequence.mmd").read_text()}```

[Rendered flowchart](evidence/flowchart.svg) and [sequence](evidence/sequence.svg) pass offline Mermaid parsing and rendering.

## 4. Search, verification, alternatives and FIFO proof

```text
search(source, target, departure):
  label[source] = 0; push (h(source), 0, source)
  while heap is not empty:
    pop smallest (f, g, node); discard stale or settled entries
    if target: reconstruct keyed predecessor path
    for keyed successor in sorted order:
      w, parts = cost(edge, departure + elapsed[node], vehicle)
      skip infinity before queue insertion
      relax length for V1; seconds otherwise
  reconstruct exact keyed predecessor path or NO_SAFE_ROUTE
verify(candidate):
  independently walk keys; recompute seconds, metres and arrival epochs
  reject missing edges, inconsistent sums, CLOSED or excessive entry depth
alternatives(best):
  at most six penalty searches; keep true elapsed costs unchanged
  verify; accept <70% overlap and ETA <=1.5× best; return at most two
V3-TD(edge, t):
  require immutable step forecast; include exact hourly congestion breakpoints
  on interval i: A(t) = max(t+w_i, max over j<i of (b_(j+1)+w_j))
  return A(t)-t; after the two-hour horizon return infinity
```

The heuristic is great-circle distance divided by maximum graph speed.
Edge lengths dominate endpoint distances; nonnegative delays preserve `h(u) <= w(u,v,t)+h(v)`.
The TD envelope dominates raw duration, so the same lower bound and consistency proof hold.
Within an interval, envelope arrival is the maximum of a constant and a slope-one line.
At each breakpoint, the previous interval's supremum is retained; arrival cannot decrease.
An infinite interval therefore stays infinite until a fresh request.
The guarantee covers the declared step forecast, not arbitrary continuous feeds or hidden bridge changes.

Heap order and successor keys are deterministic. General multigraph complexity is `O(E log E)`, with `O(V+E)` search storage.
Bounded parallel edges give the familiar `O((V+E) log V)` road-graph bound.
With B forecast breakpoints, lazy envelope storage is `O(EB)` and lookup is `O(log B)`.
TD penalty alternatives are deferred because objective penalties and arrival labels need a richer state model.

## 5. Evaluation and hostile interpretation

All travel-time tables in this section are **simulation**.
[Per-trip results](evidence/scenario_trips.csv) cover three scenario families, fifty OD pairs, two vehicles and three truth regimes for each model.
[Scenario summaries](evidence/scenario_summary.csv) separate critical trips, edge encounters, completion and safe completion.
[Worst ten per model](evidence/worst_cases.csv) have coded causes and [category counts](evidence/error_categories.csv).

Truth uses its own frozen YAML, committed before results in `5d0651d`.
Perturbed factors are independently seeded; adversarial speeds are lognormal and depth noise has standard deviation 0.05 m.
T-base copies historical assumptions; independence of code does not make those assumptions calibrated.

{table("rank_stability.csv", [("truth_regime", "Truth"), ("safe_completion_rate", "V3 safe completion"), ("critical_trips", "Critical trips"), ("mape_pct", "MAPE %"), ("rank", "Safety-first rank")], independent)}

Rank orders safe completion first, then critical trips, then MAPE. It is not a universal ranking of travel-time quality.
[Earlier adversarial results](evidence/before_access_fix/rank_stability.csv) contain one critical V3 trip; final sampling contains none.
Restoring car restrictions changed the eligible OD pool. These cohorts cannot establish a causal safety improvement.
The [5 cm margin experiment](evidence/monte_carlo_summary.csv) reduces one corridor's simulated risk while increasing ETA; it is not a universal guarantee.

Simulation with the same forecast on each mode; snapshot verification rejects unsafe candidates instead of returning them.

{table("td_summary.csv", [("model", "Mode"), ("trips", "Trips"), ("completed", "Completed"), ("critical_returned", "Unsafe returned"), ("p95_ms", "p95 ms")])}

The completion difference supports forecast-aware routing for this constructed S2 workload.
[Dynamic-query rows](evidence/dynamic_i1_queries.csv) establish equal costs; [alternative comparison](evidence/alternative_summary.csv) measures penalty search versus Yen.

Original savings and MAPE targets remain unchanged. [Paired-trip analysis](evidence/kpi_analysis.csv) identifies censored cases, unchanged routes and distance increases.
Only safe paired trips receive a savings percentage. Longer safety detours and omitted unsafe baseline trips limit the comparison.
Grid density and congestion amplitude are plausible causes requiring controlled experiments; this data does not isolate them.

[Fix lineage](evidence/fix_before_after.csv) records every requested numeric change, including missing baseline measurements.
[Round0 tables](evidence/round0/scenario_summary.csv), [F2 tables](evidence/F2/scenario_summary.csv), and [pre-access tables](evidence/before_access_fix/scenario_summary.csv) remain unchanged.

## 6. Verification and reproducibility

[Quality metrics](evidence/quality_metrics.csv) and [coverage details](evidence/coverage.json) record the current fresh-environment run.
The overall coverage requirement is 92%; search, costs and verifier each require 95%.
Oracle properties retain 300 examples; TD adds another 300 lower-bound examples.
All 60 golden records remain unchanged. Both safety sweeps retain 500 cases; both performance modes use 200 OD pairs.
[Gate runner](../../benchmarks/routing/quality_gate.py) runs lint, format, typing, offline tests, performance, CLI, benchmarks and scope audit.

Historical `main...HEAD` includes teammate commits that predate this correction run.
The original diff remains in every gate log; the additional baseline audit shows no new out-of-scope changes.
This historical scope discrepancy remains a delivery caveat, not permission to edit teammates' work.

## 7. Limitations, impact and next action

| Limitation | Impact | Concrete next action |
|---|---|---|
| Incomplete Thanh Đa OSM footprint | Missing origins and detours | Refresh both graph tracks after Overpass recovers |
| GADM neighbour mask; no independent river-water extract | River-side validation is administrative | Download OSM main-channel geometry and recheck containment |
| Corridor proxy instead of buildings/land use | Snap coverage is conditional and optimistic | Replace sample with an independent committed residential extract |
| Different historical OD pools | Before/after is not causal | Replay a frozen endpoint/forecast cohort across graph versions |
| Uncalibrated truth and clearance | Simulation cannot establish field safety or MAPE | Collect timestamped trips and depth measurements |
| Sticky infinity and finite TD horizon | Receded roads may remain unavailable | Add explicit waiting states and forecast expiry handling |
| Missing turn, lane and parking states | ETA and legality are incomplete | Import restrictions and expand states before navigation use |
| Entry-only hazard verification | Conditions can change while traversing an edge | Introduce traversal-interval exposure checks |

## 8. Reasoning and delivery

| Reasoning | Concrete use |
|---|---|
| Deductive | Consistency and FIFO proof in Section 4 and temporal.py |
| Inductive | Missing-speed and road-class distributions drive defaults in Section 2 |
| Abductive | Error categories suggest speed/signal mismatch; controlled calibration is the next test |
| Deontic | costs.py assigns infinity to forbidden water or CLOSED, regardless of detour length |
| Probabilistic | truth.py regimes and the seeded margin experiment quantify conditional simulation outcomes |
| Temporal | Arrival-indexed forecast, horizon and verifier checks in temporal.py and verify.py |

[Slides](SLIDES_outline.md), [Vietnamese defense](DEFENSE_QA_vi.md), [integration](INTEGRATION.md), and [correction log](FIX_LOG.md) support handoff.
AI assisted implementation and writing. **Human review pending:** Bảo must personally review the code and rehearse the defense.
"""
    (DOC / "REPORT_graph_routing.md").write_text(text)
    metrics = prose_metrics(text)
    (OUT / "prose_metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    manifest = json.loads((OUT / "benchmark_manifest.json").read_text())
    import hashlib

    manifest["truth_params_sha256"] = hashlib.sha256(
        (ROOT / "benchmarks/routing/truth_params.yaml").read_bytes()
    ).hexdigest()
    (OUT / "benchmark_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Report prose:", metrics, flush=True)


if __name__ == "__main__":
    generate()
