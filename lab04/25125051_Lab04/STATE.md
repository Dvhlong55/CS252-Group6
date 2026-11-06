# Lab04 run state - updated 2026-11-06T16:12:36+07:00 ICT

Branch `docs/lab04-25125051`. Observed HEAD `9e0022e5f574ddb28826d5b808e4ce3ae6964fb7` before the delivery-only commit. Follow-up deadline is 22:30 ICT on 6 November 2026. Course submission closes at 23:59 ICT.

## Active request and resume instructions

Read `03_development_report/prompts/CODEX_PROMPT_lab04_team-task.md` and continue at the first incomplete T-node in the team task alignment section. The R2 follow-up is complete and remains archived in `03_development_report/prompts/CODEX_PROMPT_lab04_fix-R2.md`. The original prompt is retained in `03_development_report/prompts/CODEX_PROMPT_lab04.md`. The prior package checkpoint is `d13ccce`, whose original state remains in Git history. The original blocker text is retained under `### Original record` in BLOCKERS.md.

## Current evidence

- Gate fix `d686502` adds six exact filenames and a pure path predicate with two regression tests. Provenance is in `evidence/r2_provenance.txt` under the development report.
- Full routing gate exit 0, 140 offline tests, two performance tests and 92.96% total coverage. The viewer suite passes 34 tests. Evidence commit `6cdca20` retains the earlier failed output separately.
- `r2_gate_integrity.json` confirms every other gate statement matches the baseline AST. R3 requires routing source, truth and goldens to match `feat/osm-routing` and the gate to equal the exact authorized fix commit.
- Gate execution follows the existing disposable feature-checkout method. `run_r2_gate.py` overlays committed files and records source/output hashes in `r2_gate_provenance.json`. The Lab04 package is verified separately by `verify_submission.py`.
- S08 was recaptured using the existing Pillow terminal renderer with actual full-gate PASS and freshly rerun viewer output. Capture metadata has its command, time, observed HEAD and SHA-256.
- Human review, contribution confirmation, signature and date await Bảo. The optional bridge/tunnel phase is OFF for this follow-up.

## R1–R16

All sixteen rows passed the complete verifier at log-export commit `9e0022e`, with the branch pushed to origin. The final delivery-only commit stores the checked report, completed state and refreshed ZIP.

