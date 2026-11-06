# Lab04 run state - updated 2026-11-06T15:38:44+07:00 ICT

Branch `docs/lab04-25125051`. Observed HEAD `6cdca202cc6074b6a99d05343dd44316a40256a4` before this checkpoint commit. Follow-up deadline is 22:30 ICT on 6 November 2026. Course submission closes at 23:59 ICT.

## Active request and resume instructions

Read `03_development_report/prompts/CODEX_PROMPT_lab04_fix-R2.md` and continue at the first follow-up step below that is incomplete. The original prompt is retained in `03_development_report/prompts/CODEX_PROMPT_lab04.md`. The prior package checkpoint is `d13ccce`, whose original state remains in Git history. The original blocker text is retained under `### Original record` in BLOCKERS.md.

## Current evidence

- Gate fix `d686502` adds six exact filenames and a pure path predicate with two regression tests. Provenance is in `evidence/r2_provenance.txt` under the development report.
- Full routing gate exit 0, 140 offline tests, two performance tests and 92.96% total coverage. The viewer suite passes 34 tests. Evidence commit `6cdca20` retains the earlier failed output separately.
- `r2_gate_integrity.json` confirms every other gate statement matches the baseline AST. R3 requires routing source, truth and goldens to match `feat/osm-routing` and the gate to equal the exact authorized fix commit.
- Gate execution follows the existing disposable feature-checkout method. `run_r2_gate.py` overlays committed files and records source/output hashes in `r2_gate_provenance.json`. The Lab04 package is verified separately by `verify_submission.py`.
- S08 was recaptured using the existing Pillow terminal renderer with actual full-gate PASS and freshly rerun viewer output. Capture metadata has its command, time, observed HEAD and SHA-256.
- Human review, contribution confirmation, signature and date await Bảo. The optional bridge/tunnel phase is OFF for this follow-up.

## R1–R16

R2 and R3 were verified in this follow-up. Package-level results below will be replaced by the complete step 6 verifier output after source, PDF, log and ZIP refresh.

| Requirement | Status | Current check result |
|---|---|---|
| R1 | PENDING | New scope regression added to the 341-path manifest, archive refresh follows. |
| R2 | PASS | Full gate exit 0 and 34 viewer tests pass. |
| R3 | PASS | Protected routing paths match baseline and gate equals d686502. |
| R4 | PASS | Eight captures retained with S08 regenerated and visually checked. |
| R5 | PASS | Existing scenario evidence retained, viewer rerun passes. |
| R6 | PENDING | Report Markdown refreshed, PDF rendering follows. |
| R7 | PASS | Original phase history retained and dated reconciliation added. |
| R8 | PASS | Existing forward phase order retained with Lab04 commit trailers. |
| R9 | PASS | Seven previously rendered diagrams retained. |
| R10 | PASS | Human contribution checklist and confirmation bullets retained. |
| R11 | PENDING | Six logs and LOG_INFO will be exported after final documentation. |
| R12 | PENDING | Declaration Markdown refreshed, PDF rendering follows. |
| R13 | PENDING | Metric-source scan follows the report refresh. |
| R14 | PASS | Original simulation labels and unmet KPI targets retained. |
| R15 | PENDING | Refreshed package and recursive integrity scan follow. |
| R16 | PENDING | Delivery branch push follows final commits. |

## Delivery checkpoint

The original 23,975,320-byte ZIP has a local safety copy at `.cache/lab04/r2/25125051_Lab04_before_r2_fix.zip`. A refreshed verified ZIP will replace `dist/25125051_Lab04.zip`. The existing draft PR is [#3](https://github.com/Dvhlong55/CS252-Group6/pull/3) into `demo`.

The final metadata convention is retained. Log files describe the commit immediately before their export commit. VERIFICATION_REPORT.md records the checked final HEAD and travels in the rebuilt ZIP as generated delivery metadata.

## Human completion

Bảo must read the code, rerun the documented checks and complete the review checklist, confirm the contribution bullets in report section 10, sign/date the declaration and upload the ZIP or folder before 23:59 ICT.

## Follow-up run: R2 reconciliation

Started 2026-11-06T15:28:11+07:00. The copied request is `03_development_report/prompts/CODEX_PROMPT_lab04_fix-R2.md`. Delivery deadline is 22:30 ICT on 6 November 2026.

| Step | Status | Commit | Check result |
|---|---|---|---|
| 1 Confirm provenance | DONE | 08338a9, dcabf06, 8193f8d | Five FABDEM files verified. Every declaration revision after 2c06742 preserves its parent bytes as a prefix. See evidence/r2_provenance.txt. |
| 2 Reconcile allow-list | DONE | d686502 | Six exact paths added, pure predicate extracted, two regression tests pass and FIX_LOG records provenance. |
| 3 Re-run gate | DONE | d686502 | Gate exit 0. 140 offline tests, 2 performance tests, 34 viewer tests pass. Routing/truth/goldens diff empty. AST comparison confirms all other gate statements preserved. |
| 4 Refresh evidence | DONE | 7d5f043 | S08 recaptured with actual PASS and 34 viewer tests. Current documents, declaration and inventory refreshed. PDFs and complete-package verification follow in step 6. |
| 5 Optional phase OFF | DONE | 7d5f043 | Original section 10 deliberately skipped under the follow-up deadline instruction. |
| 6 Verify and package | IN PROGRESS | 7d5f043 | Six logs, PDFs, complete ZIP and all sixteen checks. |
| 7 Deliver | TODO | - | Push only docs/lab04-25125051 and verify the remote. |

Next action — Step 6, refresh source archive and both PDFs, run the submission verifier, synchronize its table, export logs, rebuild ZIP and verify the final delivery.

This follow-up supersedes the earlier stop condition only for the explicitly authorized R2 reconciliation. The original delivery ZIP is retained until a verified refreshed replacement is ready. Step rows record the commit checked or the implementation commit, avoiding self-referential hashes.

