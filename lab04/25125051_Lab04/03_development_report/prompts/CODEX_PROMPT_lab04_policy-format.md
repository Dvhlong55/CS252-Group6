# CODEX PROMPT — Lab04: make the submission match the course Policies (Nguyễn Thái Bảo, 25125051)

> Run this AFTER `CODEX_PROMPT_lab04_fix-R2.md` and `CODEX_PROMPT_lab04_team-task.md` have finished (or, if that has not been run yet, run its steps first in the same session, then this). Open Codex at the root of `CS252-Group6`, branch `docs/lab04-25125051`. Network is needed for `git push`. Hard deadline: Moodle upload before **23:59 ICT, 6 Nov 2026**; this run must finish by **22:30 ICT**. If it cannot, stop and report — the existing zip remains the fallback.

---

## 0. Anti-context-loss rules
1. Read from disk, do not rely on memory: `lab04/25125051_Lab04/STATE.md`, `BLOCKERS.md`, `VERIFICATION_REPORT.md`, `03_development_report/prompts/CODEX_PROMPT_lab04.md` (§0.3 integrity rules) and this file.
2. Copy this prompt into `lab04/25125051_Lab04/03_development_report/prompts/CODEX_PROMPT_lab04_policy-format.md`.
3. Add `## Follow-up run: Policies format` to STATE.md with a node table for steps P1–P8, status, commit hash, check result, and a "Next action" line. Update and commit after every step. If you lose track, re-read STATE.md and this file and continue from the first step not DONE.

## 1. Course Policies (Policies-25A01, CSC10014 — the rules this run must satisfy)
- **Reports:** written in Markdown; submit both the `.md` and a rendered `.pdf`/`.html` that displays it correctly and attractively.
- **Code:** submit the source needed to build and run; **no build artefacts or dependency folders** (`node_modules/`, `bin/`, `obj/`, virtualenvs, `__pycache__`, `.cache/`). For a complex project include: environment (OS, language/compiler version, dependencies), install/build steps, exact run commands. Include **screenshots of the program running on your own machine, showing the commands you ran and the resulting output.**
- **Git:** use a **personal private repository**; at least one commit with a meaningful message **before the deadline**; include the git commit log.
- **Folder structure (exact):**
  ```
  StudentID_WXX/
    README.md            ← AI Usage Declaration + other relevant information
    Git Commit Log.md    ← from: git log --graph --all --stat --since="<week start>" --until="<week end>"
    Exercise01/          ← all submitted files for exercise 1
    Exercise02/ ...
  ```
  Compress and rename to **`StudentID_WXX_YY.zip`** (XX = week number, YY = number of completed exercises), e.g. `24127001_W01_03.zip`.
- **Moodle limits:** max 20 files, **max 20 MB per file**. If larger, use zip-split (`zip -s`) — no Drive/OneDrive links.
- Answers must be the student's own work (AI help must be declared).

## 2. Parameters (top of the build script, easy to change)
```
STUDENT_ID = "25125051"
WEEK       = "W05"   # Weekly deadlines are Fridays 23:59 (policy example: W01 = 2026-10-01..10-09), so Fri 6 Nov = W05.
                     # If the Moodle page for Lab04 says another week number, change ONLY this value and rebuild.
EXERCISES  = 1       # Lab04 has one task ("vibe code one feature") -> YY = 01
LOG_SINCE  = "2026-10-31 00:00:00"
LOG_UNTIL  = "2026-11-06 23:59:59"
```
If `.lab04_inputs/WEEK.txt` exists, read WEEK from it instead.

## 3. Steps

**P1 — Build script.** Create `lab04/25125051_Lab04/build_submission.py` (stdlib only) that exports a policy-shaped folder `dist/<ID>_<WEEK>/` from the existing package **without moving or renaming anything in the repo** (the repo keeps `lab04/25125051_Lab04/` as the source of truth):
```
dist/25125051_W05/
  README.md                 # generated, see P2
  Git Commit Log.md         # generated, see P3
  Exercise01/               # copy of lab04/25125051_Lab04/ (all 5 items, keep its sub-structure 01_..05_)
```
Exclude from the copy: `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.cache/`, `.venv/`, `venv/`, `node_modules/`, `.DS_Store`, `dist/`.

**P2 — Root `README.md` (policy: "AI Usage Declaration, other relevant information").** Generate it with these sections, in order:
1. Title `# 25125051 — Nguyễn Thái Bảo — Lab04 (W05): From Spec to Code`, course CSC10014 25A01, group CS252-06, date.
2. `## Submission contents` — table mapping the five Lab04 items to paths inside `Exercise01/`, and how many exercises are completed (1).
3. `## AI Usage Declaration` — the **full** text of `Exercise01/05_ai_declaration/AI_Usage_Declaration_Lab04_25125051.md` embedded verbatim (including its review checklist, signature and date lines exactly as the student left them — do not tick, sign or edit them). Add one sentence: "The same declaration is also provided as Markdown and PDF in `Exercise01/05_ai_declaration/`."
4. `## Environment` — real values captured now: OS name/version (`sw_vers` or `uname -a`), CPU arch, Python version, key package versions (from `pip freeze` filtered to osmnx, networkx, streamlit, rasterio, matplotlib, pytest), Node version if used for Mermaid.
5. `## Install and run` — exact commands (venv create, `pip install -r requirements.txt -e .`, viewer requirements, `streamlit run …`, CLI demo commands used for S01/S02, test commands, `verify_submission.py`). Note that the virtualenv is intentionally not included.
6. `## Repositories` — personal private repo path for this week (P5), group repo + branch + HEAD hash, the assigned team task (`878a5c6`) and the team PR `feat/osm-routing → demo` status from STATE.md; PR #3 is the personal package (not for merge).
7. `## Other information` — the R1–R16 result line, link to the report PDF, and that SmartRoute ETA/flood results are simulation.

