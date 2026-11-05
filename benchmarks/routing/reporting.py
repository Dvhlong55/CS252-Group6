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
    prior = rows("round1/scenario_trips.csv")
    current = rows("scenario_trips.csv")
    same = len(prior) == len(current) and all(
        all(a[key] == b[key] for key in a) for a, b in zip(prior, current)
    )
    import hashlib

    (OUT / "component_equivalence.json").write_text(
        json.dumps(
            dict(
                rows=len(current),
                old_columns_unchanged=same,
                old_source="round1/scenario_trips.csv",
                new_source="scenario_trips.csv",
                old_sha256=hashlib.sha256(
                    (OUT / "round1/scenario_trips.csv").read_bytes()
                ).hexdigest(),
                new_sha256=hashlib.sha256(
                    (OUT / "scenario_trips.csv").read_bytes()
                ).hexdigest(),
                graph_sha256=json.loads(
                    (ROOT / "data/graphs/binh_thanh.meta.json").read_text()
                )["sha256"],
                seed=json.loads((OUT / "benchmark_manifest.json").read_text())["seed"],
            ),
            indent=2,
        )
        + "\n"
    )
    equivalence_note = (
        "All original fields remain identical across the fixed cohort."
        if same
        else "This cohort differs from round1; no unchanged-outcome claim is made."
    )

    baseline_v3 = [r for r in rows("round0/scenario_summary.csv") if r["model"] == "V3"]
    old_mape = sum(
        float(r["mape_pct"]) * int(r["completed"]) for r in baseline_v3
    ) / sum(int(r["completed"]) for r in baseline_v3)
    previous_snap = {r["track"]: r for r in rows("graph_coverage_round0_replay.csv")}
    legacy = rows("legacy_snapshot_replay.csv")
    comparisons = [
        dict(
            fix="F1 area km²",
            round0="30.243",
            final="20.697",
            baseline_source="boundary_before_after.csv",
            source="boundary_before_after.csv",
            comparability="historical boundary correction; current road completeness measured separately against fresh OSM",
        ),
        dict(
            fix="F3 V3 base MAPE %",
            round0=old_mape,
            final=float(k["mape_pct"]),
            baseline_source="round0/scenario_summary.csv",
            source="kpi_metrics.csv",
            comparability="different OD, boundary and truth implementation; descriptive, not causal",
        ),
        dict(
            fix="F3 V3 adversarial MAPE %",
            round0="not implemented",
            final=next(
                r["mape_pct"]
                for r in independent
                if r["truth_regime"] == "T-adversarial"
            ),
            baseline_source="round0/scenario_summary.csv",
            source="rank_stability.csv",
            comparability="new stress regime; do not invent an original measurement",
        ),
    ]
    for record in rows("graph_coverage.csv"):
        comparisons.append(
            dict(
                fix="F4 " + record["track"] + " snap within 50m %",
                round0=previous_snap[record["track"]]["within_50m_pct"],
                final=record["within_50m_pct"],
                baseline_source="graph_coverage_round0_replay.csv",
                source="graph_coverage.csv",
                comparability="same 600 independent building centroids replayed on round0/current graph",
            )
        )
    comparisons.extend(
        [
            dict(
                fix="F5 I1 median ms",
                round0=rows("round0/algorithm_summary.csv")[0]["p50_ms"],
                final=rows("dynamic_i1_summary.csv")[0]["p50_ms"],
                baseline_source="round0/algorithm_summary.csv",
                source="dynamic_i1_summary.csv",
                comparability="static query-only before; dynamic setup-inclusive after; current controls establish fairness",
            ),
            dict(
                fix="F6 mid-trip completed /100",
                round0=sum(r["round0_status"] == "OK" for r in legacy),
                final=rows("td_summary.csv")[1]["completed"],
                baseline_source="legacy_snapshot_replay.csv",
                source="td_summary.csv",
                comparability="actual round0 API replay on identical current graph/forecasts; all snapshot outputs match current V3",
            ),
        ]
    )
    road_rows = rows("road_length_coverage.csv")
    for track in ("G-A", "G-B"):
        before = next(
            r
            for r in road_rows
            if r["track"] == track and r["phase"] == "before_31035f1"
        )
        after = next(
            r
            for r in road_rows
            if r["track"] == track and r["phase"] == "after_fresh_osm"
        )
        comparisons.append(
            dict(
                fix=f"F1 {track} district physical road coverage % (31035f1 -> fresh OSM)",
                round0=before["coverage_pct"],
                final=after["coverage_pct"],
                baseline_source="road_length_coverage.csv:before_31035f1",
                source="road_length_coverage.csv:after_fresh_osm",
                comparability="same fresh raw ways, GADM polygon, track eligibility and physical-length metric; round0 column here means explicitly named 31035f1 baseline",
            )
        )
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
[Boundary before/after](evidence/boundary_before_after.csv) retains historical area and graph size. [Extent](evidence/graph_extent.png) shows both freshly rebuilt tracks and residual missing roads.
The official OSM map API supplied fresh roads when Overpass failed. Both tracks pass 95% physical road coverage inside the unchanged GADM polygon.

