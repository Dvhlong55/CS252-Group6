# Strict correction log

Baseline: feat/osm-routing at 505fdf743d0870e0af2ff40fbae167106262831e.
Work sequentially: baseline → F1 boundary → F2 KPI framing → F3 independent truth
(parameters committed before results) → F4 graph utility → F5 dynamic I1 → F6 FIFO
arrival-time mode → F7 patterns/decomposition → F8 report/slides → F9 PR → F10
Vietnamese defense → examiner rounds → push. No teammate files or main edits.
The pre-existing shared AI appendix remains untouched, with human review pending.

Truth parameters will be fixed before results are inspected. Historical evidence
is retained under evidence/round0. All original property/safety/performance/golden
counts and thresholds remain. Overall coverage gate is raised to 92%; search,
costs and verify each require 95%. The source baseline for scope auditing is
505fdf7: local main predates existing upstream work and is not modified or reset.

| Task | Status | Commit/evidence | Gate |
|---|---|---|---|
| Baseline | COMPLETE | evidence/baseline_gate.txt; SELF_GRADE_round0.md | Fresh full gate PASS; 88 tests, 94.52%; strict score 43/100 |
| F1 | PARTIAL (external road refresh blocked) | GADM 20.697 km²; boundary_before_after.csv; existing golden unchanged | F1_gate.txt PASS, 91 tests, 94.15% |
| F2 | COMPLETE | kpi_scorecard.csv; kpi_analysis.csv; toy units + CSV assertions | F2_gate.txt PASS, 93 tests |
| F3 | COMPLETE | truth_params.yaml commit 5d0651d before results; rank_stability.csv | F3_gate.txt PASS, 94 tests |
| F4 | COMPLETE after independent-data follow-up | Microsoft building centroids: 600 points/300 OD; origins frozen in 5b8daf5 | final_buildings_gate.txt PASS, 117 tests |
| F5 | COMPLETE | dynamic_i1_summary.csv; 50 changed-overlay oracle pairs | F5_gate.txt PASS, 97 tests |
| F6 | COMPLETE | temporal.py proof; 300 properties; full graph FIFO; 500 TD safety; 200 TD perf | F6_gate.txt PASS, 104 tests, 93.89% |
| F7 | COMPLETE | graph_patterns.csv/png; layer contracts; both Mermaid renders | F7_gate.txt PASS, 108 tests |
| F8 | COMPLETE | CSV-generated report, 1435 prose words, max 25-word sentence; ten slides | F8_gate.txt PASS, 110 tests |
| F9 | COMPLETE | 57 lines; five commands; eight gate rows; teammate links | F9_gate.txt PASS, 111 tests |
| F10 | COMPLETE | 25 Vietnamese questions, ten hardest; real-cache 3-minute demo and saved outputs | F10_gate.txt PASS, 113 tests |
| Grade | COMPLETE | SELF_GRADE_round0.md → round1.md → round2.md: 43 → 89 → 96 | score bar met; every C2/C4 line ≥70%; zero penalties |
| Ship | COMPLETE: authorized fallback | a274328 pushed; strict_release_2026-11-02.md; demo absent; PR_BODY.md ready | remote SHA verified; no PR/main/merge action |

F1 (2026-11-01): Preserve the pre-existing acceptance test; implement validated
GADM boundary after both geocode and Overpass routes failed. Rebuild both tracks
from cached raw OSM, clip to a projected 400 m buffer minus GADM opposite-bank
districts, retain largest SCC. Buffer keeps local detours and junction context;
the mask prevents crossing into Thảo Điền/Thủ Thiêm. No golden regeneration.
Existing fallback tests were migrated to authoritative-provenance/strict-area
checks and exact per-node polygon containment; obsolete bbox-coordinate assertions
were replaced, not loosened. All numeric performance/property gates unchanged.
Fresh /tmp/smartroute-strict installed from requirements.txt; F1 gate passed.
External gap: main Overpass returns 406/502, Kumi 429, private.coffee times out
with a meaningful project User-Agent. OSM map API fails DNS. Cached query omits
far-east Thanh Đa; no independent river-water geometry acquired. Do not claim
full district road coverage. GADM opposite-bank exclusion is the current mask.
Historical main...HEAD includes upstream teammate work predating this task;
2c06742...working-tree audit confirms this run changes only permitted paths.

F2: acceptance tests fail first, then split trip/edge counts, explicit completion
rates and CSV-verified report claims. Savings 11.041%, MAPE 11.003%: NOT MET.
Zero simulated critical trips does not validate the real-world safety KPI.
Per-trip paired censoring and route-distance analysis replace unsupported claims.

F3: tests written before evaluator; independent config identity/reproducibility
and >=95% speed perturbation pass. Three regimes × three families × fifty OD ×
two vehicles. Rank uses safe completion, critical trips, then MAPE, explicitly.
Adversarial V3 has 1 critical trip/300 and 26.513% MAPE; report this failure of
unconditional safety rather than changing parameters. F2 tables retained.

