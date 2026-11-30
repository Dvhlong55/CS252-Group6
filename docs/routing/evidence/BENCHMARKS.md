# Simulated benchmark evidence

No real trips. Frozen independent truth regimes are simulation, not empirical calibration; T-base retains copied assumptions while adversarial uses lognormal speeds and continuous quadratic flood drag. Unsafe/no-route cases are censored; saved-time percentages use only paired safe trips. I1/I4 setup is separately reported; I4 reuses one immutable context across 50 OD pairs. Memory samples exclude instrumentation from latency.

## Cost-model iterations

| scenario | truth_regime | model | trips | completed | mean_sim_s | median_sim_s | saved_vs_v1_pct | paired_safe_n | mape_pct | critical_trips | critical_edge_encounters | completion_rate | safe_completion_rate | closures | distance_overhead_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | T-base | V1 | 100 | 96 | 668.511 | 646.094 | 0.000 | 96 | 31.901 | 0 | 0 | 0.960 | 0.960 | 0 | 0.000 |
| S1 | T-base | V2 | 100 | 96 | 611.787 | 587.342 | 7.810 | 96 | 19.729 | 0 | 0 | 0.960 | 0.960 | 0 | 4.341 |
| S1 | T-base | V3 | 100 | 96 | 610.963 | 587.342 | 7.892 | 96 | 12.021 | 0 | 0 | 0.960 | 0.960 | 0 | 4.293 |
| S2 | T-base | V1 | 100 | 30 | 816.433 | 768.021 | 0.000 | 30 | 53.279 | 64 | 113 | 0.300 | 0.300 | 0 | 0.000 |
| S2 | T-base | V2 | 100 | 42 | 781.865 | 752.146 | 2.727 | 30 | 45.887 | 52 | 90 | 0.420 | 0.420 | 0 | 6.339 |
| S2 | T-base | V3 | 100 | 85 | 852.969 | 780.681 | 2.941 | 30 | 11.750 | 0 | 0 | 0.850 | 0.850 | 0 | 11.030 |
| S3 | T-base | V1 | 100 | 15 | 535.530 | 529.257 | 0.000 | 15 | 41.324 | 69 | 144 | 0.150 | 0.150 | 105 | 0.000 |
| S3 | T-base | V2 | 100 | 25 | 470.366 | 445.776 | 4.170 | 14 | 29.460 | 61 | 128 | 0.250 | 0.250 | 93 | 7.144 |
| S3 | T-base | V3 | 100 | 76 | 577.760 | 513.737 | 3.892 | 15 | 12.034 | 0 | 0 | 0.760 | 0.760 | 0 | 16.325 |
| S1 | T-perturbed | V1 | 100 | 96 | 681.585 | 673.550 | 0.000 | 96 | 33.363 | 0 | 0 | 0.960 | 0.960 | 0 | 0.000 |
| S1 | T-perturbed | V2 | 100 | 96 | 622.350 | 607.158 | 7.824 | 96 | 21.336 | 0 | 0 | 0.960 | 0.960 | 0 | 4.341 |
| S1 | T-perturbed | V3 | 100 | 96 | 621.637 | 607.158 | 7.877 | 96 | 13.761 | 0 | 0 | 0.960 | 0.960 | 0 | 4.293 |
| S2 | T-perturbed | V1 | 100 | 33 | 933.087 | 815.010 | 0.000 | 33 | 54.331 | 61 | 108 | 0.330 | 0.330 | 0 | 0.000 |
| S2 | T-perturbed | V2 | 100 | 45 | 866.062 | 760.921 | 3.052 | 33 | 46.779 | 49 | 87 | 0.450 | 0.450 | 0 | 6.075 |
| S2 | T-perturbed | V3 | 100 | 85 | 871.648 | 776.693 | 0.261 | 33 | 13.094 | 0 | 0 | 0.850 | 0.850 | 0 | 11.030 |
| S3 | T-perturbed | V1 | 100 | 15 | 548.211 | 566.092 | 0.000 | 15 | 42.253 | 66 | 139 | 0.150 | 0.150 | 105 | 0.000 |
| S3 | T-perturbed | V2 | 100 | 25 | 478.577 | 451.492 | 4.338 | 14 | 30.455 | 59 | 124 | 0.250 | 0.250 | 93 | 7.144 |
| S3 | T-perturbed | V3 | 100 | 76 | 585.975 | 518.616 | 4.049 | 15 | 12.913 | 0 | 0 | 0.760 | 0.760 | 0 | 16.325 |
| S1 | T-adversarial | V1 | 100 | 96 | 806.120 | 776.429 | 0.000 | 96 | 41.014 | 0 | 0 | 0.960 | 0.960 | 0 | 0.000 |
| S1 | T-adversarial | V2 | 100 | 96 | 781.223 | 754.839 | 2.407 | 96 | 34.588 | 0 | 0 | 0.960 | 0.960 | 0 | 4.341 |
| S1 | T-adversarial | V3 | 100 | 96 | 782.315 | 754.839 | 2.238 | 96 | 28.942 | 0 | 0 | 0.960 | 0.960 | 0 | 4.293 |
| S2 | T-adversarial | V1 | 100 | 31 | 973.969 | 827.172 | 0.000 | 31 | 57.639 | 63 | 112 | 0.310 | 0.310 | 0 | 0.000 |
| S2 | T-adversarial | V2 | 100 | 43 | 961.079 | 898.620 | -0.130 | 31 | 53.162 | 51 | 89 | 0.430 | 0.430 | 0 | 6.330 |
| S2 | T-adversarial | V3 | 100 | 85 | 1045.179 | 940.609 | -1.421 | 31 | 25.718 | 0 | 0 | 0.850 | 0.850 | 0 | 11.030 |
| S3 | T-adversarial | V1 | 100 | 15 | 631.842 | 614.597 | 0.000 | 15 | 49.157 | 66 | 137 | 0.150 | 0.150 | 105 | 0.000 |
| S3 | T-adversarial | V2 | 100 | 25 | 571.868 | 548.935 | 2.732 | 14 | 40.591 | 57 | 120 | 0.250 | 0.250 | 93 | 7.144 |
| S3 | T-adversarial | V3 | 100 | 76 | 712.817 | 678.131 | 2.550 | 15 | 25.170 | 0 | 0 | 0.760 | 0.760 | 0 | 16.325 |

