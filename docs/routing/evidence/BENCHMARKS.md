# Simulated benchmark evidence

No real trips. Unsafe/no-route cases are censored; saved-time percentages use only paired safe trips. I1/I4 setup is separately reported; I4 reuses one immutable context across 50 OD pairs. Memory samples exclude instrumentation from latency.

## Cost-model iterations

| scenario | model | trips | completed | mean_sim_s | median_sim_s | saved_vs_v1_pct | paired_safe_n | mape_pct | critical | closures | distance_overhead_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | V1 | 100 | 100 | 777.310 | 776.025 | 0.000 | 100 | 32.345 | 0 | 0 | 0.000 |
| S1 | V2 | 100 | 100 | 697.961 | 649.032 | 9.070 | 100 | 18.227 | 0 | 0 | 5.380 |
| S1 | V3 | 100 | 100 | 697.911 | 631.212 | 8.920 | 100 | 11.065 | 0 | 0 | 4.876 |
| S2 | V1 | 100 | 27 | 1091.570 | 997.050 | 0.000 | 27 | 54.152 | 128 | 0 | 0.000 |
| S2 | V2 | 100 | 41 | 1043.266 | 982.794 | 5.238 | 27 | 44.159 | 90 | 0 | 7.829 |
| S2 | V3 | 100 | 94 | 1085.889 | 1069.526 | 5.720 | 27 | 11.173 | 0 | 0 | 10.309 |
| S3 | V1 | 100 | 20 | 648.979 | 655.793 | 0.000 | 20 | 43.238 | 111 | 84 | 0.000 |
| S3 | V2 | 100 | 35 | 633.517 | 582.634 | 4.709 | 18 | 29.302 | 77 | 67 | 8.501 |
| S3 | V3 | 100 | 90 | 693.922 | 586.477 | 7.508 | 20 | 11.680 | 0 | 0 | 13.572 |

## Algorithm iterations

| iteration | p50_ms | p95_ms | mean_expanded | setup_ms | identical_cost |
| --- | --- | --- | --- | --- | --- |
| I1 NetworkX static | 5.160 | 13.526 | not instrumented | 94.268 | True |
| I2 Dijkstra | 35.427 | 104.132 | 7696.060 | 0 | True |
| I3 A* | 26.527 | 79.749 | 5560.980 | 0 | True |
| I4 A* compiled | 19.672 | 51.298 | 5560.980 | 115.754 | True |

## Alternative tracks (20 pairs)

| method | mean_ms | mean_diverse |
| --- | --- | --- |
| penalty | 75.601 | 2 |
| Yen | 622.891 | 0.150 |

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
