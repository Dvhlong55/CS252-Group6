# Lab04 run state - updated 2026-11-06T21:05:00+07:00 ICT

Branch `docs/lab04-25125051`. Observed HEAD `548e738` before this delivery checkpoint. Team task alignment deadline is 21:30 ICT on 6 November 2026. Course submission closes at 23:59 ICT.

## Active request and resume instructions

The R2 reconciliation and team task alignment are complete. Their requests are archived in `03_development_report/prompts/CODEX_PROMPT_lab04_fix-R2.md` and `03_development_report/prompts/CODEX_PROMPT_lab04_team-task.md`. The original prompt is retained in `03_development_report/prompts/CODEX_PROMPT_lab04.md`. The prior package checkpoint is `d13ccce`, whose original state remains in Git history. The original blocker text is retained under `### Original record` in BLOCKERS.md. Final delivery checks compare the pushed branch and ZIP bytes with this checkpoint, then human completion follows.

## Current evidence

- Team task `878a5c6` is mapped to 8 MET, 2 PARTIAL and 0 NOT MET requirements. Actual teammate-module integration and complete deadline evidence retain their qualifications.
- Approved three-file feature fix `0cc9ec8` passes the full gate directly on feat/osm-routing. Draft team PR #4 targets demo, and personal draft PR #3 carries the [DO NOT MERGE] title.

- Gate fix `d686502` adds six exact filenames and a pure path predicate with two regression tests. Provenance is in `evidence/r2_provenance.txt` under the development report.
- Full routing gate exit 0, 140 offline tests, two performance tests and 92.96% total coverage. The viewer suite passes 34 tests. Evidence commit `6cdca20` retains the earlier failed output separately.
- `r2_gate_integrity.json` confirms every other gate statement matches the baseline AST. R3 requires routing source, truth and goldens to match `feat/osm-routing` and the gate to equal the exact authorized fix commit.
- Gate execution follows the existing disposable feature-checkout method. `run_r2_gate.py` overlays committed files and records source/output hashes in `r2_gate_provenance.json`. The Lab04 package is verified separately by `verify_submission.py`.
- S08 was recaptured using the existing Pillow terminal renderer with actual full-gate PASS and freshly rerun viewer output. Capture metadata has its command, time, observed HEAD and SHA-256.
- Student review and signature completed 06/11/2026 (see declaration §3); Bảo added his own report §10 statement. The optional bridge/tunnel phase is OFF for this follow-up.

## R1–R16

All sixteen rows passed the complete verifier at pushed log-export checkpoint `548e738`. The revised report has 4,582 prose words, 27 pages and 15 referenced images. T4 includes the refreshed logs, verified package and final delivery archive.

