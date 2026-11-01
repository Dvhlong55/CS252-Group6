# Simulated benchmark evidence

No real trips. Frozen independent truth regimes are simulation, not empirical calibration; T-base retains copied assumptions while adversarial uses lognormal speeds and continuous quadratic flood drag. Unsafe/no-route cases are censored; saved-time percentages use only paired safe trips. I1/I4 setup is separately reported; I4 reuses one immutable context across 50 OD pairs. Memory samples exclude instrumentation from latency.

## Cost-model iterations

| scenario | truth_regime | model | trips | completed | mean_sim_s | median_sim_s | saved_vs_v1_pct | paired_safe_n | mape_pct | critical_trips | critical_edge_encounters | completion_rate | safe_completion_rate | closures | distance_overhead_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | T-base | V1 | 100 | 100 | 610.054 | 626.886 | 0.000 | 100 | 31.355 | 0 | 0 | 1.000 | 1.000 | 0 | 0.000 |
| S1 | T-base | V2 | 100 | 100 | 532.838 | 520.942 | 12.049 | 100 | 18.402 | 0 | 0 | 1.000 | 1.000 | 0 | 7.669 |
| S1 | T-base | V3 | 100 | 100 | 534.500 | 520.942 | 11.715 | 100 | 11.656 | 0 | 0 | 1.000 | 1.000 | 0 | 7.070 |
| S2 | T-base | V1 | 100 | 30 | 880.225 | 880.580 | 0.000 | 30 | 56.079 | 70 | 144 | 0.300 | 0.300 | 0 | 0.000 |
| S2 | T-base | V2 | 100 | 46 | 731.429 | 757.134 | 9.154 | 28 | 43.180 | 54 | 109 | 0.460 | 0.460 | 0 | 7.566 |
| S2 | T-base | V3 | 100 | 96 | 795.036 | 786.200 | 9.002 | 30 | 11.125 | 0 | 0 | 0.960 | 0.960 | 0 | 11.493 |
| S3 | T-base | V1 | 100 | 18 | 721.549 | 738.390 | 0.000 | 18 | 41.292 | 72 | 138 | 0.180 | 0.180 | 96 | 0.000 |
| S3 | T-base | V2 | 100 | 32 | 488.704 | 484.667 | 13.273 | 15 | 26.220 | 62 | 118 | 0.320 | 0.320 | 88 | 9.645 |
| S3 | T-base | V3 | 100 | 84 | 578.342 | 592.201 | 14.462 | 18 | 9.806 | 0 | 0 | 0.840 | 0.840 | 0 | 16.493 |
| S1 | T-perturbed | V1 | 100 | 100 | 620.454 | 637.468 | 0.000 | 100 | 32.472 | 0 | 0 | 1.000 | 1.000 | 0 | 0.000 |
| S1 | T-perturbed | V2 | 100 | 100 | 541.869 | 540.026 | 12.192 | 100 | 19.649 | 0 | 0 | 1.000 | 1.000 | 0 | 7.669 |
| S1 | T-perturbed | V3 | 100 | 100 | 543.815 | 540.026 | 11.881 | 100 | 12.626 | 0 | 0 | 1.000 | 1.000 | 0 | 7.070 |
| S2 | T-perturbed | V1 | 100 | 35 | 904.575 | 897.410 | 0.000 | 35 | 56.776 | 65 | 134 | 0.350 | 0.350 | 0 | 0.000 |
| S2 | T-perturbed | V2 | 100 | 49 | 755.942 | 780.202 | 9.166 | 33 | 43.863 | 51 | 101 | 0.490 | 0.490 | 0 | 7.247 |
| S2 | T-perturbed | V3 | 100 | 96 | 809.037 | 811.276 | 7.947 | 35 | 12.502 | 0 | 0 | 0.960 | 0.960 | 0 | 11.493 |
| S3 | T-perturbed | V1 | 100 | 18 | 730.074 | 750.198 | 0.000 | 18 | 42.402 | 68 | 129 | 0.180 | 0.180 | 96 | 0.000 |
| S3 | T-perturbed | V2 | 100 | 32 | 495.038 | 485.460 | 13.860 | 15 | 27.286 | 57 | 108 | 0.320 | 0.320 | 88 | 9.645 |
| S3 | T-perturbed | V3 | 100 | 84 | 585.614 | 599.717 | 15.004 | 18 | 11.102 | 0 | 0 | 0.840 | 0.840 | 0 | 16.493 |
| S1 | T-adversarial | V1 | 100 | 100 | 690.200 | 759.088 | 0.000 | 100 | 37.088 | 0 | 0 | 1.000 | 1.000 | 0 | 0.000 |
| S1 | T-adversarial | V2 | 100 | 100 | 673.145 | 670.872 | 0.149 | 100 | 32.471 | 0 | 0 | 1.000 | 1.000 | 0 | 7.669 |
| S1 | T-adversarial | V3 | 100 | 100 | 677.109 | 689.985 | -0.566 | 100 | 26.918 | 0 | 0 | 1.000 | 1.000 | 0 | 7.070 |
| S2 | T-adversarial | V1 | 100 | 33 | 985.071 | 1038.906 | 0.000 | 33 | 57.653 | 67 | 138 | 0.330 | 0.330 | 0 | 0.000 |
| S2 | T-adversarial | V2 | 100 | 49 | 940.577 | 1008.347 | -0.232 | 30 | 53.942 | 51 | 105 | 0.490 | 0.490 | 0 | 7.576 |
| S2 | T-adversarial | V3 | 100 | 96 | 1005.295 | 1029.675 | 0.715 | 33 | 28.454 | 0 | 0 | 0.960 | 0.960 | 0 | 11.493 |
| S3 | T-adversarial | V1 | 100 | 18 | 763.451 | 747.703 | 0.000 | 18 | 41.581 | 70 | 133 | 0.180 | 0.180 | 96 | 0.000 |
| S3 | T-adversarial | V2 | 100 | 31 | 585.275 | 519.563 | 4.493 | 15 | 35.084 | 60 | 114 | 0.310 | 0.310 | 88 | 8.906 |
| S3 | T-adversarial | V3 | 100 | 83 | 702.261 | 700.417 | 6.047 | 18 | 23.781 | 1 | 1 | 0.830 | 0.830 | 0 | 16.300 |

## Algorithm iterations

| iteration | p50_ms | p95_ms | mean_expanded | setup_ms | identical_cost |
| --- | --- | --- | --- | --- | --- |
| I1 NetworkX static | 4.994 | 16.112 | not instrumented | 75.128 | True |
| I2 Dijkstra | 22.186 | 44.235 | 4519.620 | 0 | True |
| I3 A* | 19.506 | 50.253 | 3425.200 | 0 | True |
| I4 A* compiled | 16.321 | 36.605 | 3425.200 | 128.580 | True |

## Alternative tracks (20 pairs)

| method | mean_ms | mean_diverse |
| --- | --- | --- |
| penalty | 55.442 | 2 |
| Yen | 256.156 | 0.150 |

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
