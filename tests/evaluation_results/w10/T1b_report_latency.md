| configuration | pairs | repeats_min_of | p50_ms | p95_ms | p99_ms | mean_nodes_expanded |
|---|---|---|---|---|---|---|
| Dijkstra (on-the-fly signal) | 200 | 3 | 27.54 | 48.91 | 50.3 | 4940.0 |
| TD-A* (on-the-fly signal) | 200 | 3 | 25.06 | 53.33 | 57.72 | 4100.2 |
| TD-A* + D_base memo (plan_route) | 200 | 3 | 25.27 | 53.86 | 58.45 | 4100.9 |

Machine: arm, 36 GiB RAM, Python 3.11.17. Graph: 9,654 nodes, 21,928 edges. 200 seeded OD pairs (seed 42) from the scooter public core, depart 2026-11-21 17:30 ICT, no flood overlay; each pair timed 3 times, minimum kept. Search only (no snapping, verification or alternatives). Dijkstra and A* return identical costs on every pair; the memoized table keys the cycle by node (most important incident road), so its costs can differ from the per-edge on-the-fly cycle on mixed-class junctions.
