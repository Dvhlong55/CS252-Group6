Date: 2026-11-06
Phase: Forward viewer and Lab04 package
Outcome commits: dcaffa0 3e2cd17 cdb33a8 dc2d263 7d99447 dcf4dae 3428b4a; package commits in 04_git_logs/git_log_lab04_increment.txt

# CODEX PROMPT — Lab04 "From Spec to Code: Phased Vibe-coding with AI" — complete submission package (Nguyễn Thái Bảo, 25125051)

> Paste everything below this line into OpenAI Codex, opened at the root of the local clone `CS252-Group6` (`/Users/bao/Documents/ChatGPT/CS252/CS252-Group6`), branch `feat/osm-routing` checked out at `dcabf06` or later. Give it workspace-write access and network access (needed for pip/npm installs; the routing itself runs offline from the committed graph cache). It is designed to run once, autonomously, to completion. Use the strongest available model at the highest reasoning effort; work at "speed 1.5x" — parallelise independent work, never skip verification.

---

## 0. Mission

Produce a **complete, honest, ready-to-submit Lab04 package** for student **Nguyễn Thái Bảo (25125051)**, CS252 Group 06, course CSC10014 Computational Thinking (HCMUS, APCS). The lab asks each student to "vibe code one feature of your course project" with a phased, spec-driven method and submit five items. The feature is Bảo's module of SmartRoute: **M2 Graph Architecture + M8 Routing Engine (Bình Thạnh OSM graph, deterministic vehicle-aware Dijkstra/A*, FABDEM edge elevation export)**, already implemented on `feat/osm-routing`.

You will:
1. Package the existing feature (source, evidence, history) for Lab04.
2. Run **one small, genuine Spec-Kit-style increment during this run** — a read-only *Route Demo Viewer* for the M2/M8 feature (spec → plan → tasks → implement → verify). This gives the report authentic phased-development evidence and produces the required screenshots.
3. Write the development report, export commit logs, write the AI usage declaration.
4. Self-verify against the checklist in §8 with a script, fix anything that fails, and loop until every item passes.

### 0.1 The official Lab04 requirements (verbatim from the lab PDF — the source of truth)
> **Your task.** In this lab, you will vibe code one feature of your course project.
> **Submission.** Your submission must include:
> 1. Source code of the feature.
> 2. Screenshots of the feature in action.
> 3. A development report describing how you developed the feature. You may use Spec Kit or any other development methods.
> 4. Git commit log files.
> 5. AI usage declaration files.
>
> **Note:** Some students may not have enough AI tokens to vibe code the feature, or may prefer to step aside to review the code and make small but costly modifications by hand. If you are not the person who developed the feature, don't worry: simply describe your own contribution in the report.

Supporting content from the PDF that the report must reflect:
- **Design artifacts in the SDLC:** user journey diagram, user story, use case diagram, activity diagram, sequence diagram, state machine diagram, package diagram, deployment diagram, ERD, system architecture (C4 model). "You do not need to produce all of the artifacts above. Choose the ones that suit your feature and purpose." Testing artifacts are for a later lab (do not pad the report with them, but you may summarise existing tests in one section).
- **Diagrams as code with Mermaid:** diagrams must be written in Mermaid (plain text), then rendered/exported as images.
- **Vibe coding, from one prompt to many:** in practice we prompt many times and must keep features consistent across prompts.
- **Spec-driven development with Spec Kit (github/spec-kit):** divide vibe coding into phases — specification → planning → task breakdown → implementation — so the system can be built completely and changed later safely. Streamlit is suggested as a quick UI option.

### 0.2 Operating rules
- Work autonomously. Do not ask for confirmation. Stop and ask the human **only** if: `git push` fails on auth; a step would require editing teammates' modules or `main`; or a required tool cannot be installed by any listed fallback (then document it in `lab04/25125051_Lab04/BLOCKERS.md` and continue with everything else).
- Orchestrate with subagents where available. Give each subagent a single goal, its constraints, its exact output paths and its acceptance test (from §5). Follow the dependency graph in §4; run independent nodes in parallel. Escalate to the human only when necessary.
- **Hard deadline: the package must be submittable before 23:59 ICT (UTC+7) on 6 Nov 2026.** Priority order: (1) R1–R16 all PASS + zip built, (2) polish, (3) the optional §10 phase. Build a first complete zip as early as possible (even before polish), and re-build it after each improvement, so a submittable version always exists. If you are running out of time, cut optional diagrams/screenshots (S09/S10, diagram 8) first — never cut an R-row.
- Language: all submission artefacts in **English**. Keep Vietnamese names with correct diacritics (Nguyễn Thái Bảo, Bình Thạnh, Thanh Đa).

