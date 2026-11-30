# SmartRoute M2/M8: safety, access and honest evaluation

Nguyễn Thái Bảo · Group 6 · CSC10014 Computational Thinking.
All travel-time and hazard outcomes below are **simulation**. Local latency and OSM counts are measurements of this implementation.

## 1. Executive summary and problem contract

Three results define this delivery:

- V3 safely completes 257/300 T-base trips, versus 141/300 for V1. [Simulation counts](evidence/kpi_metrics.csv).
- Both model-input safety sweeps have zero violations across their 500 cases. [Snapshot](evidence/safety_sweep.json), [TD](evidence/safety_sweep_td.json).
- Measured p95 is 51.030 ms for snapshot and 182.914 ms for TD. Each uses 200 pairs. [Latency](evidence/performance_summary.csv).

<!-- KPI START -->
### KPI scorecard

Travel-time values below are **simulation** (T-base). Latency is a local machine measurement.

Simulation: V3 safely completes 257/300 trips; V1 completes 141/300.

| KPI | Original target | Measured | Status | CSV source | Revised target / explanation |
|---|---|---|---|---|---|
| ETA MAPE | ≤8% | 11.935 | NOT MET | [kpi_metrics.csv row 2, mape_pct](evidence/kpi_metrics.csv) | unchanged; field validation pending |
| Critical trips | 0% | 0.000 | NOT MEASURABLE IN SIMULATION | [kpi_metrics.csv row 2, critical_trip_pct](evidence/kpi_metrics.csv) | unchanged; field validation pending |
| Travel-time saving | 15–25% | 6.413 | NOT MET | [kpi_metrics.csv row 2, saving_pct](evidence/kpi_metrics.csv) | unchanged; field validation pending |
| Engine p95 | ≤200 ms | 51.030 | MET | [kpi_metrics.csv row 2, p95_ms](evidence/kpi_metrics.csv) | unchanged |

Savings use paired safe trips only. Unsafe V1 trips have no invented duration.
Only 141/300 trips enter savings; the rest measure availability, not speed improvement.
[Per-scenario analysis](evidence/kpi_analysis.csv) counts identical routes and distance increases.
The data support censoring and longer safety detours; they do not isolate grid density or congestion amplitude as causes.
<!-- KPI END -->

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

| Track | Nodes | Edges | Thanh Đa check nodes | Covered m | Eligible m | Coverage % |
| --- | --- | --- | --- | --- | --- | --- |
| G-A | 3160 | 6979 | 147 | 255249.717 | 266726.604 | 95.697 |
| G-B | 9654 | 21928 | 221 | 452179.117 | 464394.300 | 97.370 |

Source: [road_length_coverage.csv](evidence/road_length_coverage.csv).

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

| Loader | Load s | Peak MiB |
| --- | --- | --- |
| whole XML | 1.246 | 687.812 |
| streaming | 0.789 | 430.781 |

Source: [loader_same_graph.csv](evidence/loader_same_graph.csv).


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

| Graph | Within 50 m % | Within 100 m % | Mean snap m | Reachable % | Peak MiB | Query p95 ms |
| --- | --- | --- | --- | --- | --- | --- |
| G-A | 54.167 | 84.333 | 60.338 | 100 | 308.484 | 11.765 |
| G-B | 96.500 | 100 | 23.944 | 100 | 430.844 | 48.610 |

Source: [graph_coverage.csv](evidence/graph_coverage.csv).


| Actual pattern | Design consequence | Evidence |
|---|---|---|
| 21159/21928 missing maxspeed | Configurable defaults; calibration remains necessary | graph_patterns.csv row 2 |
| 11088 service and 7492 residential edges | Compare alley-aware topology | highway_distribution.csv |
| 127 signals; 90 inside polygon, density 4.348/km² | Preserve signal nodes and charge incoming edges | graph_patterns.csv row 2 |
| 157 parallel directed pairs | Keep `(u,v,key)` throughout search and verification | graph_patterns.csv row 2 |
| Directed degree distribution is concentrated at small degrees | Use sparse adjacency and a heap | degree_distribution.csv |
| 698 car-forbidden edges | Apply per-vehicle pruning | graph_patterns.csv row 2 |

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

| Model | Safe completion fraction | MAPE % |
| --- | --- | --- |
| V3 | 0.857 | 11.935 |
| V2 | 0.543 | 27.962 |
| V1 | 0.470 | 37.452 |

Source: [rank_stability.csv](evidence/rank_stability.csv).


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

