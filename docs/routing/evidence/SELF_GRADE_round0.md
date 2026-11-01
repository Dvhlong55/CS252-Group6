# Self-grade round 0 — 2026-11-01 ICT

Examiner mode. Read the report, API/PR contracts, test counts and evidence from disk
before grading. Baseline source: 505fdf7. No correction code was applied.

**Total: 43.0 / 100** (C1 1.5/5, C2 18/35, C3 5/10, C4 17.5/40,
C5 1/10). Penalties: no numeric deduction; unclipped bbox caps C1 at 2.5,
which does not further reduce its already lower score. No integrity violation.
The old examiner estimate used different expectations; it is not a grading floor.

| Line | Award / max | Evidence | Why not full marks |
|---|---:|---|---|
| 1.1 | 1 / 1 | docs/routing/PR_BODY.md#Public API; api.py:75 | Consolidated signature, units and four statuses agree. |
| 1.2 | 0 / 1.5 | data/graphs/binh_thanh.meta.json:2–4 | Unclipped fallback bbox, 30.243 km²; not authoritative district. |
| 1.3 | 0.5 / 0.5 | REPORT_graph_routing.md §7 | At least four non-goals stated. |
| 1.4 | 0 / 2 | REPORT §1, §5 | No complete original-target KPI scorecard. |
| 2.1 | 0 / 6 | REPORT §2–3 | Prose layers exist, but no decomposition diagram with contracts/file mappings. |
| 2.2 | 1 / 7 | REPORT §2; graph meta maxspeed_missing_edges | One quantified source pattern; no five-pattern analysis or chart. |
| 2.3 | 5 / 7 | REPORT §2 and §4; infinity_vs_penalty.csv:2 | Graph/units/exclusions present; consequences not specified for every omission. |
| 2.4 | 6 / 9 | REPORT §2; search.py; verify.py; alternatives.py | Search/verifier/alternative pseudocode and proofs; no implemented TD method/pseudocode. |
| 2.5 | 3 / 3 | diagrams/*.mmd; evidence/flowchart.svg; sequence.svg | Existing rendered diagrams match snapshot implementation. |
| 2.6 | 3 / 3 | evidence/round0/prose_metrics.json | 1,907 prose words; 132 sentences; longest 29 words. |
| 3.1 | 2 / 2 | evidence/baseline_gate.txt, final lines | Fresh venv full gate; 94.52% total, search 97.06%, costs 97.5%, verify 95.95%. |
| 3.2 | 1 / 2 | test_search.py:62; test_regression.py; perf_worker.py | 300 properties, 60 goldens, 500 snapshot cases; TD sweep missing. |
| 3.3 | 1 / 2 | round0/scenario_trips.csv:2–901 | Three families × fifty OD × two vehicles, but one shared-assumption truth regime. |
| 3.4 | 1 / 2 | round0/worst_cases.csv:2–31 | Ten per model; free-text causes, no categorized counts. |
| 3.5 | 0 / 2 | round0/loader_before_after.csv | Loader history exists; requested F1/F3/F4/F5/F6 comparisons absent. |
| 4.1 | 4 / 8 | REPORT §2, §4 | Decomposition/search alternatives explained; not complete for each pillar. |
| 4.2 | 4 / 8 | round0/algorithm_summary.csv; alternative_summary.csv; infinity_vs_penalty.csv | Three useful measured comparisons; graph utility, dynamic I1 and TD absent. |
| 4.3 | 6 / 8 | REPORT §5; round0/scenario_summary.csv, algorithm_summary.csv, loader_before_after.csv | Existing iteration tables; motivation and TD extension incomplete. |
| 4.4 | 0 / 6 | REPORT §7 | Bias disclosed, but independent truth/rank stability not measured. |
| 4.5 | 0 / 5 | REPORT §5 | Original savings/MAPE targets not confronted with per-trip evidence. |
| 4.6 | 2.5 / 3 | REPORT §8 | Five concrete reasoning types; abductive reasoning missing. |
| 4.7 | 1 / 2 | REPORT §7 | Several limitations; not six individually paired impacts and next steps. |
| 5.1 | 0 / 2 | REPORT beginning | No one-page executive scorecard/three-number summary. |
| 5.2 | 0 / 2 | round0/prose_metrics.json | PR body 183 lines, exceeds 60. |
| 5.3 | 0 / 2 | No SLIDES_outline.md | No evidence. |
| 5.4 | 1 / 2 | evidence/demo_scooter.txt; demo_suv.txt | Existing demos run offline; mid-trip TD demo missing. |
| 5.5 | 0 / 2 | DEFENSE_QA_vi.md | Twenty questions, not 25; no ten-hardest set with individual evidence links. |

Top five point losses and planned fixes:
1. Independent evaluation and KPI confrontation: F2/F3, frozen truth parameters,
   categorized errors, rank stability and explicit NOT MET results.
2. Pattern/decomposition depth: F4/F7, actual graph feature counts, realistic snap
   coverage and a contract/layer diagram.
3. TD algorithm and safety evidence: F6, a proved FIFO transform, temporal demos,
   lower-bound properties and a second 500-case sweep.
4. Pillar-level complexity: F5/F8, fair dynamic setup costs and a fixed evidence
   structure for every pillar.
5. Delivery readiness and boundary: F1/F8/F9/F10, authoritative polygon, concise
   executive/PR/slides and evidence-linked Vietnamese defense.

Delta vs previous round: not applicable. The stopping bar is not met; several
C2/C4 lines are below 70%. Existing MET-like latency claims are supported, but
this does not imply the original ETA/savings KPIs were achieved in reality.