### 0.3 Integrity rules (violating any one is a FAIL of the whole run)
- **Never fabricate.** Every screenshot must come from actually running code in this run. Every number in the report must come from a file in the repo (cite the path). Simulated results stay labelled "simulation".
- **Never back-date or pretend.** The original M2/M8 work (1–3 Nov 2026) was done by Codex driven by a sequence of large phased prompts written by Bảo with help from Claude; its spec/plan/tasks are **reconstructed** for the report from those prompts and the commit history and must be labelled *"reconstructed retrospectively on <today>"*. Only the Route Demo Viewer increment (§3) is a genuine forward Spec-Kit run, and only its artefacts may be presented as written before the code.
- **Never sign for the human.** You cannot attest that Bảo read, understood or reviewed the code. Leave the attestation fields blank with a clear `TO BE COMPLETED BY NGUYỄN THÁI BẢO` checklist. Do not write "reviewed by Bảo" anywhere as a fact.
- **Do not change the feature's behaviour.** The viewer imports the public M2/M8 API read-only. No edits under `src/smartroute/routing/` unless a test proves a real bug (then: separate `fix:` commit + FIX_LOG entry). Never weaken tests, gates, thresholds or golden records. Do not touch `benchmarks/routing/truth_params.yaml`.
- **Do not touch** `main`, `demo`, or teammates' branches/files (Hoàng Long owns the integrated Streamlit UI; your viewer is a separate Lab04 demo, not a replacement — say so in the report).
- No secrets, tokens or personal emails in any artefact (the GitHub noreply address in commit logs is fine).

## 1. Context

- **Project SmartRoute:** context-aware dynamic routing that minimises real urban travel time in Ho Chi Minh City (traffic signals, flooding from rain + tide, hazards) while never traversing an edge whose water depth exceeds the vehicle's safe clearance H_safe. Pilot area: former Bình Thạnh district.
- **Team (Group 06):** Đỗ Viết Hoàng Long 25125024 (Streamlit+Folium UI, integration), Phạm Tiến Dũng 25125041 (flood predictor + W_eff), Đặng Thanh Toàn 25125090 (test scenarios + benchmark), Phạm Trung Duy 25125010 (H_safe data + crowd consensus), Trần Đức Toàn 25125091 (Webster signal delay + alerts), **Nguyễn Thái Bảo 25125051 (M2/M8 graph & routing — this lab)**, Lê Quang Nguyên Phúc 25125070 (LLM hazard parser + delta overlay).
- **What already exists on `feat/osm-routing` (verify each, do not restructure):**
  - Code: `src/smartroute/routing/` — `types.py, config.py, routing_config.yaml, stubs.py, costs.py, adapters.py, search.py, temporal.py, verify.py, alternatives.py, api.py, cli.py, graph_builder.py, boundary.py, optimized.py, elevation.py`.
  - Tests: `tests/routing/`. Benchmarks: `benchmarks/routing/run_benchmarks.py`.
  - Data: `data/graphs/binh_thanh.graphml.gz` (G-B motorbike, 9,654 nodes / 21,928 edges), `binh_thanh_drive*` (G-A car, 3,160 / 6,979), `data/graphs/elevation/` (FABDEM V1-2, EGM2008).
  - Docs: `docs/routing/` — `README.md, REPORT_graph_routing.md, PROGRESS.md, DECISIONS.md, FIX_LOG.md, INTEGRATION.md, INTEGRATION_NOTES.md, ELEVATION.md, DEFENSE_QA_vi.md, SLIDES_outline.md, PR_BODY.md`, `diagrams/flowchart.mmd`, `diagrams/sequence.mmd`, `evidence/` (gates, SELF_GRADE_round0–3, demo_scooter.txt, demo_suv.txt, demo_midtrip.txt, demo_vehicle_clearance.txt, kpi_scorecard.csv, ROAD_COVERAGE.md, REMAINING_GAPS.md, PNG charts…).
  - AI declaration: `docs/reports/AI_Declaration.md` (W4 group entries + "M2/M8 implementation — 1 November 2026" Codex entry with **human review pending**).