| Iteration | p50 ms | p95 ms | Setup ms |
| --- | --- | --- | --- |
| I1 NetworkX static | 4.959 | 10.310 | 98.715 |
| I2 Dijkstra | 32.287 | 78.082 | 0 |
| I3 A* | 25.038 | 53.703 | 0 |
| I4 A* compiled | 22.250 | 46.862 | 98.428 |

Source: [algorithm_summary.csv](evidence/algorithm_summary.csv).


Simulation workload with a changed overlay, vehicle and departure each query; setup is included.

| Method | Pairs | p50 ms | p95 ms |
| --- | --- | --- | --- |
| I1-dynamic | 50 | 166.219 | 179.822 |
| I2 Dijkstra | 50 | 17.957 | 59.106 |
| I3 A* | 50 | 12.615 | 62.097 |
| I4 compiled per query | 50 | 66.812 | 152.171 |

Source: [dynamic_i1_summary.csv](evidence/dynamic_i1_summary.csv).


Simulation alternative search: choose bounded penalties over Yen because they yield more accepted diverse routes in this workload.

| Alternative method | Mean ms | Mean diverse routes |
| --- | --- | --- |
| penalty | 91.359 | 1.950 |
| Yen | 507.529 | 0.150 |

Source: [alternative_summary.csv](evidence/alternative_summary.csv).


**Next.** Add an explicit waiting-state algorithm if reopening roads during a request becomes necessary.

## 3. Contracts, flowchart and sequence

The diagram maps each sub-module to its source file, contract and update layer.

```mermaid
flowchart TD
    subgraph Static["Static rebuild: M2"]
        BND["boundary.py: polygon + provenance"] --> GB["graph_builder.py: keyed MultiDiGraph, metres, m/s"]
        GB --> CACHE["Offline GraphML + checksum"]
    end
    subgraph Slow["Slow configuration"]
        CFG["config.py + types.py: YAML, Vehicle, EdgeId, seconds"]
    end
    subgraph Fast["Fast versioned feeds"]
        AD["adapters.py + stubs.py: get EdgeId, epoch -> HazardState"]
    end
    subgraph Request["Per request: M8"]
        API["api.py + cli.py: endpoints, departure, vehicle"] --> VALID{"Valid input and mode?"}
        VALID -->|No| INVALID["INVALID_INPUT"]
        VALID -->|Yes| MODE{"V3-TD?"}
        MODE -->|Yes| TD["temporal.py: immutable steps + FIFO envelope"]
        MODE -->|No| COST["costs.py: frozen W_eff in seconds"]
        TD --> SEARCH["search.py: deterministic keyed A* or Dijkstra"]
        COST --> SEARCH
        COST -.-> OPT["optimized.py: optional fixed-context compilation"]
        OPT -.-> SEARCH
        SEARCH --> FOUND{"Candidate exists?"}
        FOUND -->|No| NONE["NO_SAFE_ROUTE"]
        FOUND -->|Yes| VERIFY["verify.py: independent arrival-time rewalk"]
        VERIFY --> SAFE{"Safe and consistent?"}
        SAFE -->|No| NONE
        SAFE -->|Yes| SNAP{"Snapshot mode?"}
        SNAP -->|Yes| ALT["alternatives.py: bounded diversity"]
        SNAP -->|No| RESULT
        ALT --> RESULT["RouteResult: OK or DEGRADED_DATA, coords, seconds, metres"]
    end
    CACHE --> API
    CFG --> COST
    CFG --> TD
    AD --> COST
    AD --> TD
    AD --> VERIFY
```

```mermaid
sequenceDiagram
    participant UI as Long / M1
    participant Cache as graph_builder.py / M2
    participant API as api.py / M8
    participant Feed as adapters.py / forecast overlay
    participant Cost as costs.py or temporal.py
    participant Core as search.py / verify.py
    UI->>API: origin, destination, epoch_s, Vehicle
    API->>Cache: load checksum-validated graph once
    API->>API: validate and snap
    alt V3-TD
        API->>Feed: require immutable exact step forecast
        API->>Cost: FIFO envelope plus hourly breakpoints
    else snapshot default
        API->>Feed: freeze get(edge, departure) and staleness
        API->>Cost: bind snapshot W_eff
    end
    API->>Core: search(graph, source, target, cost, departure, vehicle)
    loop deterministic heap relaxation
        Core->>Cost: cost(edge, estimated arrival, vehicle)
        Cost-->>Core: seconds, CostBreakdown or infinity
    end
    Core->>Feed: independent live check at edge arrivals
    Core->>Core: reject inconsistent or unsafe candidate
    opt verified snapshot route
        Core->>Core: search and verify diverse alternatives
    end
    Core-->>API: status, keyed path, geometry, costs
    API-->>UI: RouteResult, GeoJSON and explanation
```

