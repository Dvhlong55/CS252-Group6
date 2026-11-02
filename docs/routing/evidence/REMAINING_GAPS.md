# Remaining gaps after round 3 — 2026-11-02 ICT

The historical [round2 full self-grade](SELF_GRADE_round2.md) was **96/100**.
Round3 reassesses only **1.2, 3.5, 4.2 and 4.7**, with no point changes;
see [limited examiner re-grade](SELF_GRADE_round3.md). It is not a new full
grade or field validation. **Human review pending** remains unchanged.

## Retained round2 deductions

Only 3.5 below was reassessed in round3; other awards are historical.

| Line | Award | Unmet part and why it remains | Concrete next action |
|---|---:|---|---|
| 4.1 | 6.5/8 | Initial candidates are partly reconstructed; complete contemporaneous debate records are unavailable. | Bảo/team supplies authentic dated notes if available; preserve the retrospective label otherwise. |
| 4.5 | 4/5 | Simulation component accounting explains numerical shortfalls but does not identify calibrated field causes or justify lower targets. | Collect timestamped trips, speeds, signal phases and depths; freeze a calibration/evaluation protocol before analysis. |
| 3.1 | 1.5/2 | Technical gates pass, but literal main...HEAD includes teammate commits that predate this correction run. | Lead provides demo; review the true PR base/diff. Do not reset main or rewrite historical evidence. |
| 3.5 | 1.5/2 | F3 historical cohorts/truth and F5 timer/workload differ; those before/after rows are descriptive. | Freeze one compatible endpoint/forecast/truth cohort and identical timer boundaries for a separate controlled comparison. |
| 5.1 | 1.5/2 | Executive content is concise, but physical one-page pagination is not verified. | Render using the final course report template and inspect the exported page. |

## External data and model limitations

- **The stale far-east Thanh Đa road-footprint gap is closed.** Nineteen fresh
  official OSM map API responses supplied both rebuilt tracks after Overpass
  failed. Against the same raw-road reference, G-A physical coverage improved
  88.139984%→95.697134% and G-B 90.745885%→97.369653%. The stronger far-east
  check inside GADM increased 0→71 and 0→191 nodes respectively; the coarse
  requested box already contained 147/221 nodes before refresh. See
  [method, provenance and map](ROAD_COVERAGE.md), [CSV](road_length_coverage.csv),
  [acceptance tests](../../../tests/routing/test_road_coverage.py) and
  [completed gate](round3_fresh_gate.txt). The 20.697406 km² GADM polygon,
  400 m acquisition mask, filters and routing semantics are unchanged.
- **F1 is not fully resolved.** Coverage exceeds 95%, not 100%: G-A retains
  11.476888 km and G-B 12.215184 km of unmatched eligible raw roads. Inspect
  [G-A](road_length_G-A.csv) and [G-B](road_length_G-B.csv) missing portions,
  including SCC-discarded and mask-trimmed roads, without weakening eligibility
  or SCC rules. Raw OSM completeness itself is not independently surveyed.
- **River validation is administrative.** The 400 m buffer excludes GADM
  opposite-bank districts; an independent main-channel water extract was not
  available. Acquire that geometry and repeat every-node containment checks.
  Building footprints solve F4 sampling, not either F1 gap.
- **Origins are imagery-derived building centroids.** The frozen 600-point
  Microsoft sample is independent of both road graphs, but footprints may be
  dated and centroids are not surveyed entrances or observed travel demand.
  Validate entrances/access walks and collect demand before generalizing.
- **TD is conservative.** Infinity persists within a request; the forecast
  horizon is two hours and TD penalty alternatives are deferred. Add explicit
  waiting states and a suitable temporal label model before relaxing these limits.
- **Safety is conditional on model inputs and edge entry.** Unseen water changes,
  within-edge exposure, turns, lanes, parking and empirical clearance are not
  certified. Add traversal-interval checks and measured inputs before navigation use.
- **Historical cohorts differ.** Earlier adversarial evidence includes one
  critical V3 trip. The final zero must not be described as a causal safety
  improvement; retain the archived cohorts and frozen truth parameters.
  This graph refresh also changes node-derived OD pools and paired-safe cohorts.
  [Archived pre-refresh KPIs](round2_before_refresh/manifest.json) remain visible;
  their differences are not causal ETA or savings gains from the new roads.
  The two new F1 coverage rows use a controlled common reference; historical
  F3/F5 comparability deductions remain.

## Original KPI targets remain visible

Travel-time and hazard results are **simulation**; latency is measured locally.
Source: [scorecard](kpi_scorecard.csv), [per-trip component analysis](saving_components.csv).

| KPI | Original target | Current value | Status |
|---|---|---|---|
| ETA MAPE | ≤8% | 11.303344% | NOT MET |
| Travel-time saving | 15–25% | 8.078304%, from 151 paired safe trips | NOT MET |
| Critical trips | 0% | 0/300 in current T-base simulation | NOT MEASURABLE IN SIMULATION for the real-world claim |
| Engine p95 | ≤200 ms | 51.030473 ms, 200 pairs | MET locally |

V3 safely completes 269/300 T-base trips; V1 completes 151/300. Adversarial
V3 MAPE is 26.031050%. The constructed mid-trip comparison completes 50/100
for snapshot and 97/100 for TD, with zero unsafe returned paths
([TD CSV](td_summary.csv)). TD engine p95 is 182.914462 ms over 200 pairs,
against 300 ms ([performance CSV](performance_summary.csv)). Keep these
denominators and stress results visible.
No revised target is claimed without a field-calibrated basis.

The Duan et al. note is literature only: no implementation, benchmark, measured
speedup, ETA gain or savings gain is attributed to that algorithm.

## Human delivery actions

1. Bảo must personally review the code, reproduce the checks, and rehearse the
   [Vietnamese defense](../DEFENSE_QA_vi.md) and three-minute offline demo.
   The AI declaration remains **Human review pending**.
2. The team lead must create `demo` if it is still absent. The ready
   [PR body](../PR_BODY.md) targets `demo` only; do not substitute `main`.
3. Review the actual PR diff and integration contracts with the team. No
   teammate message or review request is sent automatically by this run.

Branch push and PR status are recorded separately in [progress](../PROGRESS.md).
