# Self-grade round 2 — 2026-11-02 ICT

Examiner mode. Re-read the report, source, tests, decisions, metadata, delivery
documents and CSVs from disk after resuming. Source snapshot: `304e71a`.
This is an AI self-audit, not independent examination or completed human review.

**Total: 96.0 / 100** (C1 5/5, C2 35/35, C3 9/10, C4 37.5/40,
C5 9.5/10). **Penalties applied: none.** The stopping bar is met: total ≥90,
every C2/C4 line ≥70%, and zero penalties. The lowest C4 line is 4.5 at 80%.
This stops the correction loop; it does not declare the original ETA/savings
targets achieved or the F1 external-data gap resolved.

| Line | Pts awarded / max | Evidence (file + section or CSV row) | Why not full marks |
|---|---:|---|---|
| 1.1 | 1 / 1 | docs/routing/REPORT_graph_routing.md §1 Input/output; src/smartroute/routing/api.py:77–95 | Signature, units, outputs and four statuses agree. |
| 1.2 | 1.5 / 1.5 | data/graphs/binh_thanh.meta.json:3–18; docs/routing/evidence/boundary_before_after.csv:4 | Authoritative GADM polygon: 20.697406 km²; centroid distance 685.245 m. Road completeness and independent water geometry remain separate F1 gaps. |
| 1.3 | 0.5 / 0.5 | docs/routing/REPORT_graph_routing.md §1 Non-goals | Five explicit non-goals are consistent with the supplied module scope. |
| 1.4 | 2 / 2 | docs/routing/REPORT_graph_routing.md §1 KPI scorecard; docs/routing/evidence/kpi_scorecard.csv:2–5; round2_audit.json#kpi_claims_match_csv | Targets, values, sources and statuses agree. Only local latency is MET; real-world safety is not measurable here. |
| 2.1 | 6 / 6 | docs/routing/REPORT_graph_routing.md §3; docs/routing/diagrams/flowchart.mmd | Source-file mappings, contracts and static/slow/fast/request layers are explicit. |
| 2.2 | 7 / 7 | docs/routing/REPORT_graph_routing.md §2 Pattern Recognition; docs/routing/evidence/graph_patterns.csv:2; highway_distribution.csv; degree_distribution.csv; graph_patterns.png | Six measured patterns each support a design decision; a chart is present. |
| 2.3 | 7 / 7 | docs/routing/REPORT_graph_routing.md §2 Abstraction; docs/routing/evidence/infinity_vs_penalty.csv:2 | Keyed graph, units, six omissions/consequences and finite-penalty counterexample are explicit. |
| 2.4 | 9 / 9 | docs/routing/REPORT_graph_routing.md §4; src/smartroute/routing/temporal.py:1–9,111–142; tests/routing/test_temporal.py:74–101 | Search/verifier/alternatives/TD pseudocode, consistency, exact FIFO argument and complexity are supported. |
| 2.5 | 3 / 3 | docs/routing/REPORT_graph_routing.md §3; docs/routing/diagrams/sequence.mmd#API-to-Core dispatch; src/smartroute/routing/api.py:146–165; tests/routing/test_documentation.py#test_all_report_diagrams_parse; evidence/sequence.svg | Missing dispatch was added in 304e71a; both diagrams render and represent snapshot/TD paths. |
| 2.6 | 3 / 3 | docs/routing/evidence/prose_metrics.json; tests/routing/test_documentation.py#test_report_prose_and_pillar_structure | 1,676 prose words; 156 sentences; longest 25 words; no sentence over 30 words. |
| 3.1 | 1.5 / 2 | docs/routing/evidence/final_buildings_gate.txt:1–46,213–217; quality_metrics.csv:2–6 | Fresh-environment technical gate passes: 117 tests, 93.425% total, each named module ≥95%. Literal main...HEAD still includes historical teammate work predating this run; retain the 0.5 deduction. |
| 3.2 | 2 / 2 | tests/routing/test_search.py:62; tests/routing/test_temporal.py:74,104; tests/routing/test_regression.py:20,65; docs/routing/evidence/quality_metrics.csv:12–17; round2_audit.json#goldens_unchanged | 300 oracle examples, 300 TD examples, 60 unchanged goldens and two 500-case zero-violation sweeps. |
| 3.3 | 2 / 2 | docs/routing/evidence/scenario_trips.csv:2–2701; benchmark_manifest.json; round2_audit.json#balanced_cells | 54 cells each contain 50 records: three families × two vehicles × three models × three truth regimes. |
| 3.4 | 2 / 2 | docs/routing/evidence/worst_cases.csv:2–31; error_categories.csv:2–6; benchmarks/routing/error_analysis.py#category; run_benchmarks.py:312–338 | Ten per model; categories use measured component discrepancies or explicit closure/depth failures; category counts reconcile. Worst order prioritizes safety encounters, then MAPE. These are simulation accounting causes. |
| 3.5 | 1.5 / 2 | docs/routing/evidence/fix_before_after.csv:2–8; graph_coverage_round0_replay.csv:2–3; legacy_snapshot_replay.csv:2–101; docs/routing/REPORT_graph_routing.md §5 final paragraph | F1/F3/F4/F5/F6 have numeric lineage; F4 holds origins fixed and F6 replays the actual old facade. F3 changes cohort/truth and F5 changes timed workload, so historical comparisons remain descriptive rather than isolated causal effects. |
| 4.1 | 6.5 / 8 | docs/routing/REPORT_graph_routing.md §2 all four pillars and candidate-provenance paragraph; docs/routing/DECISIONS.md#T0 and iteration entries | Every pillar has the required structure and rejected options. Complete contemporaneous initial-candidate/debate records are unavailable; retrospective reconstruction cannot replace them. |
| 4.2 | 8 / 8 | docs/routing/evidence/graph_coverage.csv:2–3; algorithm_summary.csv:2–5; dynamic_i1_summary.csv:2–5; infinity_vs_penalty.csv:2; alternative_summary.csv:2–3; td_summary.csv:2–3 | Six measured decisions. F4 now uses 600 independent building centroids, frozen in 5b8daf5 before access results; graph-access proxy deduction is resolved. |
| 4.3 | 8 / 8 | docs/routing/REPORT_graph_routing.md §2 and §5; docs/routing/evidence/rank_stability.csv:2–4; algorithm_summary.csv:2–5; loader_same_graph.csv:2–3; td_summary.csv:2–3 | V1→V3→TD and I1→I4 have tables and reasons. Same-graph loader control uses matching checksums/semantic fingerprints and separate processes; historical different-size results remain disclosed. |
| 4.4 | 6 / 6 | docs/routing/evidence/rank_stability.csv:5–10; before_access_fix/rank_stability.csv:8; truth_independence.json; benchmarks/routing/truth_params.yaml; docs/routing/REPORT_graph_routing.md §5 | Frozen independent truth, all-edge perturbation, adversarial results and safety-first rank are explicit. The old critical trip and changed cohort are retained; conclusions are limited honestly. |
| 4.5 | 4 / 5 | docs/routing/evidence/saving_components.csv:2–5; error_components_summary.csv:4,7,10; kpi_analysis.csv:2–4; kpi_scorecard.csv:2–5; docs/routing/REPORT_graph_routing.md §5 | Per-trip components now reconcile savings and ETA discrepancies, including censoring. They do not isolate field causes or calibrate a justified revised target. Retain 1 point deduction; original targets remain unchanged. |
| 4.6 | 3 / 3 | docs/routing/REPORT_graph_routing.md §8 reasoning table | All six reasoning types name a concrete code/report application. |
| 4.7 | 2 / 2 | docs/routing/REPORT_graph_routing.md §7 | Eight specific limitations each state impact and next action, including unresolved roads/river geometry. |
| 5.1 | 1.5 / 2 | docs/routing/REPORT_graph_routing.md §1 | Three headline results and scorecard are present; physical one-page pagination has not been rendered and verified. |
| 5.2 | 2 / 2 | docs/routing/PR_BODY.md:1–57; tests/routing/test_documentation.py#test_compact_pr_body_contract | 57 lines, five commands, eight gate rows, teammate links, limitations and pending review. |
| 5.3 | 2 / 2 | docs/routing/SLIDES_outline.md#Slide 1 through Slide 10; tests/routing/test_documentation.py#test_slides_outline_boundaries | Ten slides, each ≤40 words, every slide linked to evidence. |
| 5.4 | 2 / 2 | docs/routing/evidence/demo_manifest.csv:2–5; demo_vehicle_clearance.txt; demo_midtrip.txt; tests/routing/test_defense_demo.py#test_real_graph_demo_offline | Saved, network-blocked real-cache demos cover the same 0.32 m flood and a mid-trip onset. Hazard outcomes are simulation. |
| 5.5 | 2 / 2 | docs/routing/DEFENSE_QA_vi.md#Questions 1–25; tests/routing/test_defense_demo.py#test_defense_questions_and_evidence | 25 evidence-linked Vietnamese answers include the ten hardest; personal review remains pending. |

