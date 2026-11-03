# Self-grade round 1 — 2026-11-01 ICT

Examiner mode. Re-read the current report, API signature/branches, decision history,
slides, defense, PR body, gate, metadata and CSVs from disk before awarding points.
Source snapshot: ed8d6d6. This is an AI self-audit, not independent human review.

**Total: 89.0 / 100** (C1 5/5, C2 34.5/35, C3 7/10, C4 33/40,
C5 9.5/10). **Penalties applied: none.** Stop bar NOT met: total <90 and
line 4.5 is 50%, below the required 70%.

| Line | Pts awarded / max | Evidence (file + section or CSV row) | Why not full marks |
|---|---:|---|---|
| 1.1 | 1 / 1 | docs/routing/REPORT_graph_routing.md §1 Input/output; src/smartroute/routing/api.py:77 | Signature, units, statuses and outputs agree. |
| 1.2 | 1.5 / 1.5 | data/graphs/binh_thanh.meta.json:3–18; docs/routing/evidence/boundary_before_after.csv:4 | GADM polygon is 20.697 km². This line does not certify complete road coverage or independent river geometry. |
| 1.3 | 0.5 / 0.5 | docs/routing/REPORT_graph_routing.md §1 Non-goals | Five module-level non-goals consistent with the supplied project scope. |
| 1.4 | 2 / 2 | docs/routing/REPORT_graph_routing.md §1 KPI scorecard; docs/routing/evidence/kpi_scorecard.csv:2–5 | Original targets and honest statuses; only latency is MET and its CSV satisfies the target. |
| 2.1 | 6 / 6 | docs/routing/diagrams/flowchart.mmd:1–40; docs/routing/REPORT_graph_routing.md §3 | Source mappings, unit contracts and static/slow/fast/request layers present. |
| 2.2 | 7 / 7 | docs/routing/REPORT_graph_routing.md §2 Pattern Recognition; docs/routing/evidence/graph_patterns.csv:2; degree_distribution.csv:2–10 | Six actual patterns tied to decisions, with graph_patterns.png. |
| 2.3 | 7 / 7 | docs/routing/REPORT_graph_routing.md §2 Abstraction; docs/routing/evidence/infinity_vs_penalty.csv:2 | Units, six omissions/consequences and the finite-penalty counterexample are explicit. |
| 2.4 | 9 / 9 | docs/routing/REPORT_graph_routing.md §4; src/smartroute/routing/temporal.py:1–10 | Four pseudocodes, lower-bound/consistency argument, exact FIFO envelope proof and complexity given. |
| 2.5 | 2.5 / 3 | docs/routing/diagrams/sequence.mmd:17–22; tests/routing/test_documentation.py#test_all_report_diagrams_parse | Both render, but sequence omits API→Core search dispatch before Core starts relaxation. |
| 2.6 | 3 / 3 | docs/routing/evidence/prose_metrics.json#prose_words; tests/routing/test_documentation.py#test_report_prose_and_pillar_structure | 1456 prose words; longest sentence 25 words; zero long sentences. |
| 3.1 | 1.5 / 2 | docs/routing/evidence/F10_gate.txt#PASS; docs/routing/evidence/quality_metrics.csv:2–6 | Fresh-env technical gates pass; literal historical main...HEAD scope condition still includes pre-existing teammate commits. New-work audit is clean. |
| 3.2 | 2 / 2 | tests/routing/test_search.py:62; tests/routing/test_temporal.py:62,92; tests/routing/test_regression.py#test_golden; docs/routing/evidence/quality_metrics.csv:12–17 | 300 oracle examples, another 300 TD examples, 60 unchanged goldens, both 500-case sweeps at zero violations. |
| 3.3 | 2 / 2 | docs/routing/evidence/scenario_trips.csv:2–2701; benchmark_manifest.json#scenario_pairs | Audit counts 54 model/scenario/vehicle/regime cells, each with 50 rows. |
| 3.4 | 1 / 2 | docs/routing/evidence/worst_cases.csv:2–31; error_categories.csv:2–4 | Ten per model and coded counts exist, but safe errors are lumped into an unproven speed/signal label; flood-drag contributions are not separated. |
| 3.5 | 0.5 / 2 | docs/routing/evidence/fix_before_after.csv:2–6 | Lineage exists, but F3 lacks numeric old/final error comparison; F4 baseline snap is unmeasured; F5/F6 new controls do not replace all round0 measurements. |
| 4.1 | 6.5 / 8 | docs/routing/REPORT_graph_routing.md §2 all pillars; docs/routing/DECISIONS.md:3–68 | Required structure and rejected options exist. Complete contemporaneous initial-candidate records for every pillar are not available; do not invent team history. |
| 4.2 | 6.5 / 8 | docs/routing/evidence/graph_coverage.csv:2–3; algorithm_summary.csv:2–5; dynamic_i1_summary.csv:2–5; infinity_vs_penalty.csv:2; alternative_summary.csv:2–3; td_summary.csv:2–3 | Six comparisons are measured; graph-access inference remains conditional on a road-derived proxy rather than the required independent residential/building sample. |
| 4.3 | 6.5 / 8 | docs/routing/REPORT_graph_routing.md §2; docs/routing/evidence/loader_before_after.csv:2–3; algorithm_summary.csv:2–5; rank_stability.csv:2–4; td_summary.csv:2–3 | Iterations and reasons exist, but displayed loader before/after also changes graph size; needs a same-graph control. |
| 4.4 | 6 / 6 | docs/routing/evidence/rank_stability.csv:5–10; before_access_fix/rank_stability.csv:8; docs/routing/REPORT_graph_routing.md §5 | Independent perturbation/adversarial results and rank rule reported; earlier critical encounter and changed cohorts are disclosed. No real-world guarantee claimed. |
| 4.5 | 2.5 / 5 | docs/routing/evidence/kpi_analysis.csv:2–4; kpi_scorecard.csv:2–5; docs/routing/REPORT_graph_routing.md §5 | Censoring, identical routes and distance increases quantified. ETA error and saving contributions still lack per-trip component attribution; target retention is honest but explanation incomplete. |
| 4.6 | 3 / 3 | docs/routing/REPORT_graph_routing.md §8 reasoning table | Six reasoning types each name an implementation/report location. |
| 4.7 | 2 / 2 | docs/routing/REPORT_graph_routing.md §7 | Eight limitations each state impact and concrete next action. |
| 5.1 | 1.5 / 2 | docs/routing/REPORT_graph_routing.md §1 | Three key results and scorecard present, but physical one-page pagination has not been rendered/verified. |
| 5.2 | 2 / 2 | docs/routing/PR_BODY.md:1–57; tests/routing/test_documentation.py#test_compact_pr_body_contract | 57 lines, five commands, eight gate rows, teammate links and pending review. |
| 5.3 | 2 / 2 | docs/routing/SLIDES_outline.md#Slide 1 through Slide 10; tests/routing/test_documentation.py#test_slides_outline_boundaries | Ten slides, each ≤40 words and linked to evidence. |
| 5.4 | 2 / 2 | docs/routing/evidence/demo_manifest.csv:2–5; demo_vehicle_clearance.txt#SIMULATION; demo_midtrip.txt#SIMULATION | Network-blocked real-cache public-API demos pass and save outputs. |
| 5.5 | 2 / 2 | docs/routing/DEFENSE_QA_vi.md#1 through #25; tests/routing/test_defense_demo.py#test_defense_questions_and_evidence | 25 linked answers, ten hardest questions, and three-minute script. |

