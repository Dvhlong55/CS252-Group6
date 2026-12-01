| date | leave_at | queries | base_status | median_base_max_flood_cm | median_in_vehicle_eta_now_min | median_in_vehicle_eta_at_best_min | median_in_vehicle_saving_min | median_wait_min | median_door_to_door_delta_min | recommends_leaving_now_pct | recommends_window_end_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2025-11-03 | 16:30 | 8 | DANGER_FLOOD x7, REROUTED x1 | 29.0 | 6.7 | 5.7 | 1.1 | 180.0 | 178.9 | 0 | 100 |
| 2025-11-03 | 17:00 | 8 | DANGER_FLOOD x7, REROUTED x1 | 32.0 | 8.8 | 5.2 | 3.5 | 180.0 | 176.4 | 0 | 100 |
| 2025-11-03 | 17:30 | 8 | DANGER_FLOOD x7, REROUTED x1 | 36.0 | 11.4 | 5.0 | 6.3 | 180.0 | 165.3 | 0 | 62 |
| 2025-11-03 | 18:00 | 8 | DANGER_FLOOD x7, REROUTED x1 | 32.0 | 11.4 | 5.0 | 6.4 | 180.0 | 165.2 | 0 | 62 |
| 2025-11-06 | 16:30 | 8 | SAFE x8 | 3.0 | 6.7 | 5.7 | 1.1 | 180.0 | 178.9 | 0 | 100 |
| 2025-11-06 | 17:00 | 8 | SAFE x8 | 7.0 | 8.8 | 5.2 | 3.5 | 180.0 | 176.4 | 0 | 100 |
| 2025-11-06 | 17:30 | 8 | SAFE x8 | 11.0 | 11.4 | 5.0 | 6.3 | 180.0 | 165.3 | 0 | 62 |
| 2025-11-06 | 18:00 | 8 | SAFE x8 | 7.0 | 11.4 | 5.0 | 6.4 | 180.0 | 165.2 | 0 | 62 |

Source: tests/benchmark/departure_advisor_benchmark.py, real /api/departure_advisor on this branch (4 OD pairs x 2 vehicles per row, horizon 180 min, step 15 min, live=0). Engine: demo hydrology (date/time model), the M5 forecaster was not active in the measuring environment, so wet-edge counts are 0 and flood depth is reported as max_flood_cm. in_vehicle saving = ETA(now) - ETA(best slot); door_to_door_delta = wait + ETA(best) - ETA(now), so a positive value means the recommended departure arrives LATER than leaving now. The advisor ranks slots by in-vehicle ETA and does not charge for waiting.