- **Recorded results to reuse (re-verify from files before quoting):** Round-3 gate 121 tests pass, coverage 93.425%; FABDEM pass 56 tests + RoadInput format check; road coverage 95.697% (G-A) / 97.370% (G-B); elevation for 21,809/21,928 (G-B) and 6,893/6,979 (G-A) edges, bridge/tunnel edges flagged missing; **open KPI gaps:** MAPE 11.303% vs target ≤ 8%, time saving 8.078% vs target 15–25% (simulation). Report gaps honestly.
- **Agreed formulas (quote exactly if used):** `W_eff = Length/(Speed_base × CF(t)) + d_signal + ΔW_hazard`; `d_signal = R²/(2C) × CF`; flood tiers H < 0.05 → no penalty; 0.05 ≤ H ≤ H_safe → `W_base × [1 + 2.0 (H−0.05)/(H_safe−0.05)]`; H > H_safe → ∞; H > 0.50 → ∞ for all; CLOSED → ∞; H_safe = 0.20 / 0.25 / 0.30 / 0.50 m (scooter / sedan / manual motorbike / SUV).
- **Phased prompt history (the "many prompts" of this vibe-coding process).** Copies are in `.lab04_inputs/prompts/` in the repo root (untracked, placed there for you):
  1. `BUILD_PROMPT_osm-routing.md` / `BUILD_PROMPT_osm-routing_CODEX.md` (1 Nov) — initial spec + build mega-prompt.
  2. `CODEX_PROMPT_fix-and-selfgrade.md` (1 Nov) — fix tasks F1–F10, strict self-grade loop.
  3. `CODEX_PROMPT_thanhda-refresh.md` (2 Nov) — Thanh Đa road refresh (Round 3).
  4. FABDEM elevation increment (3 Nov) — no prompt file; reconstruct from commits `08338a9`, `dcabf06` and `docs/routing/ELEVATION.md`.
  5. `CODEX_PROMPT_lab04.md` — this prompt (6 Nov).
  If `.lab04_inputs/` is missing, reconstruct the phase list from `git log` and `docs/routing/PROGRESS.md` and note it.

## 2. Output layout (create exactly this)

Work on a new branch `docs/lab04-25125051` created from `feat/osm-routing`. Everything goes under `lab04/25125051_Lab04/`:

```
lab04/25125051_Lab04/
  README.md                         # index: the 5 required items → file paths, how to run, how to verify
  01_source_code/
    FEATURE_SCOPE.md                # which files/dirs ARE the feature, LOC per file, commit that introduced each, Bảo's role
    feature_files.txt               # exact repo-relative paths (src, tests, benchmarks, data manifests, viewer)
    source_snapshot.zip             # `git archive` of the feature paths at the final commit (exclude large .graphml.gz if > 20 MB; list them instead with SHA-256)
    route_demo_viewer/              # NEW in this lab (§3): app.py, render.py, README.md, requirements-viewer.txt, tests/
  02_screenshots/
    S01_cli_scooter_flood.png ...   # ≥ 8 PNGs, see §3.4
    SCREENSHOTS.md                  # caption per image: scenario, input, output, command, commit hash, timestamp
  03_development_report/
    Lab04_Report_25125051.md        # main report (§6)
    Lab04_Report_25125051.pdf       # rendered PDF of the same, with diagrams as images
    diagrams/                       # *.mmd source + rendered *.svg and *.png for every diagram
    speckit/                        # spec.md, plan.md, tasks.md for (a) reconstructed M2/M8, (b) forward viewer increment
    prompts/                        # copies of the phased prompts, each with a 3-line header: date, phase, outcome commit(s)
  04_git_logs/
    git_log_feature_oneline.txt     # feature paths, whole history
    git_log_feature_full.txt        # `git log --stat --date=iso` for feature paths
    git_log_graph_all.txt           # `git log --graph --oneline --decorate --all`
    git_log_lab04_increment.txt     # only commits of this run
    git_log_feature.csv             # hash,author,date,subject,files_changed,insertions,deletions
    git_shortlog.txt                # `git shortlog -sne` for feature paths
    LOG_INFO.md                     # exact commands used, branch, HEAD hash, generation time, how to regenerate
  05_ai_declaration/
    AI_Usage_Declaration_Lab04_25125051.md
    AI_Usage_Declaration_Lab04_25125051.pdf
  verify_submission.py              # §8 checker
  VERIFICATION_REPORT.md            # output of the checker, final run
  BLOCKERS.md                       # only if something could not be done
dist/25125051_Lab04.zip             # the whole folder zipped (git-ignored or committed if < 50 MB)
```

## 3. The genuine Spec-Kit increment: Route Demo Viewer

