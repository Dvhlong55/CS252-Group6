# Simulated benchmark evidence

No real trips. Frozen independent truth regimes are simulation, not empirical calibration; T-base retains copied assumptions while adversarial uses lognormal speeds and continuous quadratic flood drag. Unsafe/no-route cases are censored; saved-time percentages use only paired safe trips. I1/I4 setup is separately reported; I4 reuses one immutable context across 50 OD pairs. Memory samples exclude instrumentation from latency.

## Cost-model iterations

| scenario | truth_regime | model | trips | completed | mean_sim_s | median_sim_s | saved_vs_v1_pct | paired_safe_n | mape_pct | critical_trips | critical_edge_encounters | completion_rate | safe_completion_rate | closures | distance_overhead_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | T-base | V1 | 100 | 100 | 665.069 | 643.175 | 0.000 | 100 | 30.584 | 0 | 0 | 1.000 | 1.000 | 0 | 0.000 |
| S1 | T-base | V2 | 100 | 100 | 596.219 | 579.100 | 9.241 | 100 | 18.582 | 0 | 0 | 1.000 | 1.000 | 0 | 5.091 |
| S1 | T-base | V3 | 100 | 100 | 595.428 | 579.100 | 9.319 | 100 | 10.812 | 0 | 0 | 1.000 | 1.000 | 0 | 5.046 |
| S2 | T-base | V1 | 100 | 33 | 825.259 | 777.535 | 0.000 | 33 | 52.880 | 67 | 116 | 0.330 | 0.330 | 0 | 0.000 |
| S2 | T-base | V2 | 100 | 44 | 749.596 | 678.246 | 4.987 | 32 | 46.021 | 56 | 94 | 0.440 | 0.440 | 0 | 6.545 |
| S2 | T-base | V3 | 100 | 91 | 850.072 | 780.681 | 4.966 | 33 | 11.594 | 0 | 0 | 0.910 | 0.910 | 0 | 11.330 |
| S3 | T-base | V1 | 100 | 18 | 526.536 | 492.189 | 0.000 | 18 | 42.182 | 70 | 146 | 0.180 | 0.180 | 104 | 0.000 |
| S3 | T-base | V2 | 100 | 33 | 502.956 | 456.248 | 6.951 | 17 | 28.917 | 58 | 123 | 0.330 | 0.330 | 91 | 7.137 |
| S3 | T-base | V3 | 100 | 78 | 559.276 | 498.867 | 6.888 | 18 | 11.595 | 0 | 0 | 0.780 | 0.780 | 0 | 14.510 |
| S1 | T-perturbed | V1 | 100 | 100 | 677.479 | 673.550 | 0.000 | 100 | 31.990 | 0 | 0 | 1.000 | 1.000 | 0 | 0.000 |
| S1 | T-perturbed | V2 | 100 | 100 | 607.330 | 586.621 | 9.122 | 100 | 20.257 | 0 | 0 | 1.000 | 1.000 | 0 | 5.091 |
| S1 | T-perturbed | V3 | 100 | 100 | 606.644 | 586.621 | 9.172 | 100 | 12.587 | 0 | 0 | 1.000 | 1.000 | 0 | 5.046 |
| S2 | T-perturbed | V1 | 100 | 36 | 934.196 | 813.525 | 0.000 | 36 | 53.754 | 64 | 110 | 0.360 | 0.360 | 0 | 0.000 |
| S2 | T-perturbed | V2 | 100 | 48 | 837.811 | 749.107 | 4.934 | 36 | 47.001 | 52 | 89 | 0.480 | 0.480 | 0 | 6.529 |
| S2 | T-perturbed | V3 | 100 | 91 | 870.990 | 786.493 | 2.009 | 36 | 13.096 | 0 | 0 | 0.910 | 0.910 | 0 | 11.330 |
| S3 | T-perturbed | V1 | 100 | 18 | 530.195 | 489.620 | 0.000 | 18 | 42.359 | 66 | 140 | 0.180 | 0.180 | 104 | 0.000 |
| S3 | T-perturbed | V2 | 100 | 33 | 509.565 | 478.203 | 6.643 | 17 | 29.769 | 56 | 119 | 0.330 | 0.330 | 91 | 7.137 |
| S3 | T-perturbed | V3 | 100 | 78 | 567.235 | 501.572 | 6.739 | 18 | 12.480 | 0 | 0 | 0.780 | 0.780 | 0 | 14.510 |
| S1 | T-adversarial | V1 | 100 | 100 | 782.464 | 749.601 | 0.000 | 100 | 38.289 | 0 | 0 | 1.000 | 1.000 | 0 | 0.000 |
| S1 | T-adversarial | V2 | 100 | 100 | 756.514 | 728.250 | 2.326 | 100 | 33.097 | 0 | 0 | 1.000 | 1.000 | 0 | 5.091 |
| S1 | T-adversarial | V3 | 100 | 100 | 757.562 | 728.250 | 2.163 | 100 | 27.467 | 0 | 0 | 1.000 | 1.000 | 0 | 5.046 |
| S2 | T-adversarial | V1 | 100 | 35 | 914.041 | 820.637 | 0.000 | 35 | 54.287 | 65 | 113 | 0.350 | 0.350 | 0 | 0.000 |
| S2 | T-adversarial | V2 | 100 | 47 | 903.454 | 867.112 | -0.979 | 35 | 52.081 | 53 | 90 | 0.470 | 0.470 | 0 | 6.665 |
| S2 | T-adversarial | V3 | 100 | 91 | 1039.335 | 932.203 | -2.177 | 35 | 25.535 | 0 | 0 | 0.910 | 0.910 | 0 | 11.330 |
| S3 | T-adversarial | V1 | 100 | 18 | 573.701 | 570.547 | 0.000 | 18 | 45.242 | 67 | 139 | 0.180 | 0.180 | 104 | 0.000 |
| S3 | T-adversarial | V2 | 100 | 33 | 613.705 | 548.935 | 0.482 | 17 | 40.116 | 54 | 115 | 0.330 | 0.330 | 91 | 7.137 |
| S3 | T-adversarial | V3 | 100 | 78 | 692.289 | 636.504 | 1.096 | 18 | 24.769 | 0 | 0 | 0.780 | 0.780 | 0 | 14.510 |

