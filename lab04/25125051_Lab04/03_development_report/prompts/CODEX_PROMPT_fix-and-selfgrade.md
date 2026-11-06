Date: 2026-11-01
Phase: F1-F10 correction and self-grade
Outcome commits: 245615f 34e0c40 2bddae8 4aa599b 64e1f98 1d55b36 d26e4e3 a274328

# CODEX PROMPT — SmartRoute M2/M8: fix, re-test and self-grade under a strict rubric

> Paste everything below this line into OpenAI Codex, opened at the root of the local clone `CS252-Group6`, branch `feat/osm-routing` already checked out. Give it workspace-write access and network access (needed for geocoding / boundary download). It is designed to run once, autonomously, to completion.

---

## 0. Mission and operating rules

You are a senior engineer **and** a hostile external examiner, alternating between the two roles. The branch `feat/osm-routing` already contains a working M2 (OSM graph of Bình Thạnh) + M8 (deterministic Dijkstra/A* routing) deliverable for a university Computational Thinking course project (SmartRoute). An external review found concrete weaknesses. Your job:

1. **Fix** every issue in §3 (tasks F1–F10).
2. **Re-test** everything (full quality gate, §5).
3. **Self-grade** against the strict rubric in §6, as an examiner who wants to find reasons to deduct points.
4. **Loop**: if the score is below the bar in §7, write down what lost points, fix it, re-test, re-grade. Repeat until the bar is met or the stop rule in §7 fires.

Work autonomously and sequentially. Do not ask for confirmation between steps. Stop and ask the human **only** if: git push fails on auth; a fix would require editing teammates' files or `main`; or a required external data source is unreachable by every route listed in its task (then document and continue with the rest).

### Integrity rules (violating any of these makes the whole run a FAIL, regardless of score)
- **Never weaken a test, gate, threshold or assertion** to get green. No deleting, skipping, `xfail`, loosening tolerances, or reducing example counts (Hypothesis ≥ 300, safety sweep ≥ 500, perf OD pairs ≥ 200, golden ≥ 60).
- **Never tune the simulation to flatter the model.** Benchmark parameters for the "truth" side must be fixed *before* looking at results, written in `benchmarks/routing/truth_params.yaml`, and committed in a separate commit **before** the commit that adds the results. Do not change truth parameters after seeing results unless you document why in `DECISIONS.md` and keep the old results table next to the new one.
- **Never inflate the self-grade.** Every point awarded must cite a file path + line/section or a CSV row as evidence. A criterion with no evidence scores 0. When unsure between two scores, take the lower one.
- **Never present simulation as real-world measurement.** Every table derived from simulation is captioned "simulation".
- **Never claim a KPI is met unless the number in the CSV meets it.** Reframing a KPI is allowed only by keeping the original target visible, stating the measured value, and giving a reasoned revised target with its justification.
- Golden regression records may be regenerated **only** with `--update-golden`, and only if a change is intentional; the commit message must list which records changed and why.
- Do not touch `main`, do not merge, do not edit teammates' modules.

## 1. Context (what the project is and what exists)