### 3.1 Phase order (must be visible in git history as separate commits)
1. `docs(lab04): constitution and spec for route demo viewer` — try real Spec Kit first: `uvx --from git+https://github.com/github/spec-kit.git specify init --here --ai codex` in a temp dir (or `specify` if installed), and follow its `/constitution → /specify → /plan → /tasks → /implement` flow, copying its outputs into `03_development_report/speckit/viewer/`. **Fallback** if Spec Kit cannot be installed/used: write `constitution.md`, `spec.md`, `plan.md`, `tasks.md` by hand following Spec Kit's template sections (User Scenarios & Testing with Given/When/Then, Functional Requirements FR-xxx, Key Entities, Success Criteria SC-xxx, Assumptions; plan: Technical Context, Constitution Check, Project Structure; tasks: numbered T001… with [P] for parallelisable, file paths, dependencies). Record which route was used in the report.
2. `docs(lab04): implementation plan for route demo viewer`
3. `docs(lab04): task breakdown for route demo viewer`
4. One or more `feat(lab04): …` / `test(lab04): …` commits implementing the tasks (tests first where practical).
5. `docs(lab04): screenshots, report, logs and AI declaration`

### 3.2 Viewer spec (what to build)
A small **Streamlit** app (`route_demo_viewer/app.py`) that **only calls the public M2/M8 API** (`smartroute.routing.api.plan_route` or whatever `docs/routing/INTEGRATION.md` documents — read it first) and shows the feature working:
- Inputs (sidebar): origin and destination (preset Bình Thạnh landmarks from the existing demo manifest `docs/routing/evidence/demo_manifest.csv`, plus manual lat/lon), vehicle (scooter / sedan / manual motorbike / SUV), cost model (V1 shortest / V2 / V3 full), algorithm (Dijkstra / A*), departure time, and a hazard overlay selector: none / preset flood on a named street with depth slider (0–0.6 m) / closure.
- Outputs: map of the route (Folium via `streamlit-folium` if installable; fallback: matplotlib/osmnx static plot rendered with `st.pyplot`), plus a metrics panel: status (OK / NO_SAFE_ROUTE / UNREACHABLE…), ETA (s), distance (m), number of edges, max flood depth on route vs H_safe, verifier result, runtime (ms), and up to 2 alternatives if the API provides them. Show the hazard edges in red and pruned (∞) edges dashed.
- `render.py` holds pure functions (build figure / map, format metrics) so they can be unit-tested without Streamlit.
- Offline: loads the committed graph cache; no network calls at runtime.
- Non-goals: no edits to M2/M8 logic, no new cost model, not a replacement for the team's integrated UI.
- Success criteria: SC-1 every preset scenario renders in < 5 s after graph load on the dev machine; SC-2 for the flood scenario the scooter route avoids the flooded edge while the SUV may use it (assert from API output, not from the picture); SC-3 closure scenario shows a different path or NO_SAFE_ROUTE; SC-4 viewer tests pass; SC-5 full routing gate still green.

### 3.3 Viewer tests (`route_demo_viewer/tests/`)
- Unit tests for `render.py` (metric formatting, colour mapping, hazard-edge highlighting) on the small OSM fixture graph.
- Scenario test: flood depth 0.30 m on the chosen preset street → scooter (H_safe 0.20) route contains no edge with H > 0.20; SUV (0.50) route cost ≤ scooter route cost.
- Closure test → closed edge never in route.
- Smoke test: `streamlit run` in headless mode starts and serves HTTP 200 within 60 s (skip with a clear reason only if Streamlit cannot be installed — then the static fallback must be tested instead).

### 3.4 Screenshots (≥ 8, all real, all from this run)
Take browser screenshots with **Playwright** (headless Chromium, 1440×900, deviceScaleFactor 2) of the running Streamlit app, and terminal screenshots by running the existing CLI and rendering the captured stdout to PNG (e.g. `rich` `Console(record=True).save_svg` then convert, or PIL monospace render) with the command line visible at the top. Required set:
1. `S01_cli_scooter_flood.png` — existing CLI, scooter through a flooded street (input + output visible).
2. `S02_cli_suv_flood.png` — same OD, SUV: different route/ETA.
3. `S03_viewer_normal.png` — viewer, clear weather, V3 A*.
4. `S04_viewer_flood_scooter.png` — flood 0.30 m, scooter avoids it (red edge visible, route around it).
5. `S05_viewer_flood_suv.png` — same flood, SUV.
6. `S06_viewer_closure.png` — closure → reroute or NO_SAFE_ROUTE status.
7. `S07_viewer_dijkstra_vs_astar.png` — same query both algorithms, equal cost, different runtime/expanded nodes if exposed.
8. `S08_tests_green.png` — terminal render of the routing quality gate + viewer tests passing (counts and coverage visible).
Optional: `S09_elevation_export.png` (FABDEM RoadInput export run), `S10_graph_extent.png` (copy of the existing evidence chart, captioned as existing evidence, not a new run).
Each image: ≥ 1000 px wide, no personal data, caption entry in `SCREENSHOTS.md` with the exact command, inputs, observed output and HEAD hash. Write the Playwright script to `route_demo_viewer/capture_screenshots.py` so it is reproducible.

