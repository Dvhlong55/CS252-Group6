# CODEX PROMPT — Merge Dy's `demo` branch into `demo_fix` (W9 benchmarks + RSS/crowd consensus)

> Paste everything below the line into Codex at the root of `CS252-Group6`. Network is needed only for `git fetch` / `git push`. Work on `demo_fix`. Never touch `main`, never force-push, never rewrite teammates' history.

---

## GOAL
Bring the genuinely new work from `origin/demo` (myNameIsDy, HEAD `ffaeefe` as of 2026-12-01 07:11 ICT) into `demo_fix`, fix the four known defects it carries, regenerate its stale W9 evidence on demo_fix's code, and push `demo_fix` **only when the full test suite is green**. Every audit fix and final-report conformance fix already on `demo_fix` must survive unchanged.

## 0. Anti-context-loss rules (do first, follow throughout)
1. Create `docs/merge_logs/MERGE_DY_DEMO_STATE.md` with a node table for steps 1–8 below (TODO / IN PROGRESS / DONE / BLOCKED, commit hash, check result) and a "Next action" line. Update it after every step. Copy this prompt to `docs/merge_logs/CODEX_PROMPT_merge-dy-demo.md`.
2. Log every command you run and its exit code to `docs/merge_logs/merge_dy_demo_commands.log`.
3. If you lose track, re-read the state file and this prompt from disk and continue from the first step that is not DONE.