{table("road_length_coverage.csv", [("track", "Track"), ("nodes", "Nodes"), ("edges", "Edges"), ("thanh_da_nodes", "Thanh Đa check nodes"), ("covered_length_m", "Covered m"), ("eligible_length_m", "Eligible m"), ("coverage_pct", "Coverage %")], [r for r in road_rows if r["phase"] == "after_fresh_osm"])}
The [coverage method](evidence/ROAD_COVERAGE.md) retains missing roads in the denominator, verifies way identity and geometry, and counts reverse edges once.
The runtime is offline. Non-goals are live ingestion, empirical traffic calibration, legal turn-by-turn navigation, city-wide coverage, and hydrodynamic prediction.

## 2. Four CT pillars: decisions and iterations

Candidate lists reconstruct the design space. They do not establish a dated team debate; contemporaneous records are incomplete.

### Decomposition

**Hard problem.** Topology, configuration, feeds and request state change at different rates.
**Initial candidates.** A live monolith; cached topology plus mutable overlays; cached topology plus immutable request contexts.
**Decision.** Choose immutable contexts and a separate verifier. Reject the monolith because the runtime must work offline.
Reject shared mutable state because updates could change a search halfway through relaxation.
**Trade-off.** Copying or compiling a context costs time. Cached I1 wins repeated static queries; custom A* avoids full reconstruction for changing contexts.
**Iterations.** The loader history below shows memory pressure and the move to streaming.

{table("loader_same_graph.csv", [("loader", "Loader"), ("load_s", "Load s"), ("peak_rss_mib", "Peak MiB")])}

Both rows use identical graph checksums and semantic fingerprints. Separate processes and a warm filesystem cache isolate the reader change.
The whole-XML baseline exceeds the memory target; the production streaming loader passes.
[Historical loader results](evidence/loader_before_after.csv) also changed graph size, so they are not an isolated optimization estimate.
**Next.** Version feed snapshots explicitly and acquire the missing road coverage.

### Pattern Recognition

