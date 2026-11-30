# Routing decisions

- 2026-11-01 T0: No demo branch exists. Branch feat/osm-routing starts at remote
  main e7f3aa6 without updating local main. Never merge or push main. At shipping,
  if demo remains absent, supply PR_BODY.md rather than silently target main.
- T0: Add src/smartroute/routing, preserving the repository's src layout and all
  teammate-owned files. Interfaces absent at reconnaissance use reference adapters.
- T0: Use Python 3.11 (system python3 is 3.9, below requirement), setuptools editable
  installation and additive routing-only tooling configuration.
- T0: Metrics and determinism need distinct contracts: wall-clock latency cannot
  be byte-identical. Deterministic to_dict excludes observed latency by default;
  opt-in telemetry includes it. Routing decisions never depend on elapsed time.
- T0: V1 optimizes metres, but ETA and arrival clocks must remain seconds. Keep
  search objective separate from elapsed travel time; report both with units.
- T0: Raw exponential flood decay, TTL expiry and hourly congestion drops can
  violate FIFO. Never claim otherwise. Core supports FIFO TD costs; public V3
  uses an explicitly labelled, immutable request snapshot for reference feeds.
  Recheck live hazards at actual arrival during verification. Document snapshot
  optimality, sample FIFO in tests/debug, reject unsafe results. Arbitrary
  non-FIFO external models must be snapshotted or rejected, never silently used.
- T0: AI cannot attest that Bảo has reviewed or understood generated code. The AI
  declaration will record executed checks and leave human review as pending.

- T4: Three typing iterations exposed the same root cause: NetworkX stubs expose
  generic Hashable keys, while the OSM contract requires integer keys. Changed
  approach to one explicit typed boundary cast of multiedge mappings, retaining
  full package checking instead of suppressing mypy errors.

- T2: Three diagnostic shell probes failed before making HTTP requests because a
  generated Python except clause contained a literal backslash-n. Replaced that
  clause with a one-line handler; these syntax failures are not evidence that
  any OSM endpoint is unavailable.

- T2 real build: method=fallback_bbox; unbuffered area 30.243 km²; centroid [10.809999999999999, 106.71]; query bounds [106.68134201965421, 10.781383865840244, 106.73865788104959, 10.838616122184504]; buffer 400 m. G-B has 15893 nodes/35813 edges. 33732 edges lack maxspeed. Raw GraphML >25 MB; commit gzip (2503144 bytes). Preserve highway-tagged nodes during simplification to retain signals. Fixture centered on nearest mapped signal near Hàng Xanh. See graph_extent.png for visual inspection.

- T6: Penalties change search priority/objective only; physical arrival clocks and
  verified ETAs use unpenalized seconds. This avoids falsely delaying flood
  evaluation while exploring alternatives. Every accepted alternative is re-walked.

- T8: Initial measured p50/p95 39.01/95.52 ms and load 1.83 s passed; peak RSS
  716.11 MiB failed. Generic GraphML parsing materializes the entire XML tree
  alongside the graph. Use typed streaming ElementTree cache deserialization;
  retain checksum/schema validation and graph semantics. Initial timing/RSS
  measurements are retained in performance_initial.json.
- T8: The first golden test incorrectly assumed every G-B pair was SUV-reachable.
  Select ten seeded cross-vehicle regression pairs from the car-accessible SCC;
  retain separate no-route/access tests. This corrects fixture selection rather
  than changing route results or relaxing the safety invariant.
- T8 streaming-loader recheck: 296.31 MiB peak RSS, p50 43.96 ms, p95 114.18 ms,
  load 1.51 s. One intervening run had transient wall-clock outliers (p95 439 ms),
  so performance is a measured laptop observation, not a hard real-time guarantee.
  The gate remains unchanged and is rerun in an isolated child process.

- T8 profiling identified avoidable hot-loop allocations and evaluation of edges
  into already-settled nodes. Reuse a frozen forbidden-cost tuple and skip those
  evaluations outside debug mode; the FIFO label-setting proof already excludes
  improvements to settled nodes. Keep consistency checks enabled in debug.