Top five point losses and planned fixes:
1. **4.5 (−2.5):** record independent truth drive/signal/hazard components; decompose
   paired savings and ETA error without altering any frozen truth draw or outcome.
2. **3.5 (−1.5):** add actual round0-versus-final metric rows; replay the same
   origin points against historical graphs for missing snap baselines.
3. **4.1 (−1.5):** explicitly distinguish retrospective design analysis from
   contemporaneous evidence; retain deduction unless historical records support it.
4. **4.2 (−1.5):** independent residential/building data is externally blocked.
   Keep the proxy limitation; a usable extract is needed before claiming full coverage.
5. **4.3 (−1.5):** measure whole-XML and streaming loaders on the identical cache,
   with semantic fingerprint equality and separate processes.
Also improve 3.4 via component-based error categories and repair sequence dispatch.

Delta vs round0: **+46.0** (C1 +3.5, C2 +16.5, C3 +2.0, C4 +15.5,
C5 +8.5). Increases map to F1–F10 and the access follow-up in FIX_LOG.md.
Line 3.1 is judged more strictly for the raw historical scope discrepancy; this
is not a new teammate edit and therefore does not trigger the 50-point cap.
All 60 goldens and the separately committed truth_params.yaml are unchanged.
No test threshold, count, tolerance or safety invariant was weakened; boundary
expectation changes implement the stricter new polygon contract, not a bypass.
