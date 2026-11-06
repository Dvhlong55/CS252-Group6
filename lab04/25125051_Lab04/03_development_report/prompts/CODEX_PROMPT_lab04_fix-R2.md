# Follow-up request archive

The request below was executed in the R2 reconciliation run on 6 November 2026. Fix commit `d686502` and gate evidence commit `6cdca20` record the correction. Current acceptance results are in `../../VERIFICATION_REPORT.md`.

### Original record

````text
# CODEX PROMPT — Lab04 follow-up: reconcile the R2 scope audit, refresh the package (Nguyễn Thái Bảo, 25125051)

> Paste everything below the line into Codex (or GPT with repo access) at the root of `CS252-Group6`, branch `docs/lab04-25125051` (HEAD `d13ccce` or later). Network access is only needed for `git push`. Hard deadline: the refreshed zip must exist and be pushed **before 22:30 ICT on 6 Nov 2026** (submission closes 23:59). If anything below cannot finish by then, stop, keep the current zip (it is already submittable), and report.

---

## 0. Anti-context-loss rules (do these first, follow them throughout)
1. Read `lab04/25125051_Lab04/STATE.md`, `lab04/25125051_Lab04/BLOCKERS.md`, `lab04/25125051_Lab04/VERIFICATION_REPORT.md`, and the original prompt `lab04/25125051_Lab04/03_development_report/prompts/CODEX_PROMPT_lab04.md` (§0.3 integrity rules, §8 checklist, §9 delivery). Do not rely on memory.
2. Copy this prompt to `lab04/25125051_Lab04/03_development_report/prompts/CODEX_PROMPT_lab04_fix-R2.md`.
3. Add a section `## Follow-up run: R2 reconciliation` to STATE.md with a node table for steps 1–7 below (TODO / IN PROGRESS / DONE / BLOCKED, commit hash, check result) and a "Next action" line. Update and commit it after every step. If you lose track, re-read STATE.md and this prompt file from disk and continue from the first step not DONE.

## 1. Diagnosis (already established — verify, do not re-investigate at length)
- Lab04's official requirements are the five items (source, screenshots, development report, git commit logs, AI declaration). They are all present. R2 is our own stricter check, not a lab requirement.
- R2 fails only because `benchmarks/routing/quality_gate.py` ends with a **historical scope audit** that compares the diff since `2c06742` against an allow-list of paths written for the earlier fix-and-selfgrade round. The FABDEM increment (commits `08338a9`, `dcabf06`, 3 Nov) legitimately added six paths that the allow-list never got:
  `data/elevation/FABDEM_license.txt`, `data/elevation/FABDEM_readme.txt`, `data/elevation/binh_thanh_fabdem.meta.json`, `data/elevation/binh_thanh_fabdem.tif`, `docs/reports/AI_Declaration.md`, `requirements-elevation-download.txt`.
- Every executable check passes: 138 offline tests, ruff, mypy, coverage 92.96% (≥ 92%), per-module coverage, perf; 34 viewer tests.
- This is a stale policy list, not a failing behaviour test. Updating it to reflect already-reviewed, already-committed scope is a documented reconciliation, not weakening a gate — **provided** you follow §2 exactly.

## 2. Steps

**Step 1 — Confirm.** Run `git show --stat 08338a9 dcabf06` and confirm each of the six paths was introduced or modified by those FABDEM commits (or, for `docs/reports/AI_Declaration.md`, by an append-only declaration entry: check `git log -p -- docs/reports/AI_Declaration.md` shows only additions after `2c06742`). If any path was NOT changed by FABDEM or declaration commits, STOP this follow-up and record it in BLOCKERS.md — do not allow-list it.

**Step 2 — Reconcile the allow-list (one commit).** In `benchmarks/routing/quality_gate.py`, add exactly those six paths to the scope allow-list, each with a comment `# FABDEM increment 08338a9/dcabf06 (3 Nov 2026)` or `# append-only AI declaration`. Do **not** change the baseline commit, any threshold, any test selection, coverage minimum, perf limit, or any other check. Do not use wildcards. Add a `FIX_LOG.md` entry (docs/routing/FIX_LOG.md) explaining: what failed, why it is a stale policy list, the evidence from Step 1, and that no threshold changed. Commit: `fix(gate): allow-list FABDEM increment paths in historical scope audit`.
- Add a regression test (e.g. `tests/routing/test_quality_gate_scope.py`) that (a) asserts the six paths are in the allow-list, and (b) asserts a made-up path such as `src/other_team/foo.py` would still be rejected by the scope function. If the scope logic is not importable without running the whole gate, extract only the pure path-checking function into a helper in the same file (no behaviour change) and test that.

**Step 3 — Re-run the gate.** `python benchmarks/routing/quality_gate.py --label lab04_final_r2` → must exit 0 with all subchecks PASS. Save output to `lab04/25125051_Lab04/03_development_report/evidence/final_routing_gate.txt` (keep the old file renamed to `final_routing_gate_before_r2_fix.txt` for honesty). Re-run the viewer tests. Confirm `git diff feat/osm-routing -- src/smartroute/routing` is still empty (R3).

**Step 4 — Refresh evidence that mentioned the failure.**
- Regenerate `02_screenshots/S08_tests_green.png` with the same capture method, now showing the full gate PASS + 34 viewer tests passed (remove the orange "Strict gate overall FAIL" line because it is no longer true). Update its caption in `SCREENSHOTS.md` (command, HEAD hash, time).
- `BLOCKERS.md`: change to "Resolved" with the date, the fix commit hash and a one-paragraph summary; keep the original text below a `### Original record` heading.
- `README.md` "Current acceptance status": state all R1–R16 PASS, mention the reconciliation in one sentence with a link to FIX_LOG.
- Report `Lab04_Report_25125051.md`: §8 (line about "strict gate's final result is FAIL"), §11 first paragraph, Appendix B row R2 → describe the reconciliation honestly in 2–3 sentences (what failed, why, what changed, that no threshold changed, link to the commit). Also add this event as a short row/sentence in §9 iterations (it is a genuine iteration found by verification).
- AI declaration MD: update the sentence about "retains a historical scope failure" to describe the reconciliation; keep "Human review pending".
- STATE.md: R-table.

**Step 5 — Optional bridge phase stays OFF.** Do not run §10 of the original prompt in this follow-up (deadline).

**Step 6 — Re-verify and re-package.** Run `verify_submission.py` → all R1–R16 must PASS. Regenerate the report PDF and declaration PDF with the same renderer as before; check image counts. Make the final docs commit, then re-export the six git log files + LOG_INFO.md (as in original §4-J), commit them, rebuild `dist/25125051_Lab04.zip`, run the verifier once more and save `VERIFICATION_REPORT.md`. Grep the package for any remaining stale "R2 FAIL" / "overall FAIL" wording outside the `### Original record` section and FIX_LOG history; fix any you find.

**Step 7 — Deliver.** `git push origin docs/lab04-25125051` (updates draft PR #3 into `demo`; never touch `main`). Final message ≤ 12 lines: new HEAD, zip path + size, R1–R16 table, gate exit code, and the unchanged list of things Bảo must do by hand.

## 3. Integrity rules (unchanged)
Never change thresholds, test counts, coverage minima, golden records or `truth_params.yaml`; never edit `src/smartroute/routing/`; never fabricate output; never sign for Bảo or claim he reviewed the code; never touch `main` or teammates' files.
````