| Requirement | Status | Evidence/result |
|---|---|---|
| R1 Feature source | PASS | 341 listed files exist, have attributed history and match HEAD/archive bytes |
| R2 Runnable source and full gate | PASS | A stale scope list omitted six committed FABDEM/declaration paths. The fix adds exactly those paths with original thresholds preserved. Full gate exit 0 and rerun viewer tests pass. [Fix d686502](https://github.com/Dvhlong55/CS252-Group6/commit/d6865027517ed8e10030ff17643da1b7879e37bf) |
| R3 Feature behaviour preserved | PASS | Routing source, truth and goldens match baseline. Gate matches exact authorized R2 fix d686502 |
| R4 Real screenshots | PASS | 8 valid, wide, perceptually distinct PNGs with complete provenance |
| R5 Demonstrative scenarios | PASS | Same-input flood pair, closure exclusion, offline browser captures and warm timing assertions pass |
| R6 Development report | PASS | All headings in order, 4582 prose words, 27 PDF pages and all referenced images |
| R7 Phased method | PASS | Timeline hashes resolve, retrospective labels retained, forward spec and completed task provenance present |
| R8 Forward phase history | PASS | Constitution/spec → plan → tasks → tests/implementation, with required commit trailers |
| R9 Mermaid design artifacts | PASS | Seven rendered Mermaid diagrams cover architecture, use case, activity, sequence, state machine and package types |
| R10 Own contribution | PASS | Contribution separates attributed direction, generated work and the student's own completed statement |
| R11 Git logs | PASS | All seven log files present and 47 CSV/oneline commits resolve |
| R12 AI declaration | PASS | Per-phase Codex/Claude declaration, PDF, student-signed attestation and append-only group entry verified |
| R13 Sourced metrics | PASS | 33 displayed metric values match cited evidence within displayed rounding |
| R14 Honesty labels | PASS | Simulation labels and original unmet MAPE/saving targets retained |
| R15 Package integrity | PASS | Five-item index, complete byte-matching ZIP, size limits and recursive privacy/credential checks pass |
| R16 Branch hygiene | PASS | Required branch pushed at HEAD, local and remote main/demo refs preserved |

## Delivery checkpoint

The original 23,975,320-byte ZIP has a local safety copy at `.cache/lab04/r2/25125051_Lab04_before_r2_fix.zip`. The refreshed ZIP has passed the complete verifier. The final delivery-only commit explicitly includes `dist/25125051_Lab04.zip`, so the pushed branch carries the archive despite the existing `dist/` ignore rule. Draft [team PR #4](https://github.com/Dvhlong55/CS252-Group6/pull/4) submits `feat/osm-routing` into `demo`. Draft [personal PR #3](https://github.com/Dvhlong55/CS252-Group6/pull/3) carries the requested [DO NOT MERGE] title and coursework notice.

The extracted 341-path source archive passed CLI execution, both scope regressions and all 34 viewer tests. The task-aligned report has 27 pages and the declaration has three pages. Visual review covered all current pages.

Log files describe documentation checkpoint `15b7bbc`, immediately before log-export commit `548e738`. VERIFICATION_REPORT.md records that checked log-export commit. This delivery-only commit stores the report, completed state and matching ZIP. This ordering gives the pushed archive a stable verified content revision. The final branch and archive bytes are checked after pushing the delivery-only commit.

## Human completion

Student review and signature completed 06/11/2026 (see declaration §3). Bảo replaced the section 10 confirmation bullets with his own statement. Remaining: upload the ZIP before 23:59 ICT.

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
| T3 Report and README | DONE | cd78fb0 | Assigned-task citations, short compliance table, PR status and README line added. Report rendered to 27 pages with 15 images and visually reviewed. All nine contribution/checklist lines match their originals. |
| T4 Verify and deliver | DONE | 548e738 | Report revision 15b7bbc is included in the six exported logs and LOG_INFO.md. The log-export commit is pushed and all sixteen checks pass. This delivery-only commit stores the completed state, verification report and rebuilt ZIP. |

Next action - Bảo reads the code, reruns the checks, completes the review checklist, confirms section 10 contribution bullets, signs/dates the declaration and uploads the ZIP or folder before 23:59 ICT.

## Follow-up run: student review and signature refresh

Started 2026-11-06T20:53+07:00 (Claude Code, at the student's request via the coordinator). The student signed the AI declaration and wrote his own report §10 statement by hand; this run only refreshes status text, PDFs, verifier, logs and ZIP. Student wording, ticks and signature are unchanged. The still-unticked checklist under report §10 is left as is.

| Node | Status | Check result |
|---|---|---|
| A1 Status text | DONE | Report Appendix A Codex row, README "Human completion", STATE current-evidence/R-table lines updated. History notes left unchanged. |
| A2 Verifier | DONE | R10 now accepts either the original `[TO CONFIRM BY BẢO]` bullets or the student's own "Student statement (Nguyễn Thái Bảo" text (completion marker and unticked checklist still required). R12 now accepts either the original blank signature + "Human review pending" or a student-completed attestation (review line with date, all seven boxes ticked, name, signature and DD/MM/YYYY date filled). No other check changed. |
| A3 Render | DONE | Both PDFs re-rendered by the unchanged `render_documents.py` (report 27 pages, 15/15 images; declaration 3 pages). The agent sandbox blocks Chromium's multi-process launch, so the run used a wrapper that launches Chromium `--single-process` and calls the same CDP `Page.printToPDF` command with A4, margins, header/footer unchanged, returning base64. |
| A4 Verify, commit, logs, ZIP, push | see commit history | The viewer smoke test needs a local TCP port, which the agent sandbox forbids, so R2 must be re-confirmed in a normal terminal (see newest section). |

Next action — see the newest follow-up section (Policies format).

## Follow-up run: Policies format

Started 2026-11-06T21:01+07:00 (Claude Code). Request copied to `03_development_report/prompts/CODEX_PROMPT_lab04_policy-format.md`. WEEK = W05 (default; `.lab04_inputs/WEEK.txt` absent): Friday 6 Nov 2026 is the W05 deadline under the policy's Friday-23:59 weekly numbering. EXERCISES = 1, so the archive is `dist/25125051_W05_01.zip`.

| Node | Status | Check result |
|---|---|---|
| P1 Build script | DONE | `build_submission.py` (stdlib only) exports `dist/25125051_W05/{README.md, Git Commit Log.md, Exercise01/}` without moving anything in the repo; excludes `__pycache__`, `*.pyc`, `.pytest_cache`, `.cache`, `.venv`, `venv`, `node_modules`, `.DS_Store`, `dist`. |
| P2 README | DONE | Generated with the six sections in order; the signed AI declaration is embedded byte-for-byte between `DECLARATION_START/END` markers; environment captured live (`sw_vers`, `uname -a`, venv Python, filtered `pip freeze`, Node). |
| P3 Git Commit Log | DONE | Exact command `git log --graph --all --stat --since="2026-10-31 00:00:00" --until="2026-11-06 23:59:59"` in the group repo, regenerated on every build (last step before zipping). |
| P4 Screenshots | DONE | `S00_run_viewer_command.png` added (live `sw_vers`/`uname -a`/`python --version` + the Streamlit start command with the startup log recorded 13:57 ICT in `.cache/lab04/viewer_server.txt`; the agent sandbox forbids opening a local port, so the server was not restarted). Captioned in SCREENSHOTS.md, recorded in screenshots.json, embedded in report §8; report PDF re-rendered (28 pages, 16/16 images). `.lab04_inputs/manual_screenshots/` absent, so the manual-screenshot part was skipped. |
| P5 Personal repo | MANUAL | `ntbaoheyhey/CS252-Personal` found at `../CS252-Personal` (not writable from the agent sandbox) and cloned; anonymous API returns 404, so the repo is private. The agent's push was blocked by its safety policy, so nothing was pushed. See "Personal repo manual commands" below. |
| P6 Size | DONE | Limit read conservatively as 19,500,000 decimal bytes. Lossless PNG re-optimisation saves only ~7.6 KB, so images were left untouched. The exported `source_snapshot.zip` omits 131 non-runtime files (historical evidence copies, figures and the raw 2026-11-02 OSM API tiles), each listed with SHA-256 in the exported FEATURE_SCOPE.md; the repo archive is unchanged. The SUV flood CLI run from the extracted slim snapshot reproduces S02 (389.7 m, ETA 99.98 s). Only `test_fresh_district_road_coverage` needs the raw tiles and must run from the group repo. Single zip of about 14.4 MB, no split. |
| P7 Verifier | DONE | `verify_submission.py` gains P-a..P-i; R1–R16 unchanged. |
| P8 Deliver | DONE | Committed and pushed on `docs/lab04-25125051`. |

### Personal repo manual commands

Run in your own Terminal (the folder `dist/25125051_W05/` is already built):

```bash
cd ~/Documents/ChatGPT/CS252/CS252-Personal
git pull origin main
rm -rf 25125051_W05 && cp -R ../CS252-Group6/dist/25125051_W05 . && find 25125051_W05 -name .DS_Store -delete
git add 25125051_W05
git commit -m "feat(W05): add Lab04 spec-to-code submission (SmartRoute M2/M8 + route demo viewer)"
git push origin main
cd ../CS252-Group6
python3 lab04/25125051_Lab04/build_submission.py --personal-repo ../CS252-Personal
```

The last command regenerates `Git Commit Log.md` with the personal-repo section and rebuilds `dist/25125051_W05_01.zip`. Optionally record the result here as ``Personal repo commit `<40-hex>` at `<ISO time>` `` so P-i verifies it against the remote.

Next action — Bảo: (1) run `.cache/lab04/venv/bin/python lab04/25125051_Lab04/verify_submission.py` in a normal Terminal (the viewer smoke test needs a local port), (2) run the personal repo commands above, (3) confirm the week number on Moodle, (4) upload `dist/25125051_W05_01.zip` before 23:59 ICT.
