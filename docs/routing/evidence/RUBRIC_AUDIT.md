# M2/M8 rubric audit — 2026-11-01 ICT

Review mode: same agent, fresh source reads plus new adversarial tests; this is
not independent peer review. A separate Python 3.11 environment was recreated
from requirements.txt and editable installation. No subagents, merges, main
commits or main pushes were used. Scope adaptations are explicit in DECISIONS.md:
src layout, departure-snapshot deployment, metric telemetry separation, and the
supplied approximate fallback bbox. These are limitations, not hidden claims of
full live FIFO routing or exact administrative boundaries.

Final gate: PASS, using the explicitly authorized PR-body fallback. No PR exists
because the requested demo base is absent; see RELEASE.md.

## Final acceptance checklist

| Requirement | Result | Evidence |
|---|---|---|
| Bounded Bình Thạnh OSM graph extracted, cached, offline load ≤3 s, method recorded | PASS | data/graphs/*.meta.json; graph_extent.png; performance.json; graph_builder.py |
| Hand-written deterministic Dijkstra/A*, infinity pruned, NO_SAFE_ROUTE on failure | PASS | search.py; test_search.py; test_verify.py |
| feat/osm-routing history, push, PR into demo or authorized PR-body fallback, no main changes, deadline | PASS (authorized fallback) | RELEASE.md: remote SHA verified, PR creation rejected for missing demo base, complete PR_BODY.md pushed; no main change or merge |
| TC01–TC34, overall coverage ≥90%, search/costs ≥95% | PASS | 88 tests; coverage.txt; quality_metrics.csv; catalogue below |
| NetworkX properties, golden regression, zero-violation sweep | PASS | 300 Hypothesis examples; 60 golden records unchanged; safety_sweep.json (500 cases, zero violations) |
| FIFO and heuristic consistency tested | PASS | raw non-FIFO counterexample; snapshot model tests; arrival-time toy; every full-graph edge consistency test |
| Performance targets measured and met | PASS | 200-pair isolated process; performance.json; perf_gate.txt; quality_metrics.csv |
| Contracts, four teammate bridges/fallbacks, UI/benchmark docs, GeoJSON/Folium | PASS | INTEGRATION_NOTES.md; INTEGRATION.md; adapters.py; test_api.py; test_costs.py |
| All four CT pillars concretely applied with pseudocode/diagrams | PASS | REPORT_graph_routing.md §§2–3 |
| At least three measured split/debate/select comparisons | PASS | graph_tracks.csv; algorithm_queries.csv; alternative_tracks.csv; infinity_vs_penalty.csv |
| V1→V2→V3 and I1→I4, charts, before/after and worst-case analysis | PASS | scenario_summary.csv; algorithm_summary.csv; iterations.png; loader_before_after.csv; worst_cases.csv |
| Mermaid flowchart and sequence render | PASS | diagrams/*.mmd; flowchart.svg; sequence.svg; Mermaid CLI render and visual inspection |
| Honest limitations, traceable measurements, simulation explicitly labelled | PASS | REPORT §7; per-trip CSV; benchmark_manifest.json; shared-model simulation bias disclosed |
| Report, Vietnamese defense/demo, AI declaration | PASS | REPORT_graph_routing.md; DEFENSE_QA_vi.md (20 questions); appended docs/reports/AI_Declaration.md; human review explicitly pending |
| Offline same-flood scooter versus SUV CLI demo | PASS | demo_scooter.txt; demo_suv.txt; real-fixture API test |

## TC01–TC34 evidence map

All following cases PASS. Test paths are relative to tests/routing.

| ID | Case | Evidence |
|---|---|---|
| TC01 | Toy optimum 4 | test_search.py::test_report |
| TC02 | Updated edge gives detour 6 | test_search.py::test_report |
| TC03 | Infinity pruned | test_search.py::test_report |
| TC04 | Both routes blocked | test_search.py::test_report |
| TC05 | Source equals target | test_search.py::test_edge_cases |
| TC06 | Cheapest parallel key | test_search.py::test_edge_cases |
| TC07 | ≥300 random oracle examples | test_search.py::test_oracle |
| TC08 | Random infinity/reachability | test_search.py::test_oracle |
| TC09 | A* same cost, no more expansions | test_search.py::test_oracle |
| TC10 | Twenty deterministic repetitions | test_search.py::test_determinism_and_ties; test_alternatives.py |
| TC11 | Flood at arrival-time threshold | test_search.py::test_arrival_time_and_fifo |
| TC12 | Non-FIFO detected | test_search.py::test_arrival_time_and_fifo |
| TC13 | Deployed V1/V2/V3 snapshots FIFO | test_regression.py::test_fixture_fifo_all_models_vehicles |
| TC14 | Full-graph heuristic consistency | test_regression.py::test_full_graph_heuristic_consistency |
| TC15 | Worked SUV example 202.67 s | test_costs.py::test_flood_tiers |
| TC16 | Same depth blocks scooter | test_costs.py::test_flood_tiers |
| TC17 | All tier boundaries | test_costs.py::test_flood_tiers |
| TC18 | CLOSED blocks SUV | test_adversarial.py::test_closed_for_every_vehicle (all four profiles) |
| TC19 | Expected signal delay 40.5 s | test_types.py::test_signal; test_costs.py::test_models_and_signals |
| TC20 | Cost lower bound | test_costs.py::test_lower_bound |
| TC21 | Decay/expiry threshold | test_types.py::test_overlay_decay_ttl_closed |
| TC22 | Stale feed flagged | test_verify.py::test_live_hazard_recheck_and_stale; test_api.py |
| TC23 | Out-of-area input rejected | test_api.py::test_invalid; test_snap_too_far |
| TC24 | GeoJSON versus Folium ordering | test_api.py::test_fixture_end_to_end |
| TC25 | Real OSM same flood, two vehicles | test_api.py::test_real_fixture_same_flood |
| TC26 | Corrupted forbidden path rejected | test_verify.py::test_verify_and_corruption |
| TC27 | Bounded, distinct, safe alternatives | test_alternatives.py; verifier applied to each |
| TC28 | Real graph invariants/cache checksum | test_graph_builder.py::test_real_fixture |
| TC29 | Sixty golden records | test_regression.py::test_golden |
| TC30 | 200-pair latency gate | test_performance.py::test_full_graph_performance |
| TC31 | Load ≤3 s | test_performance.py::test_full_graph_performance |
| TC32 | 500-case zero-violation sweep | test_regression.py::test_safety_sweep |
| TC33 | Offline socket guard | test_fixtures.py::test_socket_blocked; conftest.py |
| TC34 | Missing/present teammate bridges | test_costs.py::test_adapters_missing_and_present |

Additional hostile cases and their fixes are documented in AUDIT_FINDINGS.md.
Ruff and formatting are clean; mypy reports zero errors on all routing modules.
The marked live-network test is intentionally excluded from offline runs. Real
OSM acquisition is independently evidenced by committed cache metadata; no test
was disabled to hide a failure. No golden baseline was weakened or regenerated.

## Release and human follow-up

T12 completed using the request's explicit PR-body fallback. The feature branch
was pushed and its remote SHA verified. GitHub rejected the attempted demo PR
because demo does not exist. PR_BODY.md is complete and committed; RELEASE.md
records the command and failure. Creating a shared integration branch or targeting
main was not silently substituted. Bảo's code review/comprehension attestation
remains a human responsibility and is not claimed as performed by the agent.
