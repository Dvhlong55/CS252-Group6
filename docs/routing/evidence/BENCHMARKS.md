# Simulated benchmark evidence

No real trips. Frozen independent truth regimes are simulation, not empirical calibration; T-base retains copied assumptions while adversarial uses lognormal speeds and continuous quadratic flood drag. Unsafe/no-route cases are censored; saved-time percentages use only paired safe trips. I1/I4 setup is separately reported; I4 reuses one immutable context across 50 OD pairs. Memory samples exclude instrumentation from latency.

## Cost-model iterations

| scenario | truth_regime | model | trips | completed | mean_sim_s | median_sim_s | saved_vs_v1_pct | paired_safe_n | mape_pct | critical_trips | critical_edge_encounters | completion_rate | safe_completion_rate | closures | distance_overhead_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | T-base | V1 | 100 | 100 | 599.013 | 584.725 | 0.000 | 100 | 32.011 | 0 | 0 | 1.000 | 1.000 | 0 | 0.000 |
| S1 | T-base | V2 | 100 | 100 | 536.812 | 511.168 | 8.610 | 100 | 17.587 | 0 | 0 | 1.000 | 1.000 | 0 | 7.360 |
| S1 | T-base | V3 | 100 | 100 | 537.273 | 499.547 | 8.682 | 100 | 11.021 | 0 | 0 | 1.000 | 1.000 | 0 | 6.017 |
| S2 | T-base | V1 | 100 | 32 | 770.817 | 776.556 | 0.000 | 32 | 54.132 | 68 | 114 | 0.320 | 0.320 | 0 | 0.000 |
| S2 | T-base | V2 | 100 | 50 | 776.244 | 792.802 | 7.468 | 29 | 44.091 | 50 | 88 | 0.500 | 0.500 | 0 | 5.051 |
| S2 | T-base | V3 | 100 | 93 | 779.649 | 805.913 | 8.362 | 32 | 10.615 | 0 | 0 | 0.930 | 0.930 | 0 | 9.050 |
| S3 | T-base | V1 | 100 | 17 | 579.188 | 563.667 | 0.000 | 17 | 40.289 | 69 | 132 | 0.170 | 0.170 | 115 | 0.000 |
| S3 | T-base | V2 | 100 | 33 | 551.563 | 569.770 | 6.981 | 15 | 27.594 | 61 | 107 | 0.330 | 0.330 | 94 | 10.512 |
| S3 | T-base | V3 | 100 | 93 | 638.300 | 580.249 | 7.421 | 17 | 10.377 | 0 | 0 | 0.930 | 0.930 | 0 | 15.327 |
| S1 | T-perturbed | V1 | 100 | 100 | 607.324 | 594.568 | 0.000 | 100 | 33.094 | 0 | 0 | 1.000 | 1.000 | 0 | 0.000 |
| S1 | T-perturbed | V2 | 100 | 100 | 545.738 | 520.816 | 8.301 | 100 | 18.820 | 0 | 0 | 1.000 | 1.000 | 0 | 7.360 |
| S1 | T-perturbed | V3 | 100 | 100 | 546.334 | 517.079 | 8.383 | 100 | 12.205 | 0 | 0 | 1.000 | 1.000 | 0 | 6.017 |
| S2 | T-perturbed | V1 | 100 | 40 | 794.311 | 834.288 | 0.000 | 40 | 54.242 | 60 | 104 | 0.400 | 0.400 | 0 | 0.000 |
| S2 | T-perturbed | V2 | 100 | 53 | 769.086 | 800.170 | 6.175 | 38 | 45.286 | 47 | 85 | 0.530 | 0.530 | 0 | 5.261 |
| S2 | T-perturbed | V3 | 100 | 93 | 794.491 | 841.628 | 7.333 | 38 | 12.300 | 0 | 0 | 0.930 | 0.930 | 0 | 9.050 |
| S3 | T-perturbed | V1 | 100 | 17 | 589.956 | 555.868 | 0.000 | 17 | 41.230 | 64 | 121 | 0.170 | 0.170 | 115 | 0.000 |
| S3 | T-perturbed | V2 | 100 | 33 | 558.868 | 563.069 | 7.494 | 15 | 28.434 | 54 | 95 | 0.330 | 0.330 | 94 | 10.512 |
| S3 | T-perturbed | V3 | 100 | 93 | 647.494 | 604.073 | 7.805 | 17 | 11.591 | 0 | 0 | 0.930 | 0.930 | 0 | 15.327 |
| S1 | T-adversarial | V1 | 100 | 100 | 704.488 | 655.224 | 0.000 | 100 | 39.650 | 0 | 0 | 1.000 | 1.000 | 0 | 0.000 |
| S1 | T-adversarial | V2 | 100 | 100 | 687.215 | 632.976 | 1.748 | 100 | 32.912 | 0 | 0 | 1.000 | 1.000 | 0 | 7.360 |
| S1 | T-adversarial | V3 | 100 | 100 | 691.147 | 632.976 | 1.421 | 100 | 26.888 | 0 | 0 | 1.000 | 1.000 | 0 | 6.017 |
| S2 | T-adversarial | V1 | 100 | 34 | 875.422 | 804.239 | 0.000 | 34 | 56.093 | 66 | 112 | 0.340 | 0.340 | 0 | 0.000 |
| S2 | T-adversarial | V2 | 100 | 53 | 967.500 | 977.763 | 1.993 | 32 | 53.147 | 47 | 85 | 0.530 | 0.530 | 0 | 5.028 |
| S2 | T-adversarial | V3 | 100 | 93 | 992.738 | 1055.916 | 0.269 | 33 | 27.851 | 0 | 0 | 0.930 | 0.930 | 0 | 9.050 |
| S3 | T-adversarial | V1 | 100 | 17 | 653.680 | 610.330 | 0.000 | 17 | 45.324 | 67 | 126 | 0.170 | 0.170 | 115 | 0.000 |
| S3 | T-adversarial | V2 | 100 | 33 | 714.199 | 670.479 | -1.007 | 15 | 42.548 | 60 | 103 | 0.330 | 0.330 | 94 | 10.512 |
| S3 | T-adversarial | V3 | 100 | 93 | 792.160 | 723.786 | -2.390 | 17 | 26.036 | 0 | 0 | 0.930 | 0.930 | 0 | 15.327 |