F4: building/land-use downloads failed (Overpass 406/502, Kumi timeout, NCHC
DNS); cached raw road responses contain neither tag. Use explicitly labelled
30 m residential-road corridor proxy, never call it building/residential-land-use
coverage. Same 600 points for both tracks; snap, reachability, common-pair ETA/
distance, isolated RSS/load and latency measured. Required external sample remains
unmet; human must provide a cached building/land-use extract and rerun this test.

F5: I1-dynamic rebuilds weighted directed keyed choices and removes infinity
inside each query timer. Overlay, vehicle and departure vary; all 50 queries match
I2/I3. Cached I1 wins static query latency; custom A* wins changing-context
end-to-end latency. No claims that NetworkX inherently cannot implement these features.

F6: exact monotone upper envelope for immutable step forecasts plus hourly
congestion, with horizon failure closed. Infinity persists until a fresh request.
Unknown continuous feeds/bridges are rejected; snapshot remains default. TD
alternatives are deferred because penalized objectives need richer temporal labels.
S2 simulation: snapshot 50/100 completed, TD 100/100; both return zero unsafe
routes. First benchmark attempt found list edge keys; tuple fix plus end-to-end
regression passed. Failed log retained in F6_gate_attempt1.txt.

F1 follow-up: an audit found 670 car-permitted edges whose cached OSM ways
said motorcar=no/private. The ad-hoc cache rebuild had omitted this tag. Added
--from-osm-response to the normal builder so network/cache acquisition share
all tag configuration; regression tests failed before the fix and pass afterward.
Both tracks rebuilt. Earlier CSV/performance evidence is retained under
evidence/before_access_fix. Truth parameters and all golden records unchanged.
F1_access_gate.txt PASS: 106 tests; no outside-scope files changed.

F7: graph distributions, unbuffered-polygon signal density, keyed parallel pairs
and car exclusions exported with a chart. Decomposition/sequence diagrams map
source files, units, layers and snapshot/TD branches. Mermaid CLI 12.0.0 parsed
and rendered both offline; SVGs and chart visually inspected. Syntax fallback
remains available when the optional renderer is absent.

F8: fixed six-part structure for each pillar; executive scorecard and three
headline results; independent truth/cohort caveats and eight actionable limits.
Report generation refreshes tables from CSV after every benchmark. Permanent
coverage.json and quality_metrics.csv replace stale manual metrics. Ten slides
pass the 40-word bound and all evidence links resolve. Before/after lineage
explicitly marks missing original measurements instead of inventing them.

F9: compact PR body preserves attribution, demo-only target, all six teammate
contracts, limitations and pending human review. Small F8 follow-up makes the
search repetition explicit and adds the measured penalty/Yen decision table.
Report remains 1456 prose words, maximum sentence length 25.

F10: real-cache scooter/SUV replay uses the same simulated 0.32 m edge; the
scooter detours and SUV traverses it. A predecessor-origin forecast appears
before entry: snapshot refuses its candidate, TD returns a verified detour.
The demo blocks networking and saves both transcripts plus a CSV manifest.
Vietnamese notes contain 25 evidence-linked answers including ten hardest
questions. Human review remains explicitly pending; no teammate declaration edited.

Examiner round1: fresh disk audit gives 89.0/100; C4.5 is below the 70% floor.
Next corrections follow the top losses: component attribution, numeric baseline
replay, explicit candidate provenance, same-cache loader comparison, sequence dispatch.
External residential/river/road acquisition gaps remain disclosed, not waived.

Round2 corrections (before re-grading): independent truth now exposes drive,
signal and hazard components without changing any of the 2700 original scenario
rows' fields. Worst cases use the largest measured component discrepancy; paired
savings reconcile exactly to their driving/signal/flood contributions. Truth YAML
is unchanged. Full-graph speed perturbation coverage extends the fixture check.
Same-cache loader workers compare semantic fingerprints in separate processes.
Round0 graph objects are replayed on the same 600 points; the actual round0 API
is replayed on current forecasts and matches current snapshot results. Numeric
before/after rows distinguish descriptive comparisons from controlled replays.
Candidate provenance is explicitly retrospective; its deduction is retained.
Sequence dispatch is restored and rendered. A later building-source retry still
timed out after 20 seconds; F4's external-data limitation remains.
round2_gate.txt passed (116 tests); a final full gate follows the additional
full-graph independence assertion and final evidence/provenance updates.

F4 follow-up (2026-11-02): Microsoft public footprint catalog succeeded where
Overpass queries failed. Builder CLI --refresh-origins produced600 seeded
centroids from36536 valid buildings; two invalid polygons excluded. The independent
sample and full CDLA agreement were frozen in a dedicated commit before access
results were inspected. Seed42/count600 remain unchanged; no road-conditioned
selection. Archived proxy results remain visible. Current docs now distinguish
imagery footprints from surveyed entrances and travel demand. Final gate pending
this data-source improvement; simulation truth outcomes are expected unchanged.