[Rendered flowchart](evidence/flowchart.svg) and [sequence](evidence/sequence.svg) pass offline Mermaid parsing and rendering.

## 4. Search, verification, alternatives and FIFO proof

### Algorithm design: candidates considered and rejected

[Duan, Mao, Mao, Shu and Yin (2025)](https://arxiv.org/abs/2504.17033), “Breaking the Sorting Barrier for Directed Single-Source Shortest Paths,” establishes deterministic `O(m log^(2/3) n)` SSSP.
The theorem assumes directed graphs with nonnegative static real weights in the comparison-addition model.
This is a literature/theoretical consideration only: no implementation or benchmarks of this algorithm exist in this project.
It computes single-source distances to all vertices; our point-to-point searches stop when the target is settled.
At illustrative `n ≈ 16k`, `(log₂ n)^(1/3) ≈ 2.4×` before potentially large constants; this is not a measured speedup.
The illustrative size is not the rebuilt graph count. Our current snapshot p95 is 51.030 ms against 200 ms; [measured CSV](evidence/performance_summary.csv).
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

| Truth | V3 safe completion | Critical trips | MAPE % | Safety-first rank |
| --- | --- | --- | --- | --- |
| T-base | 0.857 | 0 | 11.935 | 1 |
| T-perturbed | 0.857 | 0 | 13.289 | 1 |
| T-adversarial | 0.857 | 0 | 26.761 | 1 |

Source: [rank_stability.csv](evidence/rank_stability.csv).


Rank orders safe completion first, then critical trips, then MAPE. It is not a universal ranking of travel-time quality.
[Earlier adversarial results](evidence/before_access_fix/rank_stability.csv) contain one critical V3 trip; final sampling contains none.
Restoring car restrictions changed the eligible OD pool. These cohorts cannot establish a causal safety improvement.
The [5 cm margin experiment](evidence/monte_carlo_summary.csv) reduces one corridor's simulated risk while increasing ETA; it is not a universal guarantee.

Simulation with the same forecast on each mode; snapshot verification rejects unsafe candidates instead of returning them.

| Mode | Trips | Completed | Unsafe returned | p95 ms |
| --- | --- | --- | --- | --- |
| V3 | 100 | 99 | 0 | 134.361 |
| V3-TD | 100 | 99 | 0 | 158.274 |

Source: [td_summary.csv](evidence/td_summary.csv).


The completion difference supports forecast-aware routing for this constructed S2 workload.
[Dynamic-query rows](evidence/dynamic_i1_queries.csv) establish equal costs; [alternative comparison](evidence/alternative_summary.csv) measures penalty search versus Yen.

Original savings and MAPE targets remain unchanged. [Paired-trip analysis](evidence/kpi_analysis.csv) identifies censoring, unchanged routes and distance increases.
The following **simulation** accounting uses per-trip cost components. This cohort differs from round1; no unchanged-outcome claim is made. [Equivalence evidence](evidence/component_equivalence.json).

| Scenario | Paired safe | Excluded | Driving saving pp | Signal saving pp | Flood saving pp | Total saving % |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | 96 | 4 | 2.147 | 5.745 | 0 | 7.892 |
| S2 | 30 | 70 | 1.258 | 1.088 | 0.594 | 2.941 |
| S3 | 15 | 85 | -0.896 | 4.044 | 0.743 | 3.892 |
| All | 141 | 159 | 1.634 | 4.574 | 0.205 | 6.413 |

Source: [saving_components.csv](evidence/saving_components.csv).


Component savings sum to total savings, with each percentage using that pair's V1 truth duration.
This quantifies the observed saving shortfall without attributing it to untested grid-density or congestion-amplitude hypotheses.
Unsafe baseline trips have no invented travel times; their exclusion is explicit.

| Truth | V3 MAPE % | Signed driving error pp | Absolute driving error pp | Absolute signal error pp | Absolute flood error pp |
| --- | --- | --- | --- | --- | --- |
| T-base | 11.935 | -9.267 | 9.267 | 4.952 | 0.080 |
| T-perturbed | 13.289 | -10.567 | 10.567 | 4.923 | 0.116 |
| T-adversarial | 26.761 | -17.895 | 18.986 | 4.003 | 6.720 |

Source: [error_components_summary.csv](evidence/error_components_summary.csv).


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