- T9: Simulated truth uses per-edge seeded uniform signal arrival and congestion
  noise, shared across competing model paths. Unsafe trips are censored; compare
  paired safe time savings, not unpaired completed-trip averages. Baseline search
  candidates are deliberately unverified in the simulation, never public routes.
- T9: Two full harness runs with seed 42 produced byte-identical scenario_trips.csv.
  Timings are intentionally not claimed byte-identical. The 1,000-draw exploratory
  depth experiment uses Gaussian mean 0.16 m, sigma 0.06 m and a +0.05 m margin;
  results are sensitivity analysis, not calibrated real-world risk probabilities.
- T9: I1 static NetworkX is faster than our explainable Python search; I3 reduces
  expansions, and I4 reduces repeated-query cost evaluation after explicit setup.
  G-B is selected for alley coverage, not a claim that every route is faster.

- T10: Mermaid flowchart and sequence sources rendered successfully with Mermaid
  CLI and local Chrome; SVG evidence committed and PNG renders visually checked.
  Appended only the explicitly requested new entry to the existing shared AI
  declaration. Prior W4 attestations remain unchanged; new human review is pending.

- T11 hostile review reproduced nine failing adversarial cases before fixes:
  nonfinite route timestamps, empty geometry, negative/NaN/infinite signal output,
  negative hazard depth silently expiring, an installed bridge missing its export,
  per-vehicle cached speed exceeding v_max, and merged access/width tag lists.
  Corrected fail-closed validation and conservative tag aggregation. Reprocessing
  changed 45 G-B car_ok flags and 2 fixture flags; G-A was unaffected. Existing
  sixty golden records passed unchanged (no regeneration). Fixture provenance was
  refreshed from the corrected full graph. Formula policy constants now come from
  YAML; hazard subtraction groups drive+signal to avoid negative roundoff.
- T11 audit is a fresh-read adversarial pass by the same agent, not a claim of
  independent human/peer review. A fresh Python 3.11 virtualenv was created outside
  the repo and installed only from requirements.txt plus the editable package.
- T11 final diff hygiene found Python csv's default CRLF being reported by git as
  trailing whitespace. Normalize benchmark CSV output to LF without altering any
  parsed values, then rerun the gate. The earlier fix commit is retained to keep
  the review history visible.

- T11 sequencing: the requested final checklist includes the T12 push/PR result,
  which cannot precede shipping. Complete the technical audit first and explicitly
  defer that single release proof to T12, then finalize the same audit file after
  remote verification. Do not label an unperformed push or nonexistent PR as done.

- T12: Push succeeded and remote feature SHA matched. The requested demo PR was
  attempted and rejected because demo is absent. Follow the explicitly permitted
  PR_BODY.md fallback; do not create a shared integration branch or target main.
  The team must supply demo before a PR can be opened; no merge was performed.

## F1: authoritative boundary, bounded cache reconstruction
GADM 4.1 VNM.25.3_1 passes strict 18–23 km² and 1.5 km centroid bounds.
The acquisition buffer is 400 m in projected metres; GADM Quận2 and ThủĐức
polygons remove the opposite bank. The road cache is incomplete in Thanh Đa
because all tested Overpass routes failed. This is disclosed in graph metadata,
not relabelled as full coverage. Fixture and all 60 golden records are unchanged.
See evidence/F1_gate.txt and evidence/boundary_before_after.csv.

## Cached OSM reconstruction must preserve the same access tags
F1's initial manual cache reconstruction omitted motorcar because OSMnx's default
useful_tags_way lacks it. A 670-edge audit exposed the error. Use the builder's
--from-osm-response CLI, which shares tag retention and preprocessing with live
acquisition. Rebuilt outputs and benchmark differences are intentional correctness
changes, not truth tuning. Before-access-fix evidence remains archived.