- Course: CSC10014 Computational Thinking (VNU-HCM University of Science). Group 6, project **SmartRoute**: route that minimizes real urban travel time in HCMC (signals, flooding from rain + tide, road works) while **never** traversing an edge whose water depth exceeds the vehicle's safe clearance H_safe. Pilot area fixed to **Bình Thạnh**.
- This branch is team member **Thái Bảo**'s module: M2 (graph) + M8 (routing & verification). Deadline for the PR: **Thursday 2026-11-05 23:59 ICT**, PR into branch `demo` (which does not exist yet; never fall back to `main`).
- Existing layout (verify, do not restructure): `src/smartroute/routing/` (types, config, stubs, costs, adapters, search, verify, alternatives, api, cli, graph_builder, optimized), `tests/routing/`, `benchmarks/routing/run_benchmarks.py`, `data/graphs/binh_thanh.graphml.gz` (+ `_drive` variant, meta JSON), `docs/routing/` (REPORT_graph_routing.md, DEFENSE_QA_vi.md, INTEGRATION.md, INTEGRATION_NOTES.md, DECISIONS.md, PROGRESS.md, PR_BODY.md, README.md, evidence/).
- Current state: 88 tests pass, 94.52% coverage, A* V3 p50 27.6 ms / p95 80.3 ms on 200 OD pairs, graph load 1.41 s, peak RSS 293.5 MiB, 500-case safety sweep with 0 violations.
- Agreed formulas (must stay exact): `W_eff = Length/(Speed_base × CF(t)) + d_signal + ΔW_hazard` (seconds, CF ∈ (0,1]); `d_signal = R²/(2C) × CF` (R=90, G=30, CF=1.2 → 40.5 s); flood tiers: H < 0.05 → no penalty; 0.05 ≤ H ≤ H_safe → `W_base × [1 + 2.0 (H−0.05)/(H_safe−0.05)]`; H > H_safe → ∞; H > 0.50 → ∞ for all; CLOSED → ∞; H_safe = 0.20 / 0.25 / 0.30 / 0.50 m (scooter / sedan / manual motorbike / SUV); worked example 96 s, 0.30 m, H_safe 0.50 → 202.67 s.
- Team KPIs from the group report: ETA error (MAPE) ≤ 8%; 0% critical hazard encounters; 15–25% average travel-time saving vs shortest-path routing; engine latency (we set p95 ≤ 200 ms).

### Project grading rubric (the course's official weights)
| Criterion | Weight | What strong work shows |
|---|---|---|
| C1 Problem definition & context | 5% | Clear input, output, boundary, context, measurable metrics |
| C2 Decomposition, Pattern Recognition, Abstraction, Algorithm Design | 35% | Explicit application of each pillar to this problem, with diagrams and pseudo-code |
| C3 Testing & Evaluation | 10% | Balanced benchmark, meaningful metrics, error analysis, regression testing, before/after |
| C4 Level of complexity of YOUR CT | 40% | Per pillar: the hard problem, initial candidate solutions, why one was picked and others rejected, trade-offs, iterative refinement with benchmark evidence per iteration |
| C5 Report, demo & presentation | 10% | Professional delivery, smooth demo, Q&A readiness |

## 2. Phase 0 — Baseline (do first, change nothing)
1. `git status` clean; `git log --oneline -20`; create a working log `docs/routing/FIX_LOG.md`.
2. Recreate a fresh virtualenv from the dependency file; run the full gate (§5). Save the output to `docs/routing/evidence/baseline_gate.txt`.
3. Run the self-grade (§6) **once on the current state**, honestly, and save it as `docs/routing/evidence/SELF_GRADE_round0.md`. This is the "before" score. (The external reviewer estimated ≈ 79/100; your strict rubric will likely give less. That is expected.)

## 3. Fix tasks (do in this order; one commit per task, conventional messages)

For each task: write/extend the acceptance tests first, implement, run the task's tests + full gate, commit, append a line to FIX_LOG.md.

### F1 — Correct pilot boundary (C1, C4)
- **Problem:** the graph uses a fallback bbox (~30.2 km² + 400 m buffer) because geocoding failed; the real former Bình Thạnh district is ≈ 20.8 km² and the bbox spills across the Saigon river (Thảo Điền / Thủ Thiêm) and into Phú Nhuận.
- **Do:** obtain the former-district polygon by trying, in order: (1) `osmnx.geocode_to_gdf` with "Quận Bình Thạnh, Thành phố Hồ Chí Minh, Việt Nam" and "Binh Thanh District, Ho Chi Minh City, Vietnam"; (2) Overpass query for the boundary relation (current or historic, `admin_level=6`, name "Quận Bình Thạnh"/"Bình Thạnh"); (3) GADM 4.1 Vietnam level-2 boundaries (`VNM_2`, NAME_2 "Bình Thạnh", NAME_1 "Hồ Chí Minh"). Validate: area 18–23 km², centroid within 1.5 km of (10.81 N, 106.71 E), polygon entirely west/north of the Saigon river main channel. Rebuild both graph tracks clipped to polygon + 300–500 m buffer (keep the buffer, document why), keep largest SCC, regenerate fixture only if needed.
- **If all sources fail:** keep the bbox, but clip off the east bank of the Saigon river using OSM `waterway=river`/`natural=water` geometry, rename everything to "Bình Thạnh pilot extent (approximate)" consistently, and score C1 accordingly (capped, see §6).
- **Tests:** meta records `area_method` ∈ {geocode, overpass, gadm, bbox_clipped}; area and centroid checks; no node east of the river channel; graph still strongly connected; all previous graph invariants pass; perf gate still passes.
- **Evidence:** updated `graph_extent.png` showing polygon, buffer and graph; `graph_summary.csv` before/after row.