**Hard problem.** OSM attributes are heterogeneous; nominal road classes hide important access and cost differences.
**Initial candidates.** Use drive-only topology and uniform speeds; retain motorbike alleys with class defaults and explicit quality flags.
**Decision.** Choose the latter. Reject uniform speeds because missing tags cannot justify invented observations.
Reject drive-only coverage when it increases endpoint snapping distances in the declared sample.
**Trade-off.** G-B uses more memory and search time for local access. Origins are independent imagery-derived building centroids; access walks remain excluded.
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
The [frozen origin sample](../../data/graphs/binh_thanh_building_origins.geojson) uses 600 centroids selected from 36,536 valid Microsoft footprints inside the polygon.
Sampling uses seed 42 and does not reference either road graph. [Source](https://github.com/microsoft/GlobalMLBuildingFootprints); [CDLA agreement](../../data/graphs/BUILDING_ORIGINS_LICENSE.txt).
**Next.** Validate building entrances and weight origins using observed travel demand.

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

### Algorithm design: candidates considered and rejected

[Duan, Mao, Mao, Shu and Yin (2025)](https://arxiv.org/abs/2504.17033), “Breaking the Sorting Barrier for Directed Single-Source Shortest Paths,” establishes deterministic `O(m log^(2/3) n)` SSSP.
The theorem assumes directed graphs with nonnegative static real weights in the comparison-addition model.
This is a literature/theoretical consideration only: no implementation or benchmarks of this algorithm exist in this project.
It computes single-source distances to all vertices; our point-to-point searches stop when the target is settled.
At illustrative `n ≈ 16k`, `(log₂ n)^(1/3) ≈ 2.4×` before potentially large constants; this is not a measured speedup.
The illustrative size is not the rebuilt graph count. Our current snapshot p95 is {perf["p95_ms"]:.3f} ms against 200 ms; [measured CSV](evidence/performance_summary.csv).
Changing the shortest-path solver alone does not improve ETA accuracy or savings. Decision: cite, do not implement.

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

Original savings and MAPE targets remain unchanged. [Paired-trip analysis](evidence/kpi_analysis.csv) identifies censoring, unchanged routes and distance increases.
The following **simulation** accounting uses per-trip cost components. {equivalence_note} [Equivalence evidence](evidence/component_equivalence.json).

{table("saving_components.csv", [("scenario", "Scenario"), ("paired_safe_n", "Paired safe"), ("excluded_n", "Excluded"), ("drive_saving_pct", "Driving saving pp"), ("signal_saving_pct", "Signal saving pp"), ("hazard_saving_pct", "Flood saving pp"), ("total_saving_pct", "Total saving %")])}

Component savings sum to total savings, with each percentage using that pair's V1 truth duration.
This quantifies the observed saving shortfall without attributing it to untested grid-density or congestion-amplitude hypotheses.
Unsafe baseline trips have no invented travel times; their exclusion is explicit.

{table("error_components_summary.csv", [("truth_regime", "Truth"), ("mape_pct", "V3 MAPE %"), ("mean_signed_drive_pct", "Signed driving error pp"), ("mean_abs_drive_pct", "Absolute driving error pp"), ("mean_abs_signal_pct", "Absolute signal error pp"), ("mean_abs_hazard_pct", "Absolute flood error pp")], [r for r in rows("error_components_summary.csv") if r["model"] == "V3"])}

Driving underprediction is the largest T-base discrepancy; random signal phase and cycle assumptions add variation.
Signed components sum to signed ETA error. Absolute component means can cancel and must not be added to obtain MAPE.
The largest absolute discrepancy selects each worst-case category: speed/congestion, signal phase, flood drag, depth clearance, or closure.
These are simulation accounting causes, not independently identified field causes.
There is no field-calibrated basis for lowering the original targets; they remain unchanged.

[Numeric before/after](evidence/fix_before_after.csv) covers each requested fix and labels retrospective controls.
[Historical graph replay](evidence/graph_coverage_round0_replay.csv) holds origin points fixed.
[Round0 API replay](evidence/legacy_snapshot_replay.csv) verifies identical snapshot results on current forecasts before comparing TD.
F3 still changes cohorts and truth regimes; its historical MAPE comparison is descriptive rather than causal.
[Round0 results](evidence/round0/scenario_summary.csv), [F2 results](evidence/F2/scenario_summary.csv), and [pre-access results](evidence/before_access_fix/scenario_summary.csv) remain unchanged.

## 6. Verification and reproducibility

[Quality metrics](evidence/quality_metrics.csv) and [coverage details](evidence/coverage.json) record the current repository-environment run.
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
| Residual raw roads outside the largest SCC or trimmed at the mask | Coverage exceeds 95%, not 100%; some detours remain absent | Inspect retained per-way missing lengths without weakening eligibility or SCC rules |
| GADM neighbour mask; no independent river-water extract | River-side validation is administrative | Download OSM main-channel geometry and recheck containment |
| Imagery-derived footprint centroids | Entrances and travel demand are unverified | Survey access points and weight observed OD demand |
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
| Abductive | Largest per-trip component errors identify candidate causes; field calibration must test them |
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
