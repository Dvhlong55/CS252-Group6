| truth_regime | model | trips | safe_completion_pct | hydrolock_risk_pct | no_safe_route_pct | eta_mape_pct | mape_paired_n |
|---|---|---|---|---|---|---|---|
| T-base | V1 | 100 | 30.0 | 64.0 | 6.0 | 53.3 | 30 |
| T-base | V2 | 100 | 42.0 | 52.0 | 6.0 | 45.9 | 30 |
| T-base | V3 | 100 | 85.0 | 0.0 | 15.0 | 11.8 | 30 |
| T-perturbed | V1 | 100 | 33.0 | 61.0 | 6.0 | 54.3 | 33 |
| T-perturbed | V2 | 100 | 45.0 | 49.0 | 6.0 | 46.8 | 33 |
| T-perturbed | V3 | 100 | 85.0 | 0.0 | 15.0 | 13.1 | 33 |
| T-adversarial | V1 | 100 | 31.0 | 63.0 | 6.0 | 57.6 | 31 |
| T-adversarial | V2 | 100 | 43.0 | 51.0 | 6.0 | 53.2 | 31 |
| T-adversarial | V3 | 100 | 85.0 | 0.0 | 15.0 | 25.7 | 31 |

Source: docs/routing/evidence/scenario_summary.csv and scenario_trips.csv (S2, 100 trips per cell, seed 42). SIMULATION: truth durations are seeded synthetic regimes; MAPE is against that simulated truth, not against Google Maps. hydrolock_risk_pct = trips whose route contains at least one edge at or above the critical depth. no_safe_route_pct = trips the router refused (status NO_SAFE_ROUTE). MAPE is computed on the same paired set of trips for all three models (paired_n), so it is comparable across V1-V3. Under the adversarial regime (lognormal speeds, quadratic flood drag) V3's MAPE is about twice its T-base value.