## Top five point losses and next actions

1. **4.1 (−1.5):** retain the deduction. Bảo/team should provide authentic dated
   design notes if they exist; do not fabricate initial debate history.
2. **4.5 (−1):** retain original targets and collect timestamped field trips,
   speeds, signal phases and depths. Freeze a separate calibration/evaluation
   protocol before drawing new conclusions; do not tune frozen truth for marks.
3. **3.1 (−0.5):** have the lead supply `demo` and inspect the actual PR diff.
   Preserve the historical diff and do not reset or modify `main` to conceal it.
4. **3.5 (−0.5):** a future controlled study should freeze endpoints, forecasts,
   truth and timer boundaries across versions; present current F3/F5 as descriptive.
5. **5.1 (−0.5):** render the executive summary with the team's final print
   template and verify that it physically fits one page.

## Delta and stop decision

Delta vs round1: **+7.0** (C1 +0, C2 +0.5, C3 +2.0, C4 +4.5, C5 +0).
Line increases: 2.5 +0.5; 3.4 +1; 3.5 +1; 4.2 +1.5; 4.3 +1.5; 4.5 +1.5.
Every increase maps to committed changes in `5b8daf5`/`304e71a` and the
round2/F4-follow-up entries of `docs/routing/FIX_LOG.md`; grading itself adds
no points. Round0→round1→round2 totals are **43→89→96**.

The existing complete gate at `304e71a` is the current execution evidence.
No code, graph, truth, benchmark outcomes or tests changed during this grading
pass. `round2_audit.json` records direct recomputation of CSV consistency,
54 balanced cells, unchanged original scenario columns, all 100 legacy API
replays, frozen truth/goldens/archives, and the clean actual-run scope.
It is a fresh evidence audit, not a claim that the whole gate was rerun.
The eight existing documentation, defense-link and scorecard checks pass again
in `round2_delivery_checks.txt`, including Mermaid rendering and report links.

No unsupported MET claim, broken local report evidence link, failing technical
gate, un-clipped bbox, new teammate/main edit or false human-review attestation
was found. Boundary-test replacements enforce the new authoritative polygon
contract; original example counts, performance gates and golden records remain.
The historical scope discrepancy reduces 3.1 but is not a new out-of-scope edit.
No mandatory cap or numeric penalty applies.

Stop under the achieved-score rule. `REMAINING_GAPS.md` preserves the five
deductions, F1 external-data limitation, unmet KPIs and human delivery actions.
