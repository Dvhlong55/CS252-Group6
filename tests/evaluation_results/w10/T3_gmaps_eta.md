| distance group | trips (OK) | MAPE % | median APE % | mean (SmartRoute - Google) min |
|---|---|---|---|---|
| < 0.5 km | 6 | 29.22 | 29.78 | -1.70 |
| 0.5-1.5 km | 19 | 24.24 | 15.19 | -2.00 |
| 1.5-3 km | 17 | 19.76 | 17.20 | -3.81 |
| 3-6 km | 14 | 22.87 | 19.39 | +0.73 |
| All (OK trips) | 56 | 23.07 | 17.70 | -1.84 |

Trips: 60; SmartRoute returned a route for 56; NO_SAFE_ROUTE for 4 (A1R, R1_2, R2_1, S1_OD1), excluded from MAPE. SmartRoute ETA lower than Google in 39/56 trips; weighted APE 22.69 %.

Source: data/gmaps_ground_truth/w10_eta_60_trips.csv (Google Maps, DRIVE, 'leave now', read 30/11/2026 17:21-17:33 ICT; SmartRoute sedan, flood depth 0 m, build demo_fix 7dd1a47). Single evening window, one day. Google ETA is rounded to whole minutes under live traffic: this is agreement with Google Maps, not error against measured travel times, and it is not the simulated-truth MAPE of Table 2.