## F4 independent building origins — frozen before access results
Overpass building queries remained unavailable. The official Microsoft Global
ML Building Footprints catalog provides an independent imagery-derived source.
The 2026-08-13 Vietnam tile132230111 contains36536 valid centroids inside the
GADM polygon. A seeded reservoir chooses600 (seed42, unchanged sampling count),
then shuffles them. Selection does not reference either routing graph. Two invalid
geometries were excluded. No new access metrics were inspected before freezing
the sample. The old proxy results remain in evidence/round1 and earlier archives.
The builder CLI --refresh-origins reproduces the sample using the cached or
downloaded source tile; only the260KB sample and CDLA-Permissive2.0 agreement
are committed. Footprints are ML/imagery-derived, not verified entrances or demand.
Source: https://github.com/microsoft/GlobalMLBuildingFootprints .

## F-0006 / QĐ5: risk-preference α in the router (updated 2026-12-01)
The final report (QĐ5) defines W_eff = α·T_travel + (1−α)·RiskPenalty for
H < H_safe, with α ∈ [0.20, 1] and UX modes Safe 0.30, Balanced 0.60, Urgent
0.85. plan_route(..., alpha=1.0) now implements it on the V3 departure snapshot
(costs.AlphaObjective). RiskPenalty is in seconds: dry free-flow edge time × 4 ×
(H − 0.05)/(H_safe − 0.05), zero below 0.05 m, separate from the Φwater drag.
Only the A* ordering uses W_eff; the A* heuristic is scaled by α so it stays
admissible; returned ETA, breakdown and verification stay pure seconds; the
QĐ2 hard gate is unchanged. α = 1 reproduces the previous time-only router
exactly. V3-TD rejects α < 1. The RiskPenalty slope 4.0 and the mode values are
design assumptions, not calibrated. The alpha* = 0.5517 in
presentation/Week7/simulation.py is still a single two-corridor illustration.
Tests: tests/routing/test_alpha_objective.py.

## QĐ18: two-leg V_hub transfer (2026-12-01)
routing/multimodal.plan_multimodal returns the direct route when it is usable.
Otherwise it evaluates every hub in HUBS (5 pilot points reusing verified
landmark coordinates): leg 1 with the traveller's vehicle/clearance, a fixed
transfer (600 s, design assumption), leg 2 with a high-clearance vehicle (SUV,
0.50 m) departing at t0 + leg1 + transfer, and picks the lowest total. Both legs
are full plan_route calls with the hard gate and verification. Hub list and
transfer times are assumptions to be replaced by real stops/dwell data; the
server endpoint is not wired yet. Point of No Return lives in
flood_predictor.safety_buffer (M5). Tests: tests/routing/test_multimodal.py.

## Final report conformance (2026-12-01)

- QĐ8: the signal multiplier is no longer the constant `signal_cf = 1.2`. T_signal = D_base[v] / C_queue(t_arr), with C_queue(t) in [0.4, 1] on its own profile (`routing_config.yaml: queue`, same reference peaks as C_edge, uncalibrated). V3 evaluates C_queue at junction arrival t + T_transit (arrival-time mode) or at departure (snapshot mode); V3-TD samples it hourly like C_edge so each interval stays a step cost. V2 has no queue model unless one is pinned.
- QĐ2: `signal_delay_table(graph)` memoizes D_base[v] = R_v^2 / (2(R_v + G_v)) per signalised node, cycle from the node's most important incident road. `plan_route` uses it; ad-hoc `ReferenceCost` without a table still reads the cycle per edge. Measured gain is negligible (T1b); the I3 -> I4 gain in T1 comes from `compile_snapshot`.
- The frozen S1-S3 evidence pins `queue_factor = 1/1.2` (`run_benchmarks.SCENARIO_QUEUE_FACTOR`), the multiplier it was produced with, so `docs/routing/evidence` stays reproducible.
- QĐ11: `RouteResult.reason_codes`; `plan_route(data_reason_codes=...)` turns OK into DEGRADED_DATA. The web layer derives codes from the hydrology metadata and keeps the last verified floods (`list_active_floods(hold_last_known=True)`).
