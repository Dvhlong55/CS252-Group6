| metric | value |
|---|---|
| queries | 64 |
| slots_per_query | [9] |
| recommend_leave_now_pct | 100.0 |
| mean_arrival_saved_min | 0.0 |
| mean_in_vehicle_eta_saved_min | 4.93 |
| mean_flood_points_avoided | 0 |
| sweep_p50_ms | 247.4 |
| sweep_p95_ms | 1914.6 |

Source: benchmarks/routing/departure_window.py, in-process FastAPI /api/departure_advisor, demo hydrology (live=0), 2 dates x 4 departure times x 4 OD pairs x 2 vehicles. Recommended slot = earliest arrival t0 + ETA among verified slots (QĐ17). arrival_saved = arrival(leave now) - arrival(best); sweep_ms covers all 9 plan_route calls plus hydrology. Simulation, not field data.
