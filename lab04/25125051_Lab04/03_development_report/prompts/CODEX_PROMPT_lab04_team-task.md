# CODEX PROMPT — Lab04 addendum: align with Bảo's assigned sprint task (commit 878a5c6)

> Run this right AFTER `CODEX_PROMPT_lab04_fix-R2.md` and BEFORE `CODEX_PROMPT_lab04_policy-format.md`, in the same Codex session if possible. Repo root `CS252-Group6`. Deadline: Lab04 upload before 23:59 ICT 6 Nov 2026; finish this addendum by 21:30 ICT or stop and report.

---

## 0. Anti-context-loss
Read from disk first: `lab04/25125051_Lab04/STATE.md`, this file, and the integrity rules in `lab04/25125051_Lab04/03_development_report/prompts/CODEX_PROMPT_lab04.md` §0.3. Copy this file into that `prompts/` folder. Add `## Follow-up run: team task alignment` to STATE.md with nodes T1–T4, update + commit after each. If you lose track, re-read STATE.md and this file and continue from the first node not DONE.

## 1. Source of truth
`git show 878a5c6:docs/logbooks/task_assignment_code_demo.md` (branch `demo`, by team lead Đỗ Viết Hoàng Long, 3 Nov 2026). Bảo's row:
- Task: use OSMnx to extract the OpenStreetMap graph of the pilot area (Bình Thạnh) and implement deterministic A*/Dijkstra that avoids edges whose cost rises (+/penalty).
- Branch: `feat/osm-routing`. Deliverable: OSMnx Bình Thạnh graph-loading module + router (A*/Dijkstra) supporting dynamic edge weights.
- Rules: scope hard-locked to Bình Thạnh (never the whole HCMC graph); never commit to `main`; work only on the assigned branch; conventional commit prefixes; finish and push by Thursday 23:59 (5 Nov); open a PR into `demo` for team review.
- Interface context: Tiến Dũng's `W(e,t) = base_cost + E[Delay] + ΔW_hazard` (importing Đức Toàn's `webster_delay`) feeds the router's dynamic weights; Phúc's Delta Overlay (after Duy's P7 filter) supplies hazards.

## 2. Nodes

**T1 — Evidence map (read-only).** For each requirement above, find the evidence: Bình Thạnh-only graph (GADM polygon + 400 m buffer, node/edge counts, no full-city download — cite `graph_builder.py`/meta JSON), A* and Dijkstra (`search.py`), avoidance of penalised/∞ edges (`costs.py`, safety sweep evidence), dynamic edge weights + adapters for W(e,t)/webster/Delta Overlay (`adapters.py`, `INTEGRATION.md`), pushed before Thu 23:59 (first and last feature commit timestamps on `origin/feat/osm-routing`, e.g. `dcabf06` 3 Nov), conventional commits (percentage of feature commits with feat/test/fix/docs/perf/chore prefixes), never committed to `main` (`git log origin/main` contains no commit by ntbaoheyhey after 21 Oct). Write the table to `lab04/25125051_Lab04/03_development_report/evidence/team_task_compliance.md` with columns: requirement · status (MET / PARTIAL / NOT MET) · evidence path/hash. Be strict and honest.

**T2 — The missing team PR.** The team rule is a PR from `feat/osm-routing` into `demo`. Check with `gh pr list --repo Dvhlong55/CS252-Group6 --state all --head feat/osm-routing` (if `gh` is unavailable or unauthenticated, record that and give the user the exact command/URL instead).
- If no open PR exists: if the R2 gate allow-list fix commit (from the previous run) touches only `benchmarks/routing/quality_gate.py`, `tests/routing/test_quality_gate_scope.py` and `docs/routing/FIX_LOG.md`, cherry-pick it onto `feat/osm-routing` (no `lab04/` files), run the routing gate there (must exit 0), push `feat/osm-routing`, then open a **draft** PR `feat/osm-routing → demo` titled `feat(routing): M2 Bình Thạnh OSM graph + M8 A*/Dijkstra router with dynamic edge weights`, body from `docs/routing/PR_BODY.md` plus a short "Task 878a5c6 compliance" section linking T1's table. Do **not** merge. Return to `docs/lab04-25125051` afterwards.
- PR #3 (`docs/lab04-25125051 → demo`) mixes the Lab04 package into the team branch, which the team rules do not ask for. Leave it as a draft and, if `gh` works, change its title to `[DO NOT MERGE] Lab04 personal package (Nguyễn Thái Bảo)` and add one line at the top of its body: "Personal coursework package; the team deliverable is the feat/osm-routing PR." Do not close or merge anything.

**T3 — Report and README updates.**
- Report §1/§2: state that the feature scope is Bảo's assigned sprint task from `878a5c6` (quote the task in one sentence, cite the file).
- Report §10 My Contribution: add the T1 compliance table (short form) as evidence of ownership; keep every `[TO CONFIRM BY BẢO]` bullet and the unticked checklist untouched.
- Report §11: list the team PR status honestly (opened as draft on <date> / not opened because <reason>), and that integration into the team Streamlit app is Hoàng Long's task.
- Lab04 `README.md` (and later the policy README via the build script): one line "Assigned task: 878a5c6 (feat/osm-routing → demo)".
- Re-render the report PDF.

**T4 — Re-verify.** Run `verify_submission.py` (all R rows must still PASS), re-export the git log files, rebuild the zip, push `docs/lab04-25125051`, update STATE.md. Final message ≤ 8 lines: T1 table summary (counts of MET/PARTIAL/NOT MET), team PR URL or manual command, PR #3 status.

## 3. Integrity
No merges; no edits to `main`, `demo` or teammates' branches/files; no edits to `src/smartroute/routing/`; never mark a requirement MET without evidence; never sign or tick anything for Bảo.
