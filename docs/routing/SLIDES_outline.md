# SmartRoute: ten-slide outline

## Slide 1 — Title and promise
SmartRoute M2/M8: reproducible routing with explicit safety constraints. Bảo, Group 6. Simulation supports engineering decisions; human review remains pending.
Evidence: [executive metrics](evidence/kpi_metrics.csv).

## Slide 2 — Problem and boundary
Input: endpoints, departure, vehicle. Output: verified route or refusal. GADM defines the former district; missing Thanh Đa roads remain visible.
Evidence: [extent](evidence/graph_extent.png).

## Slide 3 — Decomposition
Separate topology, configuration, feeds and immutable request state. Search proposes; the verifier independently checks. Show update frequencies and contracts.
Evidence: [diagram](evidence/flowchart.svg).

## Slide 4 — Pattern Recognition
Missing speed tags, service roads, signals, parallel edges and sparse degrees drive specific design decisions. Coverage uses independent imagery-derived building centroids.
Evidence: [patterns](evidence/graph_patterns.png).

## Slide 5 — Abstraction
Directed keyed graph; seconds and metres. Forbidden depth means infinity. A finite penalty can purchase an unsafe shortcut. Turn and lane states remain omitted.
Evidence: [counterexample](evidence/infinity_vs_penalty.csv).

## Slide 6 — Algorithm Design
A* uses a consistent geometric lower bound. TD uses a monotone arrival envelope. Receded forbidden edges reopen only through a fresh request.
Evidence: [temporal comparison](evidence/td_summary.csv).

## Slide 7 — Iterations
V1→V2→V3 adds time and hazards. I1→I4 separates setup from query cost. Dynamic I1 pays rebuilding costs each query.
Evidence: [iterations chart](evidence/iterations.png), [dynamic timing](evidence/dynamic_i1_summary.csv).

## Slide 8 — Safety demo
Replay identical flood inputs for scooter and SUV. Then let a flood appear mid-trip: snapshot refuses its candidate, TD finds a safe detour.
Evidence: [TD sweep](evidence/safety_sweep_td.json).

## Slide 9 — KPI confrontation
Original savings and MAPE targets remain visible. Explain censored unsafe trips, independent truth regimes and why simulation cannot certify real-world safety.
Evidence: [scorecard](evidence/kpi_scorecard.csv), [ranks](evidence/rank_stability.csv).

## Slide 10 — Limits and Q&A backup
Missing roads; footprint/demand uncertainty; uncertain speeds/depths; sticky infinity; omitted turns; changing historical cohorts. Defend each trade-off and name the next experiment.
Evidence: [defense notes](DEFENSE_QA_vi.md).