### F2 — Honest KPI framing and a proper headline (C1, C3, C4)
- **Problem:** measured saving vs V1 is 5–10% (target 15–25%), V3 MAPE 9.9–12.5% (target ≤ 8%); the report does not confront this; the real strength (safety + completion) is under-sold; the `critical` column mixes units (121 on 100 trips).
- **Do:** add a **KPI scorecard** table to the report: KPI · original target · measured (with CSV source) · status (MET / NOT MET / NOT MEASURABLE IN SIMULATION) · explanation · revised target if justified. Split `critical` into `critical_trips` (trips with ≥ 1 critical edge) and `critical_edge_encounters`. Add `completion_rate` and `safe_completion_rate` columns. Make the headline the safety/completion result **only if** the numbers support it. Analyse *why* saving is below target (e.g., Bình Thạnh grid density, simulated congestion amplitude, censoring of unsafe V1 trips) using the per-trip CSV, not speculation.
- **Tests:** a test that parses the scorecard and checks each "MET" claim against the CSV (fails if any MET is false); unit test for the new columns on a toy scenario.

### F3 — Independent ground truth + sensitivity analysis (C3, C4)
- **Problem:** the simulated truth shares speed tables and flood-tier structure with V3, so V3 is graded by its own assumptions.
- **Do:** create `truth_params.yaml` (commit it alone, first) defining at least **three truth regimes independent of the routing config**: (T-base) current; (T-perturbed) every speed, signal R/G, congestion amplitude and flood depth multiplied by an independent seeded factor ∈ [0.8, 1.2] per edge/node; (T-adversarial) truth speeds drawn from a different distribution family and flood depths with ±0.05 m Gaussian error, so V3's tier boundaries are sometimes wrong. Re-run S1–S3 under all regimes. Report V3's metrics per regime and the **rank stability** of V1/V2/V3. Report how many V3 routes hit a critical edge under T-adversarial (this may be > 0; report it honestly and connect it to the +5 cm margin experiment).
- **Tests:** truth and routing configs share no object identity; regimes are reproducible with seed 42; a test proves T-perturbed differs from routing speeds on ≥ 95% of edges.

### F4 — Make the G-A vs G-B comparison prove something (C2, C4)
- **Problem:** G-B (motorbike-aware, 15.9k nodes) vs G-A (drive, 6.4k nodes) only shows mean ETA 638 vs 637 s, which proves nothing.
- **Do:** measure what G-B is for: (a) % of a seeded sample of ≥ 300 realistic origins/destinations (random points on residential land use or building centroids inside the polygon) that snap within 50 m / 100 m; (b) mean snap distance; (c) % OD pairs reachable for a motorbike; (d) ETA and distance on pairs where both succeed; (e) memory/latency cost of the larger graph. State the trade-off and the decision with numbers.
- **Tests:** snapping metric function unit-tested on the fixture; benchmark output schema test.

### F5 — Fair I1 comparison (C4)
- **Problem:** I1 (networkx static, 4.4 ms) beats our A* (26 ms) because I1 excludes the cost of rebuilding weights when the overlay / vehicle / departure changes.
- **Do:** add I1-dynamic: per query, rebuild a weighted networkx view for the current overlay + vehicle (removing ∞ edges) and then run networkx; measure end-to-end. Add a scenario where the overlay changes every query. Report when each approach wins and why we keep the custom core (correctness features: per-vehicle ∞, arrival-time callables, keyed parallel edges, verifier), with numbers.
- **Tests:** I1-dynamic returns identical costs to I2/I3 on 50 seeded pairs.

