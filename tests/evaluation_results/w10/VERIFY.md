# W10 verification (P0) — independent re-run on branch `eval/w10-final-25125090-local`

Date: 2026-12-01 (01:30–03:30 ICT). Verifier: Dang Thanh Toan (25125090), with Claude Code.
Base: `origin/fix/report-conformance` @ 31fa20d.
Machine: Windows 11, AMD64 Family 23 Model 104 (AuthenticAMD), Python 3.11.4, fresh `.venv` from `requirements.txt`.
The committed evidence was produced on "arm, 36 GiB RAM, Python 3.11.17" (T1b .md). Timings are therefore **not** expected to match; node counts, slot choices and statuses are deterministic (seed 42) and **must** match.
All benchmark numbers are **simulation (seed 42), not field data**.

Committed evidence files were not overwritten: each re-run's output was copied to `*_rerun.{csv,md}` and the original restored with `git checkout`.

## Summary

| # | Item | Result | Detail |
|---|---|---|---|
| V1 | T1b node counts (`report_latency.py --pairs 200 --repeats 3`) | **PASS** | 4,940.0 / 4,100.2 / 4,100.9 = committed, exactly |
| V2 | T1b timings | DIFF (machine) | ~2.5–2.7× slower here; ordering unchanged (see below) |
| V3 | T4b deterministic columns (`departure_window.py`) | **PASS** | 64/64 rows identical on all 13 deterministic columns; summary metrics identical |
| V4 | T4b sweep timings | DIFF (machine) | p50 667.5 vs 247.4 ms, p95 5,383.3 vs 1,914.6 ms |
| V5 | T5 V_hub rescue (`vhub_rescue.py --pairs 50`) | **PASS** | every column identical (S2 15 → 6 rescued, 91 %; S3 24 → 2 rescued, 78 %) |
| V6 | tests/hazard_parser | **PASS** | 84 passed |
| V7 | tests/crowd_consensus | **PASS** | 15 passed |
| V8 | conformance (`test_report_conformance_core.py` + `test_documentation.py`) | **PASS** | 19 passed |
| V9 | tests/routing | DIFF (env/timing) | 529 passed, 4 failed — none is a logic bug (below) |
| V10 | tests/test_suite | DIFF (timing) | 419 passed (+44 subtests), 1 failed, 6 skipped (data-driven) |
| V11 | Windows start-up | **FIXED** | `routing_config.yaml` read as cp1252 → import error everywhere; fixed in 5193333 |
| V12 | T1b script on Windows | **FIXED** | crashed writing the .md (RAM unknown); fixed in 423e271 with test |

## V1–V2: T1b latency re-run

| configuration | nodes committed | nodes rerun | p50 committed / rerun (ms) | p95 committed / rerun (ms) | p99 committed / rerun (ms) |
|---|---|---|---|---|---|
| Dijkstra (on-the-fly signal) | 4940.0 | 4940.0 | 27.54 / 67.76 | 48.91 / 122.14 | 50.3 / 126.71 |
| TD-A* (on-the-fly signal) | 4100.2 | 4100.2 | 25.06 / 64.13 | 53.33 / 138.23 | 57.72 / 150.87 |
| TD-A* + D_base memo (plan_route) | 4100.9 | 4100.9 | 25.27 / 66.01 | 53.86 / 143.79 | 58.45 / 151.89 |

Same conclusions on both machines: TD-A* expands 17 % fewer nodes and has the lower p50; Dijkstra has the lower p95; the D_base memo gives no measurable gain. The absolute p95 < 50 ms target is machine-dependent; on this machine no configuration meets it. The re-run also ran while a server and other tests were using the CPU.
Files: `T1b_report_latency_rerun.{csv,md}`. Command: `PYTHONUTF8=1 .venv/Scripts/python benchmarks/routing/report_latency.py --pairs 200 --repeats 3` (first attempt crashed, see V12).

## V3–V4: T4b departure window re-run