## 4. Dependency graph (run in parallel where marked)

```
A  Baseline: git status, branch, fresh venv, full routing gate → 04_git_logs/../baseline_gate (store in 03_development_report/evidence/)
├─ B  [P] Feature scope inventory → 01_source_code/FEATURE_SCOPE.md, feature_files.txt
├─ C  [P] Prompt history + reconstructed spec/plan/tasks for M2/M8 → speckit/m2m8/, prompts/
├─ D  Viewer: constitution → spec → plan → tasks (commits 1–3)   (needs A)
│   └─ E  Viewer implementation + tests (commit 4)               (needs D)
│       └─ F  Screenshots S01–S08                                  (needs E; S01/S02/S08 can start after A)
├─ G  [P] Mermaid diagrams (§6.2) → diagrams/ (needs B, C; the viewer diagrams need D)
H  Development report MD → PDF (needs B, C, F, G)
I  AI usage declaration MD → PDF (needs C, E)
J  Final commit, then git logs (needs H, I — logs must include the final docs commit; regenerate after the last commit, amend nothing)
K  verify_submission.py → VERIFICATION_REPORT.md; fix and loop until all pass (needs J)
L  Zip, push branch, open draft PR into `demo` (never `main`) if `demo` exists on origin; final summary
```
Note on J: the log files are committed in a final `docs(lab04): export git commit logs` commit; state in `LOG_INFO.md` that this last commit is not contained in its own log files, and give its hash in `VERIFICATION_REPORT.md`.

## 5. Acceptance tests per node (subagent contracts)
- **A:** gate output saved; all tests pass (record counts); if anything fails on a clean checkout, stop that branch of work, record in BLOCKERS.md and FIX_LOG, do not "fix" by weakening.
- **B:** every path in `feature_files.txt` exists at HEAD; each listed file has ≥ 1 commit by `ntbaoheyhey` or `Nguyen Thai Bao` (check with `git log --format=%an -- <path>`); teammates' files excluded.
- **C:** every reconstructed artefact begins with the line `> Reconstructed retrospectively on <YYYY-MM-DD> from <sources>`; each phase maps to ≥ 1 real commit hash that exists (`git cat-file -e`).
- **D/E:** spec has ≥ 3 user stories with Given/When/Then, ≥ 8 FR-xxx, ≥ 4 SC-xxx; tasks.md has ≥ 10 tasks each with a file path; every task is either done (`[x]`) with the commit hash or explicitly deferred with a reason; viewer tests pass; routing gate still passes unchanged; `git diff feat/osm-routing -- src/smartroute/routing` is empty (unless a justified fix commit exists).
- **F:** ≥ 8 PNGs, each opens, width ≥ 1000 px, distinct content (perceptual hash differs), referenced in SCREENSHOTS.md and in the report.
- **G:** every `.mmd` renders without error to SVG and PNG (`npx -y @mermaid-js/mermaid-cli mmdc`; fallback: render via Playwright with a pinned local mermaid bundle from npm); diagrams reflect the real code (class/module names match files).
- **H:** report passes the heading check in §6.1, word count 3,000–6,000 (excluding code/tables), every number has a file citation, PDF exists and contains all diagram images.
- **I:** declaration lists every AI tool actually used (at least: OpenAI Codex for implementation/tests/docs across phases; Claude (Anthropic) for writing/refining the phased build prompts and this Lab04 prompt; any other tool found in the history), per phase, with what the AI did, what the human did, how output was verified; human-attestation fields left blank.
- **J:** all log files non-empty; every hash in `git_log_feature.csv` resolves; CSV row count == oneline line count.

## 6. The development report (`Lab04_Report_25125051.md`)