### F6 — Arrival-time (time-dependent) mode that is FIFO-safe (C2, C4)
- **Problem:** V3 evaluates costs at the departure snapshot, which is the original report's stated limitation.
- **Do:** implement `V3-TD`: costs evaluated at the estimated arrival time, using a **FIFO-enforced** hazard/congestion function (e.g., monotone envelope / "waiting is allowed" transformation so that t + w(t) is non-decreasing; document the method). Keep V3 snapshot as default for the demo unless V3-TD passes all gates. Benchmark V3 vs V3-TD on S2 with a flood that starts/recedes mid-trip.
- **Tests:** `check_fifo` passes for V3-TD on the full graph sample; a constructed case where V3 (snapshot) routes into a flood that appears before arrival while V3-TD avoids it; Hypothesis property that V3-TD costs ≥ free-flow lower bound (A* consistency still holds); safety sweep re-run in TD mode with 0 violations.

### F7 — Pattern Recognition and Decomposition depth (C2)
- **Do:** in the report, add (a) a **decomposition diagram** (Mermaid) of M2/M8 sub-modules with data contracts and update-frequency layers; (b) a **Pattern Recognition** subsection backed by data from the graph: distribution of highway types, % edges missing `maxspeed` (33,732 of 35,813 per meta), signal-node density per km², parallel-edge counts, degree distribution, and which design decisions each pattern drove; one chart.
- **Tests:** a doc-check test that all Mermaid blocks parse (use `@mermaid-js/mermaid-cli` if available, else a syntax check script) and all evidence links in the report resolve to existing files.

### F8 — Report rewrite for graders (C2, C4, C5)
- **Do:** rewrite `REPORT_graph_routing.md` for a lecturer reading quickly: ≤ 3,500 words of prose (tables/code excluded), sentences ≤ 30 words, no hedge-stacking. For **each** pillar use the fixed structure: *Hard problem → Candidate solutions at the start (≥ 2) → Decision and why the others were rejected → Trade-off in numbers → Iterations with evidence (table/chart) → What we would do next.* Add a one-page executive summary at the top with the KPI scorecard (F2) and the 3 strongest numbers. Keep every number traceable to a CSV row (link it).
- Also produce `docs/routing/SLIDES_outline.md`: 8–10 slides (title, problem, 4 pillars, iterations chart, safety demo, KPI scorecard, limitations, Q&A backup), each with ≤ 40 words and the evidence file it shows.

### F9 — PR body that fits on one screen (C5)
- **Do:** rewrite `PR_BODY.md` to ≤ 60 lines: required attribution/summary, what changed, how to run (5 commands max), gate results (one table ≤ 8 rows), integration notes per teammate (one line each, link INTEGRATION.md), known limitations (≤ 5 bullets), checklist. Move all big tables to the report and link them.

### F10 — Defense readiness (C5)
- **Do:** update `DEFENSE_QA_vi.md` (Vietnamese) with answers that reflect F1–F6 (boundary source, KPI shortfall and why, independent truth, I1 fairness, TD mode, why ∞). Add the 10 hardest questions an examiner would ask after reading the new report, with 2–4 sentence answers and the evidence file. Add a scripted 3-minute demo: scooter vs SUV through the same 0.32 m flood, then a mid-trip flood with V3 vs V3-TD.
- **Do not** write anything claiming Bảo has reviewed the code; leave the AI-usage declaration's human-review line explicitly pending.

## 4. Constraints
- Python version and tooling as already in the repo (ruff, mypy, pytest, pytest-cov, hypothesis). Add dependencies only if needed (e.g., `geopandas` is already pulled by osmnx), with lower bounds.
- Runtime must stay offline: any new boundary/graph data is downloaded by the builder CLI and committed (gzip, ≤ 25 MB each); tests never touch the network.
- Determinism, safety invariant, statuses and public API of `plan_route` must not break (additive changes only). Existing teammates' bridge names in INTEGRATION.md stay valid.
- Performance gates stay: A* V3 p50 ≤ 50 ms, p95 ≤ 200 ms, load ≤ 3 s, RSS ≤ 500 MiB; V3-TD must meet p95 ≤ 300 ms or it is not offered as default.

