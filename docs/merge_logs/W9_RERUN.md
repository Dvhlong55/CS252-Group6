# W9 benchmark rerun

The rerun used code at `7cd37a721d09b8b6289377752ff260cc59ce0feb` on `demo_fix`, including the upstream GPS/QĐ11 changes at `873e7f4b4810baac52fdca77c14d8daaae9a70bd`. The comparison column comes from the committed CSVs at `origin/demo` (`ffaeefed92f1766b17a9ba37e8c9578105f38c57`).

## Reproduction

From the repository root, using Python 3.11.17 and the checked-in SC1, SC2 and SC3 YAML and elevation graphs, run the following commands. The hash seed was 42. The scripts enumerate every configured case and use no random sampling.

```sh
PYTHONHASHSEED=42 .venv/bin/python tests/benchmark/departure_time_benchmark.py tests/benchmark/scenarios/SC*.yaml
PYTHONHASHSEED=42 .venv/bin/python tests/benchmark/hub_benchmark.py tests/benchmark/scenarios/SC*.yaml
PYTHONHASHSEED=42 .venv/bin/python tests/benchmark/make_charts_w9.py
PYTHONHASHSEED=42 .venv/bin/python tests/benchmark/mape_gmaps.py
```

The sweep covers 20 scenario/depth/vehicle/OD combinations at offsets 0, 15, 30, 60, 90, 120 and 180 minutes. Safe completion counts a planner status of `OK`. Hub totals include the reported transfer dwell. The departure summary ranks safe arrivals by wait plus travel. Its times use the benchmark's V3 departure-snapshot score. Routing uses the public QĐ5 default of α = 1 (time only).

| Measurement | Dy’s evidence | Rerun | Explanation |
| --- | ---: | ---: | --- |
| Direct safe trips at departure | 15/20 (75%) | 14/20 (70%) | The SC3 manual motorbike reaches its 0.30 m clearance at departure. F-0001 blocks equality. |
| Successful departure offsets, SC1 / SC2 / SC3 | 28/28 · 52/56 · 53/56 | 28/28 · 52/56 · 52/56 | SC3 loses the same equality case. Successful routes in both sweeps had zero recorded unsafe edges. |
| Earliest safe arrival leaving now / after 15 min / after 30 min | 15 / 3 / 2 | 14 / 4 / 2 | The affected SC3 bike can leave at +15 min under the assumed decay model. All 20 cases still have a safe departure in the window. |
| SC3 manual bike at 0.30 m, best arrival after report | 629.4 s | 1,790.9 s | The new best arrival includes 900 s of waiting. |
| SC1 dry scooter, in-vehicle time leaving now | 339.9 s | 380.4 s | The dry trip also changes. The V3 signal model now uses the time-dependent junction queue factor (QĐ8). The inputs and α = 1 exclude flood exposure weighting as an explanation for this dry case. |
| Hub statuses recorded | 0/20 | 20/20 | The harness now calls the real QĐ18 planner on each trip. |
| Safe trips with transfers available | Unmeasured | 20/20 (100%) | 14 direct and 6 two-leg transfers through Hàng Xanh, three each in SC2 and SC3. The direct-only rate on the same rerun is 70%. |
| Hub transfer duration including 600 s dwell | Unmeasured | SC2 991.0 s · SC3 1,682.7 s | Totals use the planner’s leg times and its modeled boarding delay. |
| Google Maps MAPE | No committed W9 score | 0 of 2 trips scored | The offline script read both ground-truth rows. Row 1 lacks HUTECH origin coordinates and row 2 lacks Ung Văn Khiêm destination coordinates. The per-row CSV records both exclusions. The summary contains only its header. |

All seven result CSVs and the 1650 × 600 PNG had identical SHA-256 hashes when rerun across the upstream UI merge. The PNG passed Pillow’s integrity check. The two MAPE outputs record the actual offline run. No external lookup or API key was used.