### 6.1 Required structure (exact H2 headings, in this order)
1. `## 1. Student and Feature` — name, ID, group, course, feature name, repo + branch + final commit hash, one-paragraph summary, link to the five submission items.
2. `## 2. Feature Overview` — problem the feature solves inside SmartRoute, inputs/outputs, boundary (Bình Thạnh), how it plugs into teammates' modules (M5 flood, signals, hazard overlay, UI). Include the C4 context/container diagram.
3. `## 3. Development Method: Phased Vibe-coding` — why phased/spec-driven instead of one prompt; the method used (Spec Kit for the viewer increment; Spec-Kit-shaped phased mega-prompts for M2/M8); a phase timeline table: phase · date · prompt file · goal · main commits · outcome · what went wrong / was learned. Explain how consistency across prompts was kept (frozen contracts in `types.py`/`INTEGRATION.md`, integrity rules, golden regression, frozen truth params, self-grade loops).
4. `## 4. Specification` — user stories, functional requirements, success criteria for M2/M8 (reconstructed, labelled) and the viewer (forward). Link the speckit files.
5. `## 5. Design Artifacts` — chosen diagrams (§6.2) with one-paragraph explanation each and why the others from the lab's list were not chosen.
6. `## 6. Plan and Task Breakdown` — architecture/plan decisions, task list summary, dependency graph; link `tasks.md`.
7. `## 7. Implementation` — key modules and responsibilities, core algorithm (A*/Dijkstra with ∞-pruning, vehicle-aware costs, FIFO time dependence, verifier), the viewer, notable design decisions (cite `DECISIONS.md`), short code excerpts (≤ 15 lines each).
8. `## 8. Verification and Results` — gates (tests, coverage, ruff, mypy, perf), key measured results with citations, screenshots embedded with captions, KPI scorecard including the NOT MET items and why.
9. `## 9. Iterations and Changes Driven by Feedback` — Round 0 → 3 self-grades, F1–F10 fixes, Thanh Đa refresh, FABDEM; before/after numbers from `fix_before_after.csv` and SELF_GRADE files.
10. `## 10. My Contribution` — honest split: what Bảo did (owned the module; wrote/directed the specs and phased prompts; chose scope, formulas with the team, reviewed outputs and evidence, ran/pushed, coordinated integration contracts with teammates — **only state actions evidenced in commits, prompts or docs; anything else goes in a `[TO CONFIRM BY BẢO]` bullet**) vs what the AI agents produced. Include the lab's note: if parts were generated by AI, describe the student's own contribution. End with a blank checklist for Bảo: read modules X/Y/Z, re-run the gate, can explain A*, ∞-pruning, H_safe tiers, FIFO.
11. `## 11. Limitations and Next Steps` — FABDEM ~30 m and EGM2008 datum, simulated ETA/flood, MAPE and saving gaps, remaining road gaps, pending human review, merge into `demo` still to check.
12. `## 12. Reproducibility` — exact commands (venv, gate, CLI demo, `streamlit run`, screenshot capture, `verify_submission.py`).
13. `## References` — Spec Kit repo, Mermaid, OSMnx, NetworkX, Hart–Nilsson–Raphael 1968, Dijkstra 1959, FABDEM (Hawker et al. 2022), OpenStreetMap ODbL, GADM 4.1, Streamlit.
Appendix: `## Appendix A. AI Usage Summary` (one table, link to full declaration), `## Appendix B. Submission Checklist` (the §8 table with PASS marks from the final verifier run).

### 6.2 Diagrams (Mermaid, ≥ 6, each in its own `.mmd`)
Pick those that suit the feature; minimum set:
1. `c4_context.mmd` — C4 context: driver/user, SmartRoute, OSM, FABDEM, teammates' modules (C4 Mermaid syntax `C4Context` or a flowchart styled as C4 if the renderer fails).
2. `c4_container.mmd` — containers/components: graph builder, cache, cost models, search core, verifier, API/CLI, viewer, M5 export.
3. `use_case.mmd` — actors (driver, teammate module, developer) and use cases (plan route, compare vehicles, apply hazard overlay, export elevation, rebuild graph).
4. `activity_plan_route.mmd` — activity flow of `plan_route` from request to verified result, including ∞ pruning and NO_SAFE_ROUTE branch (may extend existing `flowchart.mmd`).
5. `sequence_viewer.mmd` — user → Streamlit viewer → API → search → verifier → render (extend existing `sequence.mmd`).
6. `state_route_status.mmd` — state machine of a route request / edge hazard status (normal → penalised → impassable → closed), consistent with the formulas.
7. `package.mmd` — package/module dependency diagram generated from real imports (derive with a small AST script; no invented modules).
8. Optional: `user_journey.mmd` (Mermaid `journey`) for a scooter driver in a flooded evening peak; `phases_timeline.mmd` (Mermaid `timeline` or `gantt`) of the phased prompts.

