# Simulated benchmark evidence

No real trips. Synthetic truth shares reference speeds/flood tiers, structurally favoring V3; this is not empirical calibration. Unsafe/no-route cases are censored; saved-time percentages use only paired safe trips. I1/I4 setup is separately reported; I4 reuses one immutable context across 50 OD pairs. Memory samples exclude instrumentation from latency.

## Cost-model iterations

| scenario | model | trips | completed | mean_sim_s | median_sim_s | saved_vs_v1_pct | paired_safe_n | mape_pct | critical | closures | distance_overhead_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | V1 | 100 | 100 | 622.587 | 655.586 | 0.000 | 100 | 32.650 | 0 | 0 | 0.000 |
| S1 | V2 | 100 | 100 | 547.728 | 542.425 | 11.722 | 100 | 20.420 | 0 | 0 | 7.669 |
| S1 | V3 | 100 | 100 | 551.030 | 542.425 | 11.263 | 100 | 13.098 | 0 | 0 | 7.070 |
| S2 | V1 | 100 | 30 | 844.462 | 898.255 | 0.000 | 30 | 54.496 | 144 | 0 | 0.000 |
| S2 | V2 | 100 | 46 | 726.823 | 773.784 | 8.061 | 28 | 42.909 | 109 | 0 | 7.566 |
| S2 | V3 | 100 | 96 | 774.771 | 777.758 | 8.836 | 30 | 9.548 | 0 | 0 | 11.493 |
| S3 | V1 | 100 | 18 | 727.842 | 793.328 | 0.000 | 18 | 41.245 | 138 | 96 | 0.000 |
| S3 | V2 | 100 | 32 | 483.688 | 454.997 | 13.847 | 15 | 25.042 | 118 | 88 | 9.645 |
| S3 | V3 | 100 | 84 | 577.310 | 604.882 | 13.480 | 18 | 10.170 | 0 | 0 | 16.493 |

## Algorithm iterations

| iteration | p50_ms | p95_ms | mean_expanded | setup_ms | identical_cost |
| --- | --- | --- | --- | --- | --- |
| I1 NetworkX static | 2.876 | 8.018 | not instrumented | 59.717 | True |
| I2 Dijkstra | 30.183 | 67.538 | 4519.620 | 0 | True |
| I3 A* | 26.082 | 79.071 | 3425.200 | 0 | True |
| I4 A* compiled | 18.908 | 55.870 | 3425.200 | 134.823 | True |

## Alternative tracks (20 pairs)

| method | mean_ms | mean_diverse |
| --- | --- | --- |
| penalty | 57.040 | 2 |
| Yen | 282.928 | 0.150 |

## Graph tracks (20 shared pairs)

| track | nodes | edges | mean_eta_s |
| --- | --- | --- | --- |
| G-A | 2963 | 6557 | 413.659 |
| G-B | 9212 | 20939 | 395.775 |


## Exploratory uncertainty: one fixed corridor, 1,000 seeded draws

| policy | runs | critical_probability | mean_safe_eta_s | p95_safe_eta_s |
| --- | --- | --- | --- | --- |
| expected depth | 1000 | 0.242 | 108.154 | 169.293 |
| depth +5cm margin | 1000 | 0.000 | 240.264 | 333.044 |

Gaussian depth mean 0.16 m, sigma 0.06 m; congestion factor uniform [0.5,0.7]; stochastic signal arrivals. This is synthetic sensitivity analysis, not calibrated risk.
