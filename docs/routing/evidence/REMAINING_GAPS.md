# Remaining gaps after strict round 2 — 2026-11-02 ICT

The correction loop stops at **96/100**, with every C2/C4 line ≥70% and zero
penalties. See [line-by-line grade](SELF_GRADE_round2.md). This is an AI
self-grade; human review remains pending. The score is not field validation.

## Rubric lines below full marks

| Line | Award | Unmet part and why it remains | Concrete next action |
|---|---:|---|---|
| 4.1 | 6.5/8 | Initial candidates are partly reconstructed; complete contemporaneous debate records are unavailable. | Bảo/team supplies authentic dated notes if available; preserve the retrospective label otherwise. |
| 4.5 | 4/5 | Simulation component accounting explains numerical shortfalls but does not identify calibrated field causes or justify lower targets. | Collect timestamped trips, speeds, signal phases and depths; freeze a calibration/evaluation protocol before analysis. |
| 3.1 | 1.5/2 | Technical gates pass, but literal main...HEAD includes teammate commits that predate this correction run. | Lead provides demo; review the true PR base/diff. Do not reset main or rewrite historical evidence. |
| 3.5 | 1.5/2 | F3 historical cohorts/truth and F5 timer/workload differ; those before/after rows are descriptive. | Freeze one compatible endpoint/forecast/truth cohort and identical timer boundaries for a separate controlled comparison. |
| 5.1 | 1.5/2 | Executive content is concise, but physical one-page pagination is not verified. | Render using the final course report template and inspect the exported page. |

## External data and model limitations

- **F1 remains partial.** GADM provides a validated 20.697406 km² former-district
  polygon, but the cached OSM roads omit far-east Thanh Đa. Overpass routes and
  the OSM map API failed during acquisition. Refresh both graph tracks when a
  source is available, then rerun topology, containment, golden and full gates.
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

## Original KPI targets remain visible

Travel-time and hazard results are **simulation**; latency is measured locally.
Source: [scorecard](kpi_scorecard.csv), [per-trip component analysis](saving_components.csv).

| KPI | Original target | Current value | Status |
|---|---|---|---|
| ETA MAPE | ≤8% | 10.679933% | NOT MET |
| Travel-time saving | 15–25% | 8.469265%, from 149 paired safe trips | NOT MET |
| Critical trips | 0% | 0/300 in current T-base simulation | NOT MEASURABLE IN SIMULATION for the real-world claim |
| Engine p95 | ≤200 ms | 38.898284 ms, 200 pairs | MET locally |

V3 safely completes 286/300 T-base trips; V1 completes 149/300. Adversarial
V3 MAPE is 26.924286%. Keep these denominators and stress results visible.
No revised target is claimed without a field-calibrated basis.

## Human delivery actions

1. Bảo must personally review the code, reproduce the checks, and rehearse the
   [Vietnamese defense](../DEFENSE_QA_vi.md) and three-minute offline demo.
   The AI declaration remains **Human review pending**.
2. The team lead must create `demo` if it is still absent. The ready
   [PR body](../PR_BODY.md) targets `demo` only; do not substitute `main`.
3. Review the actual PR diff and integration contracts with the team. No
   teammate message or review request is sent automatically by this run.

Branch push and PR status are recorded separately in [progress](../PROGRESS.md).