### 6.3 PDF rendering
Render MD → PDF with pandoc + a LaTeX engine if available; fallback: MD → HTML (python-markdown) → PDF via Playwright Chromium `page.pdf()`. Diagrams embedded as PNG/SVG, screenshots embedded, A4, page numbers, title block with name/ID/group/date. Check the PDF has ≥ the number of images referenced (use `pdfimages -list` or PyMuPDF).

## 7. AI usage declaration (`05_ai_declaration/`)
Follow the structure of `docs/reports/AI_Declaration.md` (summary table → what AI was not used for → statement of responsibility) but scoped to Lab04 / M2/M8:
- Table rows per phase (initial build, fix & self-grade rounds 0–3, Thanh Đa refresh, FABDEM, Lab04 viewer + package): tool, model/agent if known (do not invent model versions — write "OpenAI Codex (version not recorded)" if unknown), what the AI did, what the human did, verification performed (with evidence path), where it appears (paths).
- Prompt-writing assistance: Claude (Anthropic) helped Bảo draft the phased Codex prompts; Bảo decided scope and requirements with the team.
- Runtime statement: no LLM is used in route computation or cost evaluation.
- Statement of responsibility with blank signature/date and the `TO BE COMPLETED BY NGUYỄN THÁI BẢO` review checklist. Keep the "human review pending" status until he completes it.
- Also append a short dated "Lab04 package — <date>" entry to `docs/reports/AI_Declaration.md` (append only; do not edit earlier entries).

## 8. Requirements checklist — `verify_submission.py` must check every row and exit non-zero on any FAIL

| # | Requirement (source) | Automated check |
|---|---|---|
| R1 | Source code of the feature (PDF item 1) | `01_source_code/feature_files.txt` paths all exist; `FEATURE_SCOPE.md` exists; `source_snapshot.zip` opens and contains every listed non-excluded path; viewer code present |
| R2 | Source code runs | routing gate log in evidence shows 0 failures; viewer tests pass when re-run by the checker (`pytest lab04/25125051_Lab04/01_source_code/route_demo_viewer/tests -q`) |
| R3 | Feature behaviour unchanged | `git diff feat/osm-routing -- src/smartroute/routing` empty, or every change has a `fix:` commit + FIX_LOG entry |
| R4 | Screenshots of the feature in action (PDF item 2) | ≥ 8 PNGs, each width ≥ 1000 px, pairwise distinct, each captioned in `SCREENSHOTS.md` with command + input + output + hash, each embedded in the report |
| R5 | Screenshots show input, output, a demonstrative scenario | `SCREENSHOTS.md` has scooter-vs-SUV flood pair and closure case; captions contain "Input:" and "Output:" |
| R6 | Development report (PDF item 3) | MD and PDF exist; all 12 H2 headings + References + 2 appendices present in order; 3,000–6,000 words; PDF page count ≥ 8 |
| R7 | Report describes how the feature was developed with a phased/spec method (PDF §2) | phase timeline table present with ≥ 5 phases, each with ≥ 1 resolvable commit hash; `speckit/viewer/{spec,plan,tasks}.md` exist; `speckit/m2m8/*` start with the "Reconstructed retrospectively" line |
| R8 | Spec-driven phases visible in history (PDF §2) | git log on `lab04/` shows spec → plan → tasks → feat/test commits in that chronological order |
| R9 | Design artifacts as Mermaid (PDF §1) | ≥ 6 `.mmd` files, each rendered to SVG and PNG, each referenced in the report; ≥ 5 distinct diagram types from the lab's list |
| R10 | Own contribution described (PDF note) | `## 10. My Contribution` present, contains a human checklist, contains no unqualified claim that Bảo reviewed the code |
| R11 | Git commit log files (PDF item 4) | all six log files + LOG_INFO.md non-empty; every hash resolves; CSV rows == oneline lines; Lab04 increment log non-empty |
| R12 | AI usage declaration files (PDF item 5) | MD + PDF exist; mentions Codex and Claude; has per-phase table; responsibility section with blank signature; group `AI_Declaration.md` has a new appended Lab04 entry and earlier text unchanged (`git diff` shows only additions) |
| R13 | Numbers are sourced | every number in report §8–§9 that looks like a metric (%, ms, tests, nodes, edges) appears in a cited evidence file (checker greps a list of extracted numbers against `docs/routing/evidence/` and the new evidence folder; report any unsourced number and FAIL) |
| R14 | Honesty labels | "simulation" appears near every simulated KPI; NOT MET KPIs (MAPE, saving) are reported as NOT MET |
| R15 | Package integrity | `README.md` index maps the 5 items to paths; `dist/25125051_Lab04.zip` exists and contains the whole folder; no file > 50 MB; no secrets (grep for `token`, `sk-`, `ghp_`, `password`) |
| R16 | Branch hygiene | current branch `docs/lab04-25125051`; `main` and `demo` untouched by this run; pushed to origin |