## 5. Quality gate (run after every task and at the end; all must pass)
```bash
ruff check src/smartroute/routing tests/routing benchmarks/routing
ruff format --check src/smartroute/routing tests/routing benchmarks/routing
mypy src/smartroute/routing
pytest -m "not network" --cov=smartroute.routing --cov-report=term-missing --cov-fail-under=92 -q
pytest -m perf -q
python -m smartroute.routing.cli --from '10.8016,106.7110' --to '10.7950,106.7218' --vehicle SCOOTER_AUTO --model V3
python benchmarks/routing/run_benchmarks.py --seed 42      # must finish < 15 min, regenerates all evidence
git diff --stat main...HEAD -- . ':!src/smartroute/routing' ':!tests/routing' ':!benchmarks/routing' ':!docs/routing' ':!data/graphs'   # only dependency/packaging files may appear
```
Coverage gate is raised from 90% to **92%** overall; `search.py`, `costs.py`, `verify.py` each ≥ 95%.

## 6. Strict self-grading rubric (100 points)

Grade as an examiner who is paid per deduction. For every line: award points only with cited evidence (path + section/line or CSV row). Missing evidence = 0 for that line. Ties go down. Record the result in `docs/routing/evidence/SELF_GRADE_roundN.md` using the template in §6.6.

### 6.1 C1 Problem definition (5)
| # | Requirement (all must hold for full points) | Pts |
|---|---|---|
| 1.1 | Input, output, statuses, units stated in one place, consistent with code signatures (check `api.py`) | 1 |
| 1.2 | Pilot boundary from an authoritative polygon (geocode/Overpass/GADM) with area 18–23 km² recorded in meta; **if bbox_clipped, max 0.5 for this line** | 1.5 |
| 1.3 | Non-goals explicit (≥ 4) and consistent with the group report | 0.5 |
| 1.4 | KPI scorecard present; every KPI has target, measured value, CSV source, honest status | 2 |

### 6.2 C2 Four pillars (35)
| # | Requirement | Pts |
|---|---|---|
| 2.1 | Decomposition: Mermaid diagram of sub-modules + contracts + update-frequency layers; each sub-module maps to a source file | 6 |
| 2.2 | Pattern Recognition: ≥ 5 data-backed patterns from the actual graph/feeds, each linked to a design decision; ≥ 1 chart | 7 |
| 2.3 | Abstraction: G=(V,E,W(t)) defined with units; explicit list of what is dropped (≥ 4 items) and the consequence of each; ∞ vs finite penalty argued with the counterexample | 7 |
| 2.4 | Algorithm design: pseudo-code for search, verifier, alternatives, TD mode; admissibility/consistency argument; FIFO argument; complexity stated | 9 |
| 2.5 | Flowchart + sequence diagram render (Mermaid parse check passes) and match the code paths | 3 |
| 2.6 | Prose quality: ≤ 3,500 words prose, sentences ≤ 30 words (measure with a script; > 5% of sentences over 30 words → 0 for this line) | 3 |

### 6.3 C3 Testing & Evaluation (10)
| # | Requirement | Pts |
|---|---|---|
| 3.1 | Gate green from a fresh venv; coverage ≥ 92% (and ≥ 95% on search/costs/verify) | 2 |
| 3.2 | Oracle property tests ≥ 300 examples; golden ≥ 60; safety sweep ≥ 500 with 0 violations (snapshot **and** TD) | 2 |
| 3.3 | Balanced benchmark: 3 scenario families × ≥ 50 OD × 2 vehicles × 3 truth regimes | 2 |
| 3.4 | Error analysis: worst-10 per model with a categorized root cause (not free text only) and counts per category | 2 |
| 3.5 | Before/after tables for every fix that changed numbers (F1, F3, F4, F5, F6), with round0 vs final | 2 |

