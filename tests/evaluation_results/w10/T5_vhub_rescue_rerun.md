| scenario | trips | v3_no_safe_route | completed_before_pct | rescued_by_vhub | completed_after_pct | median_multimodal_min | hubs |
|---|---|---|---|---|---|---|---|
| S2 | 100 | 15 | 85.0 | 6 | 91.0 | 47.6 | 5 |
| S3 | 100 | 24 | 76.0 | 2 | 78.0 | 29.4 | 5 |

Source: benchmarks/routing/vhub_rescue.py. Same seeded S2/S3 hazards as docs/routing/evidence/scenario_summary.csv (seed 42, 50 OD pairs x scooter/SUV). V3 here is the live plan_route (depart epoch 0), so its NO_SAFE_ROUTE count can differ slightly from the frozen evidence. A trip is rescued when plan_multimodal finds a verified two-leg route through one of the 5 fixed hubs (10 min transfer, leg 2 at H_safe 0.50 m). CLOSED edges block every vehicle. Simulation, not field data.
