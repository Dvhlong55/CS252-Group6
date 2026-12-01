| area | nodes | edges | file MiB | load s | peak RSS MiB | search | p50 ms | p95 ms | max ms | nodes expanded |
|---|---|---|---|---|---|---|---|---|---|---|
| binh_thanh | 9,654 | 21,928 | 1.45 | 0.83 | 400.8 | Dijkstra (on-the-fly signal) | 32.1 | 55.83 | 60.88 | 4739.0 |
| binh_thanh | 9,654 | 21,928 | 1.45 | 0.83 | 400.8 | TD-A* + D_base memo (plan_route) | 29.96 | 62.59 | 74.19 | 3956.6 |
| binh_thanh | 9,654 | 21,928 | 1.45 | 0.83 | 400.8 | plan_route end-to-end (coords, k=0) | 33.74 | 66.48 | 75.98 | None |
| hcmc | 146,954 | 330,998 | 22.13 | 14.22 | 3111.6 | Dijkstra (on-the-fly signal) | 604.6 | 1100.53 | 1204.65 | 76031.0 |
| hcmc | 146,954 | 330,998 | 22.13 | 14.22 | 3111.6 | TD-A* + D_base memo (plan_route) | 487.94 | 1143.53 | 1207.59 | 60105.7 |
| hcmc | 146,954 | 330,998 | 22.13 | 14.22 | 3111.6 | plan_route end-to-end (coords, k=0) | 572.88 | 1280.06 | 1489.84 | None |

Machine: arm64 macOS-27.2-arm64-arm-64bit, Python 3.11.17. 50 seeded OD pairs (seed 42) per area from the scooter public core, depart 2026-11-21 17:30 ICT, no overlay, search only, min of 3 runs. Peak RSS is ru_maxrss of a fresh process after load_graph.