## 1. Context (already established — verify, do not re-investigate at length)
- Pre-merge analysis was done against `origin/demo_fix = 31fa20d`. Merge base of the two branches = `91cc956`. `demo` has 4 commits that `demo_fix` lacks: `f7e55fe` (RSS + crowd consensus gate, PWA/GPS), `441d856` (Risa4224, W9 benchmarks), `90ce983` and `ffaeefe` (Dy's merges into demo).
- **Another merge may land first:** `feat/flood-predictor` (`09d3a2a`, GPS flood-map UX + a QĐ11 patch) is being merged into `demo_fix` separately. So `origin/demo_fix` may now be newer than `31fa20d`. Always start from the **latest** `origin/demo_fix` (Step 1). If that merge has not been pushed yet, proceed anyway from what is on origin; do not try to merge flood-predictor yourself.
- A simulated three-way merge (`git merge-tree --write-tree origin/demo_fix origin/demo` at `31fa20d`) had **no conflicts** and changed exactly 16 files (+963/−6):
  - from `feat/benchmark-w9` (12 files, all new): `tests/benchmark/departure_time_benchmark.py`, `hub_benchmark.py`, `make_charts_w9.py`, `mape_gmaps.py`, `place_coords.csv`, `W9_departure_SC1.csv`, `W9_departure_SC2.csv`, `W9_departure_SC3.csv`, `W9_departure_summary.csv`, `W9_hub.csv`, `W9_departure_travel_time.png`, `tests/test_suite/test_benchmark_w9.py` (exact paths: check `git show --stat 441d856`).
  - from `feat/week9-crowd-mobile` (4 files): `docs/crowd_probability/SCHEMA_SPEC.md` (new), `tests/crowd_consensus/test_rss_consensus.py` (new), `src/smartroute/crowd_consensus/filter.py` (adds `source_type`/`source_id`, default confidence 0.85 for `rss_news`, skips a prior report with the same `source_id`), `src/smartroute/hazard_parser/consensus_adapter.py` (`ConsensusBridge` defaults to the real `CrowdConsensusFilter`, accepts a 3-value result, copies the aggregated depth into the report).
  - `f7e55fe`'s changes to `build_ui.py`, `server.py`, `smartroute_demo.html`, `manifest.json` are already in the merge base, so the merge brings nothing new for them. If your merge shows a diff in any of these files, treat it as unexpected and investigate (Step 3).
- Known defects carried in by `demo`:
  - **D1** `consensus_adapter.py` has two `except ImportError:` clauses in a row; the second (which defines the fallback `MockDuyConsensusFilter`) is unreachable.
  - **D2** `hub_benchmark.py` imports `smartroute.routing.hub.plan_with_hub`, which does not exist on either branch. `demo_fix` has `smartroute.routing.multimodal.plan_multimodal`. That is why the `hub_status` column in `W9_hub.csv` is empty.
  - **D3** All W9 result CSVs and the PNG were produced on demo's older code, before demo_fix's QĐ5 (alpha time-risk), QĐ18 (two-leg V_hub transfer) and F-0001 (H ≥ H_safe impassable) changes. They must be regenerated.
  - **D4** `test_rss_consensus.py` needs `pydantic` and was never run.

## 2. Protected invariants (must hold after the merge — check each in Step 6)
| ID | Invariant | How to check |
|---|---|---|
| P1 | F-0001: depth ≥ H_safe is impassable (not `>`) in routing and server custom-clearance | `grep -n "H_safe\|h_safe" src/smartroute/routing/*.py`; tests `-k "H_safe or F0001 or clearance"` pass |
| P2 | QĐ5 alpha time-risk objective | `git diff <pre-merge-demo_fix> HEAD -- src/smartroute/routing/costs.py src/smartroute/routing/config.py src/smartroute/routing/routing_config.yaml` is empty (except D2 changes, which must not touch these) |
| P3 | QĐ18 two-leg V_hub transfer (`multimodal.py`, `api.py`) | same diff check, empty |
| P4 | N-01: `/api/consensus` official-report bypass is closed when `SMARTROUTE_DEV_KEY` is unset | `git diff <pre> HEAD -- server.py` empty; its test passes |
| P5 | Crowd filter keeps demo_fix rules: `TAU_CONF = 0.80`, distinct reporters by default, explicit `depth_cm`/`depth_m` units, rejects negative/non-finite depth, Noisy-OR check after the loop | read merged `filter.py`; demo's `source_type`/`source_id` logic sits **on top**, never replacing these |
| P6 | `smartroute_demo.html` is **not** rebuilt from a stale `build_ui.py` | `git diff <pre> HEAD -- smartroute_demo.html build_ui.py` empty. Do not run `build_ui.py` in this task |
| P7 | `web/services.py`, report-conformance tests (`tests/routing/test_report_conformance_core.py`, `tests/test_suite/test_report_conformance_modules.py`) unchanged and passing | diff empty + tests pass |
| P8 | Golden routes unchanged | `git diff <pre> HEAD -- tests/routing/golden/` empty |

`<pre>` = the `origin/demo_fix` SHA you recorded in Step 1.

## 3. Steps

**Step 1: Sync.** `git fetch origin --prune`. `git switch demo_fix` and `git merge --ff-only origin/demo_fix`. If ff-only fails because local demo_fix has unpushed commits, STOP and write it to the state file (do not reset, someone may be mid-merge). Record `PRE=$(git rev-parse HEAD)` in the state file. Confirm `git rev-parse origin/demo` is `ffaeefe` (if newer, list the extra commits with `git log --stat ffaeefe..origin/demo` and include them only if they touch the same 16-file scope; otherwise STOP and report).

**Step 2: Pre-flight.** Create `.venv` if needed and make sure `pydantic` is installed (`pip install -r requirements.txt`; add `pydantic` to requirements only if a module imports it and it is missing there). Run the full suite on `PRE`: `python -m pytest -q 2>&1 | tee docs/merge_logs/pytest_pre.txt`. Note the pass/fail counts; this is the baseline.

**Step 3: Merge.** `git merge --no-ff origin/demo -m "Merge origin/demo (Dy: W9 benchmarks, RSS/crowd consensus) into demo_fix"`.
- If there are conflicts (possible if flood-predictor touched the same files): resolve so that every invariant in §2 holds, keeping demo_fix's version for P1–P8 files and taking demo's additions only where they are additive. Record each conflict and the resolution in `docs/merge_logs/MERGE_DY_DEMO_NOTES.md`.
- Run `git diff --stat $PRE HEAD`. Expected: only the 16 files above. Any other file changed → investigate, explain in NOTES, and revert that file to `$PRE` unless it is clearly a needed additive change.

**Step 4: Fix D1.** In `consensus_adapter.py`, merge the two `except ImportError:` branches into one that correctly falls back to `MockDuyConsensusFilter` when the real filter cannot be imported. Add a test that monkeypatches the import to fail and asserts the bridge falls back to the mock without crashing. Commit: `fix(consensus): make the mock-filter fallback reachable`.

**Step 5: Fix D2 and D3.**
- Point `hub_benchmark.py` at `smartroute.routing.multimodal.plan_multimodal` (read its signature; adapt arguments and the result fields used for `hub_status`, hub name, legs, total time). Do not modify `multimodal.py` itself.
- Add/extend `test_benchmark_w9.py` so it fails if `W9_hub.csv` has an empty `hub_status` column or if the import path does not resolve.
- Regenerate every W9 artifact on the merged code with a fixed seed: `departure_time_benchmark.py` → `W9_departure_SC1/2/3.csv`, `W9_departure_summary.csv`; `hub_benchmark.py` → `W9_hub.csv`; `make_charts_w9.py` → `W9_departure_travel_time.png`. `mape_gmaps.py`: if it needs a Google Maps API key or network, do NOT fabricate output; leave its existing data and note "not rerun: needs API key" in NOTES.
- Write `docs/merge_logs/W9_RERUN.md`: command, seed, HEAD SHA, and a before/after table of key numbers (from `origin/demo` vs regenerated) with a one-line explanation per notable change (e.g. due to H ≥ H_safe or QĐ18).
- Commits: `fix(bench): run W9 hub benchmark through plan_multimodal` and `docs(bench): regenerate W9 evidence on demo_fix routing (QĐ5/QĐ18/F-0001)`.

**Step 6: Verify invariants.** Run every check in §2 and paste the outputs into `docs/merge_logs/INVARIANTS.md` as a P1–P8 PASS/FAIL table. Any FAIL → fix (restore demo_fix behaviour), re-check, and log it.

**Step 7: Full test suite.** `python -m pytest -q 2>&1 | tee docs/merge_logs/pytest_post.txt`. Requirements:
- `tests/crowd_consensus/test_rss_consensus.py` (D4) runs and passes with pydantic installed.
- Zero failures. If a failure is also present in `pytest_pre.txt` and is caused purely by the environment (missing network or API key), list it in NOTES with the reason; anything else must be fixed. Never skip, xfail, delete or weaken a test or threshold to get green.
- After any fix, re-run only the failing tests until green, then run the full suite once more.

**Step 8: Push.** Only if Step 6 is all PASS and Step 7 is green: commit the merge_logs files (`docs(merge): log Dy demo merge, invariants and test results`), then `git fetch origin` again. If `origin/demo_fix` moved since `PRE` (e.g. flood-predictor landed), `git merge origin/demo_fix` (no rebase, no force), re-run Steps 6–7, then `git push origin demo_fix`. Never force-push.

## 4. Final message (≤ 15 lines)
New HEAD SHA; `PRE` SHA; list of files changed vs `PRE`; P1–P8 table; pytest pre/post counts; W9 before/after headline numbers; anything not rerun (e.g. MAPE) and why; any conflict resolutions; push result.

## 5. Integrity rules
Never change thresholds, `TAU_CONF`, golden records, report-conformance tests, or routing behaviour; never fabricate benchmark output; never rebuild `smartroute_demo.html`; never touch `main` or force-push; never edit teammates' branches; if blocked, STOP and write the blocker to the state file instead of guessing.
