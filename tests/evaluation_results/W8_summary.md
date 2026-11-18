# W8 Benchmark Summary (SC1-SC3)

Source: `tests/benchmark/run_benchmark.py` on scenarios SC1-SC3; table numbers are copied from `tests/evaluation_results/SC{1,2,3}_results.csv` (last of 3 runs) and latency from stdout in `plan/reports/T2.1_run_log.txt`. Before = shortest route ignoring flood; After = flood-aware `plan_route`. Unsafe edge = edge deeper than the vehicle's `h_safe`. True time is in seconds; `inf` = the Before route crosses a blocked edge. Empty cells = not applicable (After is NO_SAFE_ROUTE, so there is no route).

## Hand-set values (not measured)

- Flood depths are hand-set ground truth. SC2 0.12 m comes from a news range (10-15 cm, Tuoi Tre 29/01/2026, per T1.2); SC2 0.32 m is an assumption (sprint sheet). SC3 0.15 and 0.30 m are hand-set within a sourced range, not measured per street. SC1 is dry (0.0 m).
- Signal delays are hand-set design values from the sprint sheet (45 s Hang Xanh in SC1/SC2, 40 s Dinh Bo Linh in SC3); no Webster computation was run. eta_with_signal = true time + delay.
- Departure time is an assumption: SC1 2026-06-15 07:00 ICT; SC2 and SC3 2025-11-06 18:00 ICT.
- The NTU CS2 destination in SC2 is a proxy node (D5 / Nguyen Gia Tri). Landmark 81 and Cho Ba Chieu coordinates were taken from an earlier agent and not re-verified.
- Potholes are not modelled in SC3 (API not in base).

## SC1 - dry control, Hang Xanh to Landmark 81

| vehicle | OD | depth (m) | status Before/After | unsafe edges Before/After | true time (s) Before/After | eta_with_signal (s) Before/After |
|---|---|---|---|---|---|---|
| SCOOTER_AUTO | OD1 | 0.0 | OK / OK | 0 / 0 | 339.9 / 339.9 | 384.9 / 384.9 |
| SEDAN | OD1 | 0.0 | OK / OK | 0 / 0 | 305.8 / 305.8 | 350.8 / 350.8 |
| MOTORBIKE_MANUAL | OD1 | 0.0 | OK / OK | 0 / 0 | 339.9 / 339.9 | 384.9 / 384.9 |
| SUV | OD1 | 0.0 | OK / OK | 0 / 0 | 305.8 / 305.8 | 350.8 / 350.8 |

## SC2 - tide flooding, Hang Xanh to NTU CS2 (proxy)

| vehicle | OD | depth (m) | status Before/After | unsafe edges Before/After | true time (s) Before/After | eta_with_signal (s) Before/After |
|---|---|---|---|---|---|---|
| SCOOTER_AUTO | OD1 | 0.12 | OK / OK | 0 / 0 | 268.0 / 255.4 | 313.0 / 300.4 |
| SEDAN | OD1 | 0.12 | OK / OK | 0 / 0 | 246.8 / 246.8 | 291.8 / 291.8 |
| MOTORBIKE_MANUAL | OD1 | 0.12 | OK / OK | 0 / 0 | 234.0 / 234.0 | 279.0 / 279.0 |
| SUV | OD1 | 0.12 | OK / OK | 0 / 0 | 211.3 / 211.3 | 256.3 / 256.3 |
| SCOOTER_AUTO | OD1 | 0.32 | OK / NO_SAFE_ROUTE | 10 /  | inf /  | inf /  |
| SEDAN | OD1 | 0.32 | OK / NO_SAFE_ROUTE | 4 /  | inf /  | inf /  |
| MOTORBIKE_MANUAL | OD1 | 0.32 | OK / NO_SAFE_ROUTE | 10 /  | inf /  | inf /  |
| SUV | OD1 | 0.32 | OK / OK | 0 / 0 | 292.3 / 292.3 | 337.3 / 337.3 |

## SC3 - deep flooding, Cho Ba Chieu to Thanh Da

| vehicle | OD | depth (m) | status Before/After | unsafe edges Before/After | true time (s) Before/After | eta_with_signal (s) Before/After |
|---|---|---|---|---|---|---|
| SCOOTER_AUTO | OD1 | 0.15 | OK / OK | 0 / 0 | 627.0 / 627.0 | 667.0 / 667.0 |
| SEDAN | OD1 | 0.15 | OK / OK | 0 / 0 | 625.8 / 625.8 | 665.8 / 665.8 |
| MOTORBIKE_MANUAL | OD1 | 0.15 | OK / OK | 0 / 0 | 625.1 / 625.1 | 665.1 / 665.1 |
| SUV | OD1 | 0.15 | OK / OK | 0 / 0 | 623.8 / 623.8 | 663.8 / 663.8 |
| SCOOTER_AUTO | OD1 | 0.3 | OK / NO_SAFE_ROUTE | 1 /  | inf /  | inf /  |
| SEDAN | OD1 | 0.3 | OK / NO_SAFE_ROUTE | 1 /  | inf /  | inf /  |
| MOTORBIKE_MANUAL | OD1 | 0.3 | OK / OK | 0 / 0 | 629.4 / 629.4 | 669.4 / 669.4 |
| SUV | OD1 | 0.3 | OK / OK | 0 / 0 | 626.2 / 626.2 | 666.2 / 666.2 |

## Latency (ms per plan_route call, from stdout)

| scenario | n | run 1 P50/P95 | run 2 P50/P95 | run 3 P50/P95 | median P50 | median P95 |
|---|---|---|---|---|---|---|
| SC1 | 6 | 79.3 / 164.8 | 79.7 / 223.9 | 64.5 / 200.4 | 79.3 | 200.4 |
| SC2 | 14 | 72.7 / 216.3 | 73.6 / 214.2 | 59.1 / 466.7 | 72.7 | 216.3 |
| SC3 | 14 | 88.6 / 322.8 | 92.0 / 381.4 | 92.5 / 402.6 | 92 | 381.4 |

S1 rerun (n=46): P50 72.4 ms, P95 267.5 ms.

**Latency target (P95 < 200 ms): NOT MET.** Median-of-3 P95 is 200.4 ms (SC1, not below the target), 216.3 ms (SC2) and 381.4 ms (SC3); the S1 rerun P95 is 267.5 ms. Single-run P95 ranged 164.8-466.7 ms. P50 stayed at 59.1-92.5 ms. Runs were on a shared VM with small n (6-14 calls per scenario), so P95 is noisy.

## Observations

- SC1 (dry): Before == After for all 4 vehicles, 0 unsafe edges.
- SC2 0.12 m: 0 unsafe edges everywhere; After differs from Before only for SCOOTER_AUTO (268.0 s Before, 255.4 s After), which is a time change, not a safety result.
- SC2 0.32 m: SCOOTER_AUTO, SEDAN and MOTORBIKE_MANUAL have Before routes with 10 / 4 / 10 unsafe edges; After is NO_SAFE_ROUTE. SUV (h_safe 0.5 m) is unaffected.
- SC3 0.30 m: SCOOTER_AUTO and SEDAN have 1 unsafe edge Before and NO_SAFE_ROUTE After; MOTORBIKE_MANUAL and SUV are unaffected. SC3 0.15 m: Before == After for all vehicles.
- The benefit shown is safety (refusing a route with unsafe edges), not time saving.
