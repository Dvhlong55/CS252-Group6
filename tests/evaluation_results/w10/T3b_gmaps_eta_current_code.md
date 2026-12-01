| distance group | trips | MAPE % (30/11 build, trips with a route) | MAPE % (current code, all trips) |
|---|---|---|---|
| < 0.5 km | 6 | 29.22 (n=6) | 23.67 (n=6) |
| 0.5-1.5 km | 20 | 24.24 (n=19) | 25.90 (n=20) |
| 1.5-3 km | 18 | 19.76 (n=17) | 15.39 (n=18) |
| 3-6 km | 16 | 22.87 (n=14) | 22.44 (n=16) |
| All | 60 | 23.07 (n=56) | 21.60 (n=60) |

Current code: 60/60 trips return a route (30/11 build: 56/60; NO_SAFE_ROUTE on A1R, R1_2, R2_1, S1_OD1). Median APE 14.18 %, mean (SmartRoute - Google) -0.86 min, SmartRoute lower on 33/60.

Build evaluated: demo_fix dcc1a22. Google ETAs are the 30/11/2026 17:21-17:33 readings (integer minutes, live traffic); only the SmartRoute side is recomputed, so this measures agreement with Google Maps, not travel-time error, and the traffic state is not re-observed.
