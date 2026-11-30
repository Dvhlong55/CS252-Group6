| iteration | regime | p50_ms | p95_ms | mean_nodes_expanded | expanded_reduction_vs_I2_pct | p95_under_50ms |
|---|---|---|---|---|---|---|
| I1 NetworkX static | static overlay | 5.0 | 10.3 | not instrumented |  | yes |
| I2 Dijkstra | static overlay | 32.3 | 78.1 | 5084 | 0.0 | no |
| I3 A* | static overlay | 25.0 | 53.7 | 3830 | 24.7 | no |
| I4 A* compiled | static overlay | 22.2 | 46.9 | 3830 | 24.7 | yes |
| I1-dynamic | overlay changes every query (setup included) | 166.2 | 179.8 | not recorded |  | no |
| I2 Dijkstra | overlay changes every query (setup included) | 18.0 | 59.1 | not recorded |  | no |
| I3 A* | overlay changes every query (setup included) | 12.6 | 62.1 | not recorded |  | no |
| I4 compiled per query | overlay changes every query (setup included) | 66.8 | 152.2 | not recorded |  | no |

Source: docs/routing/evidence/algorithm_summary.csv and dynamic_i1_summary.csv (seed 42, simulation workload). Wall-clock values vary by machine. The 50 ms target is met only in the static-overlay regime; when the overlay changes on every query the p95 is above 50 ms for every method.