Loop: run the checker → for each FAIL fix the cause (never the check) → re-run. Stop after all PASS, or after 5 loops with the remaining FAILs written to `BLOCKERS.md`. Save the final output in `VERIFICATION_REPORT.md` and copy the PASS table into Appendix B of the report (regenerate the PDF after).

## 9. Delivery
1. Conventional commits only, small and in phase order (§3.1, §4-J). Commit trailer on each: `Lab04: 25125051`.
2. `git push -u origin docs/lab04-25125051`. If `demo` exists on origin, open a **draft** PR into `demo` titled `docs(lab04): Nguyễn Thái Bảo M2/M8 Lab04 package`; never into `main`. If push fails on auth, stop and tell the human the exact command to run.
3. Remove `.lab04_inputs/` from the working tree only after its prompts are copied into `03_development_report/prompts/` (never commit `.lab04_inputs/` itself).
4. Final message (≤ 20 lines): branch + final hash, zip path and size, the R1–R16 table with PASS/FAIL, anything in BLOCKERS.md, and the exact list of things Bảo must still do by hand: (a) read the code and complete the review checklist, (b) sign/date the AI declaration, (c) confirm the `[TO CONFIRM BY BẢO]` bullets in §10, (d) upload the zip (or the folder) to the course submission page.

## 10. OPTIONAL phase — bridge/tunnel edge elevation (run ONLY after §9 is fully done)

**Gate:** start this phase only if all R1–R16 PASS, `dist/25125051_Lab04.zip` exists, the branch `docs/lab04-25125051` is pushed, and it is earlier than 21:30 ICT. If any condition fails, skip this phase and say so in the final message. This phase must **never** change the Lab04 branch, its zip, its report or its logs.

**Problem:** FABDEM is a bare-earth DEM, so the 119 (G-B) / 86 (G-A) bridge or tunnel edges are flagged as missing elevation in `data/graphs/elevation/` and the M5 RoadInput export (see `docs/routing/ELEVATION.md`).

**Do (on a separate branch `feat/bridge-elevation` created from `feat/osm-routing`, not from the Lab04 branch):**
1. Write the acceptance tests first (`tests/routing/test_bridge_elevation.py`).
2. For each `bridge=*` edge: estimate deck elevation by linear interpolation along the edge between the terrain elevations of the nearest non-bridge approach nodes on each side (walk the graph up to 300 m to find them); if an OSM `layer`/`bridge:height`/`ele` tag exists, prefer it and record that. For each `tunnel=*` edge: do **not** invent a depth — keep terrain z for the portals, mark the edge `elevation_source="tunnel_portal_interpolated"`, and keep it flagged for M5 as "enclosed / not surface-flood-exposed".
3. Every edge gets an explicit `elevation_source` ∈ {`fabdem`, `bridge_interpolated`, `bridge_osm_tag`, `tunnel_portal_interpolated`, `missing`}; nothing becomes a silent 0. Edges with no usable approach node stay `missing`.
4. Tests: no bridge edge has z = 0 unless both approaches are 0; interpolated z lies between the two approach values (±0.01 m); counts of each `elevation_source` match the meta JSON; the RoadInput export schema check still passes; the full routing gate, golden regression and perf gate pass **unchanged** (routing benchmarks still use the frozen base graphs).
5. Regenerate only the enriched elevation outputs under `data/graphs/elevation/` and the RoadInput export; update `ELEVATION.md` (method, counts before/after, limitations: assumes linear deck profile, ~30 m DEM, EGM2008 datum) and add a before/after row to `docs/routing/evidence/fix_before_after.csv`.
6. Conventional commits, push `feat/bridge-elevation`, open a **draft** PR into `demo` if `demo` exists (never `main`). Add one line to the final message: branch, hash, before/after missing-edge counts, gate result.

Do **not** touch the ETA/MAPE or time-saving KPIs in this run (high risk, out of scope).
