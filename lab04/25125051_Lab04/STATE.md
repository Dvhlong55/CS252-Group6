# Lab04 run state — last updated 2026-11-06T14:05:00+07:00 ICT

Branch `docs/lab04-25125051`. HEAD at state update `3428b4ae23f01fa281e6810c6ff222292606d14e`. This hash identifies the observed commit before the state update is committed.

## Full prompt

`lab04/25125051_Lab04/03_development_report/prompts/CODEX_PROMPT_lab04.md`

The copied prompt is present. The active request includes the STATE.md addendum received on 6 November 2026. Deadline is 23:59 ICT on that date.

## Nodes

| Node | Status | Output paths relative to package unless stated | Commit | Acceptance result |
|---|---|---|---|---|
| A | BLOCKED | 03_development_report/evidence/baseline_gate.txt | dcabf06 | 138 tests pass. Strict historical scope audit FAIL on six pre-existing FABDEM/declaration paths. |
| B | IN PROGRESS | 01_source_code/FEATURE_SCOPE.md, feature_files.txt | 3428b4a source baseline | Inventory exists. Archive and ownership verification pending. |
| C | IN PROGRESS | 03_development_report/speckit/m2m8/, prompts/ | historical hashes in artifacts | Retrospective artifacts and prompt copies exist. Final verification pending. |
| D | DONE | 03_development_report/speckit/viewer/ | dcaffa0, 3e2cd17, cdb33a8 | Spec, plan and tasks committed before implementation. |
| E | BLOCKED | 01_source_code/route_demo_viewer/ | dc2d263, 7d99447, dcf4dae, 3428b4a | 34 viewer tests pass. SC-005 retains inherited full-gate failure. |
| F | BLOCKED | 02_screenshots/, 03_development_report/evidence/screenshots.json | 3428b4a | Eight real captures exist. S08 honestly includes strict gate FAIL, so requested all-green acceptance is blocked. |
| G | IN PROGRESS | 03_development_report/diagrams/ | pending documentation commit | Seven Mermaid sources and SVG/PNG renders exist. Final visual/automated verification pending. |
| H | IN PROGRESS | 03_development_report/Lab04_Report_25125051.md and .pdf | pending documentation commit | Draft PDF has 25 pages and 15 image references. Final checklist and visual review pending. |
| I | IN PROGRESS | 05_ai_declaration/; docs/reports/AI_Declaration.md | pending documentation commit | Declaration PDF exists. Human attestation remains blank. Final validation pending. |
| J | TODO | 04_git_logs/ | pending | Final documentation commit and log export pending. |
| K | IN PROGRESS | verify_submission.py, VERIFICATION_REPORT.md | pending | Checker written. Initial run is next. |
| L | TODO | dist/25125051_Lab04.zip; origin branch | pending | ZIP, push and remote demo availability check pending. |
| optional §10 | BLOCKED | separate feat/bridge-elevation only if all gates pass | none | R2 prevents optional gate from opening. |

## R1–R16

| Requirement | Last checker result |
|---|---|
| R1 | NOT RUN |
| R2 | NOT RUN |
| R3 | NOT RUN |
| R4 | NOT RUN |
| R5 | NOT RUN |
| R6 | NOT RUN |
| R7 | NOT RUN |
| R8 | NOT RUN |
| R9 | NOT RUN |
| R10 | NOT RUN |
| R11 | NOT RUN |
| R12 | NOT RUN |
| R13 | NOT RUN |
| R14 | NOT RUN |
| R15 | NOT RUN |
| R16 | NOT RUN |

## Next action

Run `.cache/lab04/venv/bin/python lab04/25125051_Lab04/verify_submission.py`, inspect every result, then complete archive/log generation and PDF review. Preserve R2 FAIL unless a remedy complies with the explicit prohibition on gate or threshold changes.

## Decisions & facts to remember

- Existing work is continued. No fresh feature implementation or phase-history reconstruction is needed.
- Real Spec Kit was initialized in a temporary directory. Its template-shaped outputs were copied into viewer artifacts, with forward spec/plan/tasks commits before implementation. Exact installation output is in `03_development_report/evidence/spec_kit_init.txt`.
- Public API is `smartroute.routing.api.plan_route`. Routing source, truth, goldens and strict gate must match `feat/osm-routing`.
- Demonstration OD is `366419346` to `14086099584`. Hazard edge is `366419346:12437015526:0`, on Đinh Bộ Lĩnh. Flood depth is 0.30 m. Scooter excludes the edge and SUV uses it in retained API evidence.
- Runtime uses `.cache/lab04/venv/bin/python`. Capture command is `.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504`.
- Leaflet assets are local and browser captures block external network requests. Screenshot provenance contains commands, timestamps, HEAD hashes and image hashes.
- The unmodified strict gate passes its test/coverage/performance commands and fails the historical scope audit. Keep this visible in BLOCKERS.md, report, screenshot S08 and verifier R2.
- No callable subagent tools are exposed in this session. Independent reads/checks use parallel shell calls.
- M2/M8 spec/plan/tasks are reconstructed retrospectively. Human review, contribution confirmation and signature remain pending.
- Git log self-reference is handled by exporting before the final log-export commit and identifying that commit in the verification report.

## Zip checkpoint

No delivery ZIP exists yet. Package completion and an early ZIP take priority over optional work. Current strict-gate blocker prevents claiming all acceptance rows pass.