## Algorithm iterations

| iteration | p50_ms | p95_ms | mean_expanded | setup_ms | identical_cost |
| --- | --- | --- | --- | --- | --- |
| I1 NetworkX static | 3.599 | 8.992 | not instrumented | 66.218 | True |
| I2 Dijkstra | 22.766 | 45.858 | 4845.600 | 0 | True |
| I3 A* | 19.749 | 43.590 | 3487.520 | 0 | True |
| I4 A* compiled | 12.717 | 34.432 | 3487.520 | 128.768 | True |

## Alternative tracks (20 pairs)

| method | mean_ms | mean_diverse |
| --- | --- | --- |
| penalty | 56.407 | 1.800 |
| Yen | 218.515 | 0.200 |

## Graph tracks (20 shared pairs)

| track | nodes | edges | mean_eta_s |
| --- | --- | --- | --- |
| G-A | 2963 | 6557 | 413.659 |
| G-B | 9212 | 20939 | 395.775 |


## Exploratory uncertainty: one fixed corridor, 1,000 seeded draws

| policy | runs | critical_probability | mean_safe_eta_s | p95_safe_eta_s |
| --- | --- | --- | --- | --- |
| expected depth | 1000 | 0.242 | 105.469 | 166.129 |
| depth +5cm margin | 1000 | 0.000 | 239.680 | 332.734 |

Gaussian depth mean 0.16 m, sigma 0.06 m; congestion factor uniform [0.5,0.7]; stochastic signal arrivals. This is synthetic sensitivity analysis, not calibrated risk.
