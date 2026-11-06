# Limited self-grade round 3 — 2026-11-02 ICT

Examiner mode; ties round down. Reassess **only 1.2, 3.5, 4.2 and 4.7**.
The baseline is `31035f1c632f27cb502a8cd509ee6a29fde915df`; the current evidence
is the retained fresh OSM acquisition, rebuilt graphs and seed42 CSVs.
This is the same-session AI self-audit, not independent examination or human
review. **Human review pending**; no Bảo review is claimed.

Criteria and maxima are inherited from [round0](SELF_GRADE_round0.md),
[round1](SELF_GRADE_round1.md), [round2](SELF_GRADE_round2.md) and the existing
[rubric audit](RUBRIC_AUDIT.md). No separate full rubric was found; no new
criteria or implementation credit is invented.

| Line | Round2 | Round3 / max | Examiner finding and concrete evidence |
|---|---:|---:|---|
| 1.2 | 1.5 | **1.5 / 1.5** | Keep full marks for the authoritative 20.697406 km² GADM polygon, centroid distance 685.245 m and preserved 400 m mask. Both graph metadata files retain these values. [Coverage CSV](road_length_coverage.csv) now proves 95.697134% G-A and 97.369653% G-B physical coverage; [method/provenance](ROAD_COVERAGE.md) separates fresh roads from unchanged boundaries. Independent river-water validation remains unresolved; this award does not certify it. |
| 3.5 | 1.5 | **1.5 / 2** | [Before/after CSV](fix_before_after.csv) adds two explicitly named F1 rows comparing graphs at 31035f1 against fresh outputs using identical raw ways, polygon, filters and metric. Their historical `round0` column explicitly identifies this newer baseline. This strengthens F1 lineage but does not resolve F3's changed cohort/truth or F5's changed timer/workload. Retain the 0.5 deduction; coverage improvements do not establish causal ETA or savings gains. |
| 4.2 | 8 | **8 / 8** | Retain the existing measured decisions: [600-point independent graph access](graph_coverage.csv), [I1–I4](algorithm_summary.csv), [dynamic I1](dynamic_i1_summary.csv), [infinity control](infinity_vs_penalty.csv), [alternatives](alternative_summary.csv), and [TD](td_summary.csv). G-A/G-B within-50 m rates are 54.166667%/96.5%; both reach 100% of 300 pairs. Mid-trip completion is 50/100 snapshot and 97/100 TD. New raw-road coverage adds support; Duan et al. receives no implementation or benchmark credit. |
| 4.7 | 2 | **2 / 2** | [Report §7](../REPORT_graph_routing.md) and [remaining gaps](REMAINING_GAPS.md) retain specific impacts and next actions. Only stale far-east road absence is closed: the stronger region improves 0→71/191 nodes, while the coarse box was already populated. Residual missing roads are 11.476888/12.215184 km; water geometry, model safety, access walks, historical comparability and field calibration remain explicit. [Scorecard](kpi_scorecard.csv) still marks MAPE 11.303344% and savings 8.078304% NOT MET. |

**Assessed subtotal: 13.0 / 13.5; delta vs round2: 0.0.**
No other line is reassessed. Round2's **96/100** is historical, not a new
round3 full score. More evidence does not justify removing unrelated deductions.

## Verification basis

- [Completed round3 gate](round3_fresh_gate.txt): Ruff/format/mypy PASS;
  121 offline tests, one network test deselected; overall coverage 93.425239%,
  search 97.058824%, costs 97.5%, verifier 95.945946%. Existing thresholds remain.
- [Road acceptance/control tests](../../../tests/routing/test_road_coverage.py)
  pass within that gate: both real tracks exceed 95%, contain far-east nodes,
  remain strongly connected and keep all nodes inside the acquisition mask.
  Controls retain missing roads and avoid double-counting reverse edges.
- [Golden pre-check](round3_preupdate_golden.txt): all 60 existing records pass
  before any update; no record was regenerated. Two saved 500-case safety
  sweeps have zero model-input violations; this is not field safety proof.
- [Seed42 manifest](benchmark_manifest.json) binds the current graph and frozen
  truth to the completed benchmark. [Final audit](round3_audit.json) reconciles
  provenance, archived hashes and CSV/prose claims. [Final delivery checks](round3_delivery_checks.txt)
  test the updated documentation, defense demo and KPI claims after editing.
- Final staging found CRLF in three new coverage CSVs. Only the CSV writer's
  line endings and those files were normalized to LF; all 7,354 data rows
  remain identical and writer reproduction/lint checks pass. The audit records
  both hashes. Graphs, metric logic and benchmark results were not regenerated.

The Duan et al. source supports a literature-only discussion of static SSSP.
The illustrative 2.4× asymptotic ratio is neither measured speedup nor a
guarantee for point-to-point or time-dependent routing. Decision: cite, do not
implement; no mark is awarded for an algorithm absent from the project.