Final building-data gate PASS:117 tests; overall93.425%, search97.059%,
costs97.500%, verifier95.946%; all performance/safety gates pass. The600
independent centroids give G-B91.333% within50m versus G-A51.500%; both
reach284/300 pairs within the300m snap limit. Truth parameters, all60 goldens
and every original scenario outcome remain unchanged. Proceed to fresh examiner
round2; no final score has been asserted before the fresh read.

Examiner round2 (2026-11-02): re-read current files from disk after the user's
explicit resume. Score 96/100: C1=5, C2=35, C3=9, C4=37.5, C5=9.5; no penalties.
The increases are justified by 5b8daf5/304e71a: restored sequence dispatch
(2.5,+0.5), component categories (3.4,+1), numeric baseline controls (3.5,+1),
independent building sample (4.2,+1.5), same-graph loader control (4.3,+1.5),
and per-trip KPI attribution (4.5,+1.5). No implementation changed during grading.
Retain deductions for candidate provenance, historical scope, descriptive
before/after comparisons, incomplete field attribution and unverified pagination.
All C2/C4 lines exceed 70%; the score stop rule is satisfied. REMAINING_GAPS.md
preserves F1's missing road/water data and both unmet original simulation KPIs.

Direct audit in round2_audit.json rechecks 2700 rows/54 balanced cells, all old
scenario fields, component sums/category counts, 100 legacy API replays, identical
loader semantics, frozen truth/60 goldens/archives, and the actual-run scope.
The complete 117-test final_buildings gate remains applicable to unchanged code;
this evidence audit does not claim a new full gate or fresh performance timings.
Eight existing documentation, defense-link and scorecard checks passed again;
see round2_delivery_checks.txt. No new test or relaxed assertion was introduced.

Shipping (2026-11-02): pushed feat/osm-routing from505fdf7 to a274328;
independent ls-remote matched a274328a7c4a092d84f0197c2ee3e4aae8e597fc.
The same successful remote query returned no demo branch. Use the authorized
PR-body fallback; Bảo/team lead must create demo before a PR can be opened.
No main/teammate edits, merge or unsolicited messages. This follow-up commit
records the verified delivery; final tip verification follows its own push.

## Lab04 baseline audit - 6 November 2026

A fresh environment and detached `dcabf06` checkout ran the unchanged strict gate.
All 138 offline tests, performance tests, Ruff, formatting, mypy and coverage
thresholds passed. The historical scope audit failed on pre-existing FABDEM
files under `data/elevation/`, `requirements-elevation-download.txt` and the
appended `docs/reports/AI_Declaration.md`. The gate compares against `2c06742`
and excludes these paths. No gate, threshold or routing implementation was
changed. Lab04 records this acceptance blocker in
`lab04/25125051_Lab04/BLOCKERS.md` with the complete baseline log.

## Lab04 R2 scope reconciliation - 6 November 2026

The historical scope audit rejected six paths introduced after its `2c06742`
baseline. Its executable checks passed, but the path policy still described the
earlier fix-and-selfgrade round. The authorized follow-up reconciles that policy
with the committed FABDEM increment.

`git show --stat 08338a9 dcabf06` establishes that `08338a9` introduced
`data/elevation/FABDEM_license.txt`, `data/elevation/FABDEM_readme.txt`,
`data/elevation/binh_thanh_fabdem.meta.json`,
`data/elevation/binh_thanh_fabdem.tif` and
`requirements-elevation-download.txt`. Commit `dcabf06` normalized the readme.
`git log -p 2c06742..HEAD -- docs/reports/AI_Declaration.md` and byte-prefix
checks establish append-only declaration additions in `5bafa43`, `08338a9`
and `8193f8d`. The complete evidence is in
`lab04/25125051_Lab04/03_development_report/evidence/r2_provenance.txt`.

Exactly these six filenames join the existing allow-list. The path predicate
is extracted into `paths_outside_scope` for two regression tests covering the
six exceptions, an unrelated teammate path and near-match filenames. The
historical baseline, commands, test selection, coverage minima, per-module
requirements, performance limits, truth parameters and golden records are
preserved. No threshold changed. Existing tests remain intact, and the two new
regression tests increase the collected suite naturally.

The full routing gate is rerun in the same disposable feature checkout used for
the original evidence, with the committed reconciliation files overlaid. The
Lab04 viewer suite is run separately in the submission checkout. Gate provenance
records the base commit, overlay commit and checked file hashes. The submission
verifier will validate the gate's syntax against the baseline plus this exact
allow-list extraction, alongside its routing-source, truth and golden checks.