## Algorithm iterations

| iteration | p50_ms | p95_ms | mean_expanded | setup_ms | identical_cost |
| --- | --- | --- | --- | --- | --- |
| I1 NetworkX static | 2.999 | 6.866 | not instrumented | 117.469 | True |
| I2 Dijkstra | 19.693 | 37.576 | 5011.580 | 0 | True |
| I3 A* | 16.005 | 40.682 | 3760.660 | 0 | True |
| I4 A* compiled | 12.758 | 28.454 | 3760.660 | 35.507 | True |

## Alternative tracks (20 pairs)

| method | mean_ms | mean_diverse |
| --- | --- | --- |
| penalty | 55.487 | 1.950 |
| Yen | 300.813 | 0.150 |

## Graph tracks (20 shared pairs)

| track | nodes | edges | mean_eta_s |
| --- | --- | --- | --- |
| G-A | 3160 | 6979 | 493.786 |
| G-B | 9654 | 21928 | 477.804 |


## Exploratory uncertainty: one fixed corridor, 1,000 seeded draws

| policy | runs | critical_probability | mean_safe_eta_s | p95_safe_eta_s |
| --- | --- | --- | --- | --- |
| expected depth | 1000 | 0.242 | 105.469 | 166.129 |
| depth +5cm margin | 1000 | 0.000 | 239.680 | 332.734 |

Gaussian depth mean 0.16 m, sigma 0.06 m; congestion factor uniform [0.5,0.7]; stochastic signal arrivals. This is synthetic sensitivity analysis, not calibrated risk.