### 6.4 C4 Complexity of CT (40)
| # | Requirement | Pts |
|---|---|---|
| 4.1 | For **each** pillar: hard problem, ≥ 2 initial candidates, decision, rejected options with reasons | 8 |
| 4.2 | ≥ 5 split → debate → select comparisons, each with measured numbers (G-A/G-B on coverage, Dijkstra/A*, I1-dynamic vs custom, ∞ vs penalty, penalty vs Yen, snapshot vs TD) | 8 |
| 4.3 | Iterations with evidence: V1→V2→V3(→V3-TD) and I1→I4 and loader before/after, each with a table or chart and the reason each iteration was needed | 8 |
| 4.4 | Independence of evaluation: results under T-perturbed and T-adversarial, rank stability reported; conclusions hold or are revised honestly | 6 |
| 4.5 | KPI confrontation: shortfalls explained with data from per-trip CSV, not speculation; revised targets justified | 5 |
| 4.6 | Reasoning types (deductive, inductive, abductive, deontic, probabilistic, temporal) each tied to a concrete code/report location | 3 |
| 4.7 | Limitations: ≥ 6 specific limitations each with its impact and a concrete next step | 2 |

### 6.5 C5 Report, demo, presentation readiness (10)
| # | Requirement | Pts |
|---|---|---|
| 5.1 | Executive summary ≤ 1 page with the 3 strongest numbers and the KPI scorecard | 2 |
| 5.2 | PR body ≤ 60 lines and complete per F9 | 2 |
| 5.3 | Slides outline 8–10 slides, ≤ 40 words each, every slide linked to evidence | 2 |
| 5.4 | Demo scripts run offline end-to-end and their outputs are saved (`demo_*.txt`) | 2 |
| 5.5 | Vietnamese defense notes cover ≥ 25 questions incl. the 10 hardest, each with evidence link | 2 |

### 6.6 Mandatory caps and penalties (apply after summing)
- Any integrity rule (§0) violated → total = 0, run FAIL.
- Any "MET" claim not supported by its CSV → −10 and C1.4 = 0.
- Any broken evidence link in the report → −1 each (max −5).
- Perf, determinism or safety gate failing → C3 capped at 4/10.
- Pilot boundary still bbox (not even clipped) → C1 capped at 2.5/5.
- Teammate files or `main` modified → total capped at 50.
- The human-review line of the AI declaration claims a review happened → −10.

### 6.7 Self-grade template (per round)
```
# Self-grade round N — <date/time>
Total: XX.X / 100   (C1 x/5, C2 x/35, C3 x/10, C4 x/40, C5 x/10)   Penalties applied: ...
| Line | Pts awarded / max | Evidence (path#section or CSV:row) | Why not full marks |
...
Top 5 point losses and the planned fix for each:
1. ...
Delta vs previous round: +/−X.X (which lines changed)
```

## 7. Loop and stop rule
- **Bar to stop:** total ≥ **90/100**, **and** no line in C2/C4 below 70% of its max, **and** zero penalties.
- After each round: fix the top point losses (highest points first), re-run the gate (§5), regenerate evidence, re-grade into a new `SELF_GRADE_roundN.md`.
- At the start of every grading round, re-read the files from disk (do not grade from memory) and switch explicitly to examiner mode.
- **Stop rule:** stop after the bar is met, or after **5 rounds**, or when two consecutive rounds improve by < 1 point (diminishing returns). In the last two cases, write `docs/routing/evidence/REMAINING_GAPS.md` listing every unmet line, why it could not be met, and what a human must do.
- Never raise a score without a code/doc change that justifies it; FIX_LOG.md must show the change for every increase.

## 8. Ship
1. Conventional commits (`fix:`, `feat:`, `test:`, `docs:`, `perf:`), one or more per task; `truth_params.yaml` committed before its results.
2. `git push origin feat/osm-routing` (retry only on network errors).
3. If branch `demo` exists on origin, open a PR into `demo` with `PR_BODY.md`. If it does not, do **not** target `main`; leave `PR_BODY.md` ready.
4. Final message (concise): round0 score → final score per criterion, gate results, the KPI scorecard, list of remaining gaps, and the reminder that Bảo must personally review the code, rehearse the defense notes, and ask the team lead to create `demo`.

## 9. Begin
Start Phase 0 now.
