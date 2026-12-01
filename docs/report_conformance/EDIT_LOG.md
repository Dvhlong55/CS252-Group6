# Edit log: slide and report-source number fixes (Week 10)

- **Who/when:** Dang Thanh Toan (25125090), branch `eval/w10-final-25125090-local`, 2026-12-01.
- **Scope:** `presentation/Week10/main.tex`, `report/Week10_Final/SLIDE_AND_REPORT_ASSIGNMENT.md`. No other file in `report/Week10_Final/*.md` or `report/Week10_Final/Contents/*.tex` contained the stale numbers listed in `REPORT_CORRECTIONS.md`.
- **Rule:** every new number comes from `REPORT_CORRECTIONS.md` (RC #n = table row in section 1, RC 2.x = section 2), `tests/evaluation_results/w10/*.md` or `docs/routing/evidence/*.csv`. All benchmark numbers are **simulation (seed 42)**, not field data.
- **Revert:** `git revert <sha of the docs(week10) commit>` (only these two files and this log change).
- Line numbers refer to the edited `main.tex`; the original line is in brackets when it moved.

## Edits

| # | file:line | old (verbatim, short) | new | evidence |
|---|---|---|---|---|
| 1 | presentation/Week10/main.tex:444 | I1 `3.00 ms & 6.87 ms` | `5.0 ms & 10.3 ms` | T1_latency.md (algorithm_summary.csv) |
| 2 | presentation/Week10/main.tex:445 | I2 `19.69 ms & 37.58 ms & 5,011` | `32.3 ms & 78.1 ms & 5,084` | T1; RC #2, #4 |
| 3 | presentation/Week10/main.tex:446 | I3 `16.01 ms & 40.68 ms & 3,760` | `25.0 ms & 53.7 ms & 3,830` | T1; RC #1, #4 |
| 4 | presentation/Week10/main.tex:447 | I4 `12.76 ms & 28.45 ms & 3,760` | `22.2 ms & 46.9 ms & 3,830` | T1; RC #1 |
| 5 | presentation/Week10/main.tex:450 | `*I1: static baseline (ignores flood depth & signals).` | + `Simulation (seed 42), 200 OD pairs, static overlay; p95 < 50 ms only for I4.` | T1; RC #3 |
| 6 | presentation/Week10/main.tex:462 | `25% Node Pruning … from 5,011 to 3,760 nodes` | `24.7% Node Pruning … from 5,084 to 3,830 nodes` | T1; RC #4 |
| 7 | presentation/Week10/main.tex:464 | `O(1) Table Caching in I4: Pre-computed Webster delay drops p50 latency to 12.8 ms (p95 28.5 ms)` | `Snapshot Compilation in I4: Pre-compiling all edge costs (compile_snapshot) drops p50 25.0 → 22.2 ms (p95 53.7 → 46.9 ms); the D_base memo table alone gives no measurable gain.` | T1, T1b; RC #5, RC 2.1 |
| 8 | presentation/Week10/main.tex:484 | `ymax=48` | `ymax=95` (fits p95 78.1) | follows #9 |
| 9 | presentation/Week10/main.tex:492-493 | `(I1,3.00) (I2,19.69) (I3,16.01) (I4,12.76)` / `(I1,6.87) (I2,37.58) (I3,40.68) (I4,28.45)` | `(I1,5.0) (I2,32.3) (I3,25.0) (I4,22.2)` / `(I1,10.3) (I2,78.1) (I3,53.7) (I4,46.9)` | T1 |
| 10 | presentation/Week10/main.tex:497 (new line after chart) | (none) | caption: `Simulation (seed 42) … p95 < 50 ms only for I4 (compiled snapshot); real plan_route TD-A* p95 = 53.7 ms; if the overlay changes every query, p95 > 50 ms for every method.` | T1 (dynamic rows); RC #3 |
| 11 | presentation/Week10/main.tex:653 [652] | V1 `33.0\% & 67 / 100 & 52.88\%` | `30.0\% & 64 / 100 & 53.3\%` | T2 (T-base); RC #6, #7, #11 |
| 12 | presentation/Week10/main.tex:654 [653] | V2 `44.0\% & 56 / 100 & 46.02\%` | `42.0\% & 52 / 100 & 45.9\%` | T2; RC #6, #7, #11 |
| 13 | presentation/Week10/main.tex:655 [654] | V3 `91.0\%* … 11.59\%` | `85.0\%* … 11.75\%` | T2; RC #7, #9, #11 |
| 14 | presentation/Week10/main.tex:658 [657] | `*Remaining 9.0% (9/100 trips) safely halted (NO_SAFE_ROUTE)…` | `*Remaining 15.0% (15/100 trips) … (V1/V2: 6%); V_hub transfer rescues 6 trips (85% → 91%). Simulation (seed 42, T-base truth), not field data.` | T2 no_safe_route_pct; T5 (S2); RC #9, #11 |
| 15 | presentation/Week10/main.tex:669 [668] | `56%–67% of trips enter lethal flood depths` | `52%–64%` | T2; RC #6 |
| 16 | presentation/Week10/main.tex:671 [670] | `46%–53% MAPE` | `45.9%–53.3% MAPE` | T2; RC #7 |
| 17 | presentation/Week10/main.tex:682 [681] | `drops MAPE to 11.59%` | `drops MAPE to 11.75% (simulation, seed 42)` (4.5× kept: 53.3/11.75 = 4.5) | T2; RC #7, #8 |
| 18 | presentation/Week10/main.tex:708-710 [707-709] | `(V1,33) (V2,44) (V3,91)` / `(V1,67) (V2,56) (V3,0)` / `(V1,52.88) (V2,46.02) (V3,11.59)` | `(V1,30) (V2,42) (V3,85)` / `(V1,64) (V2,52) (V3,0)` / `(V1,53.3) (V2,45.9) (V3,11.75)` | T2 |
| 19 | presentation/Week10/main.tex:739 [738] | `Normal Dry Trips: MAPE < 8% against ground-truth driving time.` | `Normal Dry Trips (S1): 12.0% MAPE vs. simulated truth; < 8% target not yet met.` | scenario_summary.csv (S1, T-base, V3 mape_pct 12.02); kpi_scorecard.csv (ETA MAPE NOT MET) |
| 20 | presentation/Week10/main.tex:740 [739] | `Severe Flood (S2): 11.59% error (down from 52.9% in V1 baseline).` | `11.75% error (down from 53.3% in V1 baseline); simulation (seed 42), not field data.` | T2; RC #7, #8 |
| 21 | presentation/Week10/main.tex:762 [761] | `eliminates all 67 failures of V1` | `eliminates all 64 failures of V1; simulation, seed 42` | T2; RC #6 |
| 22 | presentation/Week10/main.tex:775 [774] | `20\% SAVINGS` | `6.4\% SAVINGS` | kpi_scorecard.csv / saving_components.csv (All: 6.41%, NOT MET vs 15–25%) |
| 23 | presentation/Week10/main.tex:777 [776] | `Query Latency: 12.8 ms (p95 = 28.5 ms)` | `Compiled snapshot (I4): 22.2 ms p50 (p95 = 46.9 ms)` | T1; RC #1 |
| 24 | presentation/Week10/main.tex:783 [782] | `Peak Rush Savings: Up to 20% travel time saved vs. static shortest-path Dijkstra.` | `Travel-Time Savings: 6.4% mean saved vs. V1 static shortest path over S1–S3 (simulation, seed 42); 15–25% target not met.` | kpi_scorecard.csv, saving_components.csv |
| 25 | presentation/Week10/main.tex:784 [783] | `cuts 25% of graph expansions` | `cuts 24.7% of node expansions` | T1; RC #4 |
| 26 | presentation/Week10/main.tex:785 [784] | `12.8 ms p50 (and 28.5 ms p95) stay well under the 50 ms SLA.` | `p50 < 50 ms for all methods; p95 < 50 ms only on I4 compile_snapshot (46.9 ms). Real plan_route TD-A*: p95 53.7 ms; per-query overlay changes: p95 > 50 ms for every method.` | T1 (static + dynamic rows); RC #1, #3 |
| 27 | report/Week10_Final/SLIDE_AND_REPORT_ASSIGNMENT.md:64 | `(chứng minh giảm 25% đỉnh mở rộng & đạt < 50 ms SLA)` | `(cắt tỉa 24.7% đỉnh mở rộng, T1; p95 < 50 ms chỉ đạt với I4 compile_snapshot = 46.9 ms, còn plan_route/TD-A* p95 = 53.7 ms; mô phỏng seed 42)` | T1; RC #3, #4 |

| 28 | presentation/Week10/main.tex:450, 497 | `Simulation (seed 42), 200 OD pairs` | `Simulation (seed 42), 50 OD pairs` (fix of edits 5/13: T1 uses 50 pairs; only T1b uses 200) | `docs/routing/evidence/algorithm_queries.csv` = 50 rows per iteration; REPORT_TABLES.md D1 |
| 29 | presentation/Week10/main.tex:450, 497, 785 | `p95 < 50 ms only for I4` | `among flood/signal-aware methods only I4 (I1 static baseline: 10.3 ms)` / `only on the benchmark path I4 compile_snapshot` | T1 (I1 p95 10.3 ms); REPORT_TABLES.md D2 |
| 30 | presentation/Week10/main.tex:497 | three literal TAB characters (`\tiny`, `\textcolor`, `\texttt` had been written as TAB+`iny` etc., would not compile) | `\tiny\textcolor{…}` / `\texttt{…}` restored | file had 0 tabs before edit 13; now 0 tabs |

LaTeX check: braces balanced (997/997 after removing escaped braces); no macros added or removed; no slide restructured. No LaTeX toolchain on this machine, so the deck was not recompiled here.

## Report (document.pdf) — not in repo

The final report source (`document.pdf`, 30/11/2026) is not in any branch, so these fixes must be applied by hand (Long). Apply exactly as written in `docs/report_conformance/REPORT_CORRECTIONS.md`:

- **Section 1 (numbers):** RC #1–#12. Most important: #1/#3 (p95 < 50 ms only for I4 compile_snapshot 46.9 ms; TD-A* p95 53.7 ms), #4 (5,084 / 3,830 nodes, 24.7%), #5 + 2.1 (remove the "3.25 ms memoization" claim), #6/#7/#11 (64%/52% hydrolock, 53.3/45.9/11.75% MAPE, NO_SAFE_ROUTE 6/6/15%), #8 (MAPE is simulated, T-adversarial V3 = 25.7%), #9 (S3 76/100, 24% NO_SAFE_ROUTE; S2 85/100, 15%; V_hub 76→78% and 85→91%), #10 (overlay/regex timings), #12 (QĐ17 example minutes 26/23/16/17:46/10 min/55/22 labelled "số minh họa, không phải kết quả đo", plus the T4b result: leave-now is earliest arrival in 64/64 queries, in-vehicle time −4.93 min on average).
- **Section 2 (text vs code):** items 2.1–2.10.
- **Section 3 ("[Điền …]" placeholders):** all rows (CPU/RAM, OD pairs, repeats, p99 58.5 ms, cProfile line removed, 5.2B QĐ16/17/18).
- **Section 4:** 5.2A Google Maps table — see UNBACKED below.
- **Corrections to REPORT_CORRECTIONS itself** (see `REPORT_TABLES.md`, Discrepancies D1–D5): T1 uses **50** OD pairs, not 200 (§3 "[Điền số cặp OD]" should read "50 cặp OD cho T1, 200 cặp cho T1b"); the T1 machine is not recorded; "Apple Silicon" is an inference (file says "arm"); §4's 23.07 % has no source file.

## UNBACKED — not applied as fact

| Claim | Where it appears | What is missing |
|---|---|---|
| Google Maps 56-pair MAPE 23.07% (median error 17.7%) | REPORT_CORRECTIONS.md §4; INVENTORY.md; report 5.2A (proposed) | Cited source `audit_2026-11-30/GMAPS_COMPARISON.md` is not tracked (`git ls-files \| grep -i gmaps_comparison` → none). `git grep 23.07` across all remote branches only hits REPORT_CORRECTIONS.md / INVENTORY.md (and an unrelated lab04 log). Do not cite 23.07% until the audit file is committed. |
| 5.2A Google Maps 7 axes × 3 time slots table | report 5.2A; SLIDE_AND_REPORT_ASSIGNMENT.md:66 (task "Bảng 3") | `data/gmaps_ground_truth/gmaps_trips.csv` has 2 rows, no screenshots. Mark "chưa thu thập" or replace per RC §4. |
| Google Form user survey (N responses, 1–5 star means) | SLIDE_AND_REPORT_ASSIGNMENT.md:68 (task "Bảng 5"); report, if used | No survey data file in the repo. |
| α* ≈ 0.55 sensitivity sweep (N = 1,000; 366 s > 342 s; 55%/45%; saves 1.7 min; Φ = 2.33) | presentation/Week10/main.tex slide "Parameter Sensitivity" (≈ lines 530–578) | Only source is `presentation/Week7/simulation.py` (α* = 0.5517), which `docs/routing/DECISIONS.md` calls "a single two-corridor illustration". Not an evidence file; left unchanged, should be called illustrative, not "empirical". |
| A* vs Dijkstra on 160 queries: 41.21% fewer expansions (429,299 vs 730,204), p50 36.49 / p95 101.91 ms | report/Week10_Final/SECTION_1_COMPUTATIONAL_THINKING.md:81; SECTION_5_TESTING_VERIFICATION_PLAN.md:59 | Week 8 benchmark (`docs/routing/week8/QA_routing.md`), not in the W10 evidence set and inconsistent with T1 (24.7%, 50 pairs). Left unchanged; replace with T1 numbers or label as Week 8. |
| Overlay "< 1 ms", regex "0.2 s" / "< 1.5 ms" | report KPI row 5 (RC #10); SECTION_2_FEATURE_SPEC.md:84, SECTION_4_MOSCOW_MVP_FEATURE_SELECTION.md:24 (`< 1.5 ms`) | RC #10 numbers come from `benchmarks/routing/report_micro.py`, which has no output file under `tests/evaluation_results/w10/` or `docs/routing/evidence/`. Not on the slides. "< 1.5 ms" agrees with RC #10 (max 0.95 ms), so it was left as is. |