| metric | committed | rerun |
|---|---|---|
| queries | 64 | 64 |
| slots_per_query | [9] | [9] |
| recommend_leave_now_pct | 100.0 | 100.0 |
| mean_arrival_saved_min | 0.0 | 0.0 |
| mean_in_vehicle_eta_saved_min | 4.93 | 4.93 |
| mean_flood_points_avoided | 0 | 0 |
| sweep_p50_ms (timing) | 247.4 | 667.5 |
| sweep_p95_ms (timing) | 1914.6 | 5383.3 |

Deterministic columns compared per row: date, leave_at, od, vehicle, slots, base_status, base_eta_min, base_n_flood, best_time, best_eta_min, best_n_flood, arrival_saved_min, eta_saved_min — 64/64 identical.
Files: `T4b_departure_window_rerun.{csv,md}`. Command: `PYTHONUTF8=1 PYTHONPATH=src .venv/Scripts/python benchmarks/routing/departure_window.py`.

## V5: T5 V_hub rescue re-run

| scenario | trips | v3_no_safe_route | completed_before_pct | rescued_by_vhub | completed_after_pct | median_multimodal_min | hubs |
|---|---|---|---|---|---|---|---|
| S2 (committed = rerun) | 100 | 15 | 85.0 | 6 | 91.0 | 47.6 | 5 |
| S3 (committed = rerun) | 100 | 24 | 76.0 | 2 | 78.0 | 29.4 | 5 |

Files: `T5_vhub_rescue_rerun.{csv,md}`. Command: `PYTHONUTF8=1 PYTHONPATH=src .venv/Scripts/python benchmarks/routing/vhub_rescue.py --pairs 50`.

## V6–V10: test suites

Command per suite: `PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/<suite> -q -rfE --no-header -p no:cacheprovider -rs` (default `-m 'not network'`; 1 network test deselected). Suites ran in parallel with the benchmarks and a server, so timing tests were under load.

| suite | passed | failed | skipped | duration |
|---|---|---|---|---|
| tests/routing | 529 | 4 | 0 | 6 m 03 s |
| tests/hazard_parser | 84 | 0 | 0 | 2.3 s |
| tests/crowd_consensus | 15 | 0 | 0 | 1.9 s |
| tests/test_suite | 419 (+44 subtests) | 1 | 6 | 3 m 02 s |
| conformance (core + documentation) | 19 | 0 | 0 | 5.4 s |

Failures (none is a logic bug):

| test | class | cause |
|---|---|---|
| `tests/routing/test_elevation.py::test_committed_derivatives_preserve_roads_and_missing_structure_heights[binh_thanh]` and `[binh_thanh_drive]` | environment (Windows) | sha256 of `data/graphs/elevation/*.meta.json` differs because `core.autocrlf=true` checks them out with CRLF; stripping `\r` gives exactly the expected hashes. Fix (not applied): add `data/graphs/elevation/*.json text eol=lf` to `.gitattributes`. Passes on Linux/macOS checkouts. |
| `tests/routing/test_performance.py::test_full_graph_performance` | timing | 68.69 ms > 50 ms budget (under concurrent load, slower machine) |
| `tests/routing/test_performance.py::test_td_full_graph_performance` | timing | 579.70 ms > 300 ms budget (same) |
| `tests/test_suite/test_future_forecast.py::test_binh_thanh_m2_full_graph_accuracy_and_performance` | timing | 783.03 ms > 350 ms budget (same) |

Side effect found: running `tests/routing` rewrites the committed evidence files `docs/routing/evidence/{performance,performance_td,safety_sweep,safety_sweep_td}.json`. They were restored with `git checkout`; anyone running the suite must not commit them.

`ruff check src tests benchmarks`: 365 findings (254 auto-fixable; mostly unused imports and `List` → `list`). Not changed (style only).

## V11–V12: bugs fixed during verification

| commit | fix | test |
|---|---|---|
| 5193333 | `fix(config)`: read `routing_config.yaml` as UTF-8 (Windows cp1252 default broke every import of `smartroute.routing`) | see `docs/report_conformance/DEMO_CHECK.md` |
| 423e271 | `fix(bench)`: `report_latency.py` writes "RAM unknown" instead of crashing when RAM size is not available | `tests/routing/test_report_latency_machine.py` |
