# Simulated benchmark evidence

No real trips. Synthetic truth shares reference speeds/flood tiers, structurally favoring V3; this is not empirical calibration. Unsafe/no-route cases are censored; saved-time percentages use only paired safe trips. I1/I4 setup is separately reported; I4 reuses one immutable context across 50 OD pairs. Memory samples exclude instrumentation from latency.

## Cost-model iterations

| scenario | model | trips | completed | mean_sim_s | median_sim_s | saved_vs_v1_pct | paired_safe_n | mape_pct | critical | closures | distance_overhead_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | V1 | 100 | 100 | 810.208 | 805.638 | 0.000 | 100 | 32.636 | 0 | 0 | 0.000 |
| S1 | V2 | 100 | 100 | 723.470 | 690.130 | 9.642 | 100 | 18.182 | 0 | 0 | 5.311 |
| S1 | V3 | 100 | 100 | 724.141 | 690.130 | 9.568 | 100 | 11.141 | 0 | 0 | 5.090 |
| S2 | V1 | 100 | 33 | 1130.267 | 1209.776 | 0.000 | 33 | 54.135 | 137 | 0 | 0.000 |
| S2 | V2 | 100 | 42 | 1044.670 | 1101.259 | 4.867 | 31 | 44.587 | 110 | 0 | 7.973 |
| S2 | V3 | 100 | 88 | 1060.891 | 1051.404 | 5.689 | 33 | 9.863 | 0 | 0 | 13.414 |
| S3 | V1 | 100 | 18 | 576.286 | 565.453 | 0.000 | 18 | 42.331 | 121 | 89 | 0.000 |
| S3 | V2 | 100 | 29 | 686.503 | 616.238 | 1.746 | 18 | 27.555 | 102 | 67 | 8.000 |
| S3 | V3 | 100 | 97 | 786.954 | 725.031 | 5.382 | 18 | 12.520 | 0 | 0 | 18.473 |

## Algorithm iterations

| iteration | p50_ms | p95_ms | mean_expanded | setup_ms | identical_cost |
| --- | --- | --- | --- | --- | --- |
| I1 NetworkX static | 4.417 | 12.434 | not instrumented | 96.438 | True |
| I2 Dijkstra | 34.967 | 99.625 | 8063.560 | 0 | True |
| I3 A* | 26.442 | 70.691 | 5898.580 | 0 | True |
| I4 A* compiled | 20.084 | 51.095 | 5898.580 | 142.942 | True |

## Alternative tracks (20 pairs)

| method | mean_ms | mean_diverse |
| --- | --- | --- |
| penalty | 62.377 | 2 |
| Yen | 499.991 | 0 |

## Graph tracks (20 shared pairs)

| track | nodes | edges | mean_eta_s |
| --- | --- | --- | --- |
| G-A | 6447 | 14013 | 637.205 |
| G-B | 15893 | 35813 | 638.077 |


## Exploratory uncertainty: one fixed corridor, 1,000 seeded draws

| policy | runs | critical_probability | mean_safe_eta_s | p95_safe_eta_s |
| --- | --- | --- | --- | --- |
| expected depth | 1000 | 0.242 | 108.154 | 169.293 |
| depth +5cm margin | 1000 | 0.000 | 240.264 | 333.044 |

Gaussian depth mean 0.16 m, sigma 0.06 m; congestion factor uniform [0.5,0.7]; stochastic signal arrivals. This is synthetic sensitivity analysis, not calibrated risk.