**P3 — `Git Commit Log.md`.** Run exactly `git log --graph --all --stat --since="2026-10-31 00:00:00" --until="2026-11-06 23:59:59"` in the group repo, and write it into the file inside a fenced ```text block, preceded by a short header: the command, repo, branch, generation time, and note "the detailed per-feature logs are in `Exercise01/04_git_logs/`". If the personal repo (P5) has commits in the window, append a second section with the same command run there. Regenerate this file as the **last** step before zipping (after P5's commit) so it contains the personal-repo commit.

**P4 — Screenshots "on your own machine, showing commands and output".**
- S01, S02, S08 already show commands. For the browser screenshots S03–S07, add a terminal screenshot `S00_run_viewer_command.png` showing: `sw_vers`/`uname -a`, `python --version`, the exact `streamlit run …` command and the server's startup output ("You can now view your Streamlit app… Local URL: …"), rendered the same way as S01. Caption it in `SCREENSHOTS.md` and reference it in the report §8.
- If the folder `.lab04_inputs/manual_screenshots/` contains PNG/JPG files (real screenshots the student took with Cmd+Shift+4), copy them into `02_screenshots/` as `M01_…`, `M02_…`, add captions marked "taken manually by the student on macOS", and embed them in the report. Never generate or edit those images.
- Re-render the report PDF afterwards.

**P5 — Personal private repository (policy).** Find the student's personal repo: try `../CS252-Personal`, then `~/Documents/**/CS252-Personal` (depth ≤ 4), then `git clone https://github.com/ntbaoheyhey/CS252-Personal.git ../CS252-Personal`. If found/cloned: copy `dist/25125051_W05/` to `<personal repo>/25125051_W05/` (same exclusions), commit `feat(W05): add Lab04 spec-to-code submission (SmartRoute M2/M8 + route demo viewer)`, push to its default branch. Check the repo is private (`gh repo view --json visibility` if gh is available) and record the result. If the repo cannot be reached, do not create a new repo; write the exact manual commands into STATE.md and the final message.

**P6 — Size and file limits.** Build `dist/25125051_W05_01.zip` (zip of the folder `25125051_W05/`, folder at the zip root). Target **≤ 19.5 MB**. If larger, shrink in this order and rebuild:
1. In `Exercise01/01_source_code/source_snapshot.zip`, keep only what is needed to build and run (src, tests, benchmarks code, pyproject/requirements, configs, the graph caches the API loads by default, the viewer). Move historical evidence copies (e.g. `docs/routing/evidence/round2_before_refresh/*.graphml.gz`, large evidence PNGs) out of the snapshot and list them in `FEATURE_SCOPE.md` with path + SHA-256 + "available in the group repo at <hash>".
2. Re-compress PNG screenshots/diagrams losslessly (`oxipng`/`pngcrush`/Pillow `optimize=True`); never alter content.
3. Only if still > 19.5 MB: produce a split archive `zip -s 19m` → `25125051_W05_01.zip`, `.z01`, … (total files ≤ 20) and explain in the final message that all parts must be uploaded together.
Check: no file in the upload set > 20 MB; total files ≤ 20.

**P7 — Verifier.** Extend `verify_submission.py` with policy checks (keep R1–R16):
| # | Check |
|---|---|
| P-a | `dist/<ID>_<WEEK>/` has exactly `README.md`, `Git Commit Log.md`, `Exercise01/` at its root (plus nothing else) |
| P-b | README contains the headings of P2 and the full AI declaration text (byte-equal to the source file's content) |
| P-c | `Git Commit Log.md` contains the exact command string and ≥ 1 commit in the window |
| P-d | report present as `.md` and `.pdf`, PDF embeds all referenced images |
| P-e | no excluded artefact dirs/files anywhere in the export |
| P-f | README Environment and Install-and-run sections are non-empty and contain real version strings |
| P-g | ≥ 1 screenshot shows a command + output from this machine (S00/S01/S02/S08) and SCREENSHOTS.md captions it |
| P-h | zip name matches `^\d{8}_W\d{2}_\d{2}\.zip$`, every upload file ≤ 20 MB, ≤ 20 files |
| P-i | personal repo commit exists with timestamp before 2026-11-06 23:59 ICT, or STATE.md records the manual commands |
Loop until all R and P rows PASS (max 3 loops; remaining FAILs → BLOCKERS.md).

**P8 — Deliver.** Commit the build script, verifier and refreshed docs in the group repo (`docs(lab04): export submission in course policy format`), push `docs/lab04-25125051`. Final message ≤ 15 lines: zip path(s) + size(s), WEEK used and why, R/P table, personal repo commit hash (or manual steps), and what the student must still do by hand: (a) sign the declaration in `lab04/25125051_Lab04/05_ai_declaration/AI_Usage_Declaration_Lab04_25125051.md` and fill the `[TO CONFIRM BY BẢO]` bullets **before** the final build (then re-run `python lab04/25125051_Lab04/build_submission.py` so README.md picks up the signature), (b) confirm the week number on Moodle, (c) upload `25125051_W05_01.zip` to Moodle.

## 4. Integrity rules (unchanged)
Never sign, tick or fill personal statements for Bảo; never fabricate screenshots or output; never change thresholds/tests/golden/truth params or `src/smartroute/routing/`; never touch `main` or teammates' files.