| Requirement | Status | Evidence/result |
|---|---|---|
| R1 Feature source | PASS | 341 listed files exist, have attributed history and match HEAD/archive bytes |
| R2 Runnable source and full gate | PASS | A stale scope list omitted six committed FABDEM/declaration paths. The fix adds exactly those paths with original thresholds preserved. Full gate exit 0 and rerun viewer tests pass. [Fix d686502](https://github.com/Dvhlong55/CS252-Group6/commit/d6865027517ed8e10030ff17643da1b7879e37bf) |
| R3 Feature behaviour preserved | PASS | Routing source, truth and goldens match baseline. Gate matches exact authorized R2 fix d686502 |
| R4 Real screenshots | PASS | 8 valid, wide, perceptually distinct PNGs with complete provenance |
| R5 Demonstrative scenarios | PASS | Same-input flood pair, closure exclusion, offline browser captures and warm timing assertions pass |
| R6 Development report | PASS | All headings in order, 4299 prose words, 26 PDF pages and all referenced images |
| R7 Phased method | PASS | Timeline hashes resolve, retrospective labels retained, forward spec and completed task provenance present |
| R8 Forward phase history | PASS | Constitution/spec → plan → tasks → tests/implementation, with required commit trailers |
| R9 Mermaid design artifacts | PASS | Seven rendered Mermaid diagrams cover architecture, use case, activity, sequence, state machine and package types |
| R10 Own contribution | PASS | Contribution separates attributed direction, generated work and pending personal attestation |
| R11 Git logs | PASS | All seven log files present and 47 CSV/oneline commits resolve |
| R12 AI declaration | PASS | Per-phase Codex/Claude declaration, PDF, blank signature and append-only group entry verified |
| R13 Sourced metrics | PASS | 33 displayed metric values match cited evidence within displayed rounding |
| R14 Honesty labels | PASS | Simulation labels and original unmet MAPE/saving targets retained |
| R15 Package integrity | PASS | Five-item index, complete byte-matching ZIP, size limits and recursive privacy/credential checks pass |
| R16 Branch hygiene | PASS | Required branch pushed at HEAD, local and remote main/demo refs preserved |

## Delivery checkpoint

The original 23,975,320-byte ZIP has a local safety copy at `.cache/lab04/r2/25125051_Lab04_before_r2_fix.zip`. The refreshed ZIP has passed the complete verifier. The final delivery-only commit explicitly includes `dist/25125051_Lab04.zip`, so the pushed branch carries the archive despite the existing `dist/` ignore rule. The existing draft PR is [#3](https://github.com/Dvhlong55/CS252-Group6/pull/3) into `demo`.

The extracted 341-path source archive passed CLI execution, both scope regressions and all 34 viewer tests. The report has 26 pages and the declaration has three pages. Visual review covered all current pages.

Log files describe documentation checkpoint `d1e5a21`, immediately before log-export commit `9e0022e`. VERIFICATION_REPORT.md records the checked log-export commit. A later delivery-only commit stores that report, this completed state and the matching ZIP. This ordering gives the pushed archive a stable verified content revision. The final branch and archive bytes are checked after pushing the delivery-only commit.

## Human completion

Bảo must read the code, rerun the documented checks and complete the review checklist, confirm the contribution bullets in report section 10, sign/date the declaration and upload the ZIP or folder before 23:59 ICT.

## Follow-up run: R2 reconciliation

Started 2026-11-06T15:28:11+07:00. The copied request is `03_development_report/prompts/CODEX_PROMPT_lab04_fix-R2.md`. Delivery deadline is 22:30 ICT on 6 November 2026.

| Step | Status | Commit | Check result |
|---|---|---|---|
| 1 Confirm provenance | DONE | 08338a9, dcabf06, 8193f8d | Five FABDEM files verified. Every declaration revision after 2c06742 preserves its parent bytes as a prefix. See evidence/r2_provenance.txt. |
| 2 Reconcile allow-list | DONE | d686502 | Six exact paths added, pure predicate extracted, two regression tests pass and FIX_LOG records provenance. |
| 3 Re-run gate | DONE | d686502 | Gate exit 0. 140 offline tests, 2 performance tests, 34 viewer tests pass. Routing/truth/goldens diff empty. AST comparison confirms all other gate statements preserved. |
| 4 Refresh evidence | DONE | 7d5f043 | S08 recaptured with actual PASS and 34 viewer tests. Current documents, declaration and inventory refreshed. Both PDFs rendered and visually reviewed, with all 15 referenced report images present. Complete-package verifier passed all sixteen rows. |
| 5 Optional phase OFF | DONE | 7d5f043 | Original section 10 deliberately skipped under the follow-up deadline instruction. |
| 6 Verify and package | DONE | 17e8da9 | All sixteen checks pass. The complete ZIP, refreshed PDFs, extracted-source checks and recursive stale-status audit pass. Final log export follows this documentation checkpoint. |
| 7 Deliver | DONE | 9e0022e | Six logs exported and committed. The log-export commit is pushed to docs/lab04-25125051 and all sixteen checks pass. The delivery-only commit packages the final verification report, completed state and ZIP for the same branch. |

Next action — Bảo reads the code, reruns the checks, completes the review checklist, confirms section 10 contribution bullets, signs/dates the declaration and uploads the ZIP or folder before 23:59 ICT.

This follow-up supersedes the earlier stop condition only for the explicitly authorized R2 reconciliation. The original delivery ZIP is retained until a verified refreshed replacement is ready. Step rows record the commit checked or the implementation commit, avoiding self-referential hashes.

## Follow-up run: team task alignment

Started 2026-11-06T16:04:42+07:00. Complete by 21:30 ICT on 6 November 2026. The source of truth is `878a5c6:docs/logbooks/task_assignment_code_demo.md`. The copied request is `03_development_report/prompts/CODEX_PROMPT_lab04_team-task.md`. The verified R2 ZIP is retained at `.cache/lab04/team-task/25125051_Lab04_before_team_task.zip`.

| Node | Status | Commit | Check result |
|---|---|---|---|
| T1 Evidence map | DONE | dcabf06 | Ten requirements audited. Initial totals are 7 MET, 2 PARTIAL and 1 NOT MET. Source and GitHub event evidence are retained. |
| T2 Team PR | DONE | 0cc9ec8 | Approved three-file transfer pushed. Full gate exit 0, 140 offline tests and two performance tests pass. Draft feature PR #4 targets demo. PR #3 is an open draft titled [DO NOT MERGE] Lab04 personal package (Nguyễn Thái Bảo). Final compliance totals are 8 MET, 2 PARTIAL, 0 NOT MET. |
| T3 Report and README | IN PROGRESS | 7d7d3de | Task citations and the short compliance table are drafted. Final PR status and report PDF rendering follow. |
| T4 Verify and deliver | TODO | - | Run all sixteen checks, export logs, rebuild/push the archive and close this checkpoint. |

Next action - Complete the report PR status, re-render and visually review its PDF, then run T4 packaging and delivery checks.