## Algorithm iterations

| iteration | p50_ms | p95_ms | mean_expanded | setup_ms | identical_cost |
| --- | --- | --- | --- | --- | --- |
| I1 NetworkX static | 4.959 | 10.310 | not instrumented | 98.715 | True |
| I2 Dijkstra | 32.287 | 78.082 | 5083.780 | 0 | True |
| I3 A* | 25.038 | 53.703 | 3830.440 | 0 | True |
| I4 A* compiled | 22.250 | 46.862 | 3830.440 | 98.428 | True |

## Alternative tracks (20 pairs)

| method | mean_ms | mean_diverse |
| --- | --- | --- |
| penalty | 91.359 | 1.950 |
| Yen | 507.529 | 0.150 |

## Graph tracks (20 shared pairs)

| track | nodes | edges | mean_eta_s |
| --- | --- | --- | --- |
| G-A | 3160 | 6979 | 507.287 |
| G-B | 9654 | 21928 | 491.099 |


## Exploratory uncertainty: one fixed corridor, 1,000 seeded draws

| policy | runs | critical_probability | mean_safe_eta_s | p95_safe_eta_s |
| --- | --- | --- | --- | --- |
| expected depth | 1000 | 0.242 | 105.469 | 166.129 |
| depth +5cm margin | 1000 | 0.000 | 239.680 | 332.734 |

Gaussian depth mean 0.16 m, sigma 0.06 m; congestion factor uniform [0.5,0.7]; stochastic signal arrivals. This is synthetic sensitivity analysis, not calibrated risk.
