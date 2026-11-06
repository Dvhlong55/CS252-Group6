# Screenshots from this run

Browser captures use headless Chromium, 1440 × 900 CSS pixels and deviceScaleFactor 2. External browser requests are blocked. CLI images render freshly captured stdout with the actual command. Every hazard/travel-time case is simulation on committed real OSM roads.

## S01_cli_scooter_flood.png

Scenario — CLI scooter flood

Input: OD 366419346 → 14086099584, SCOOTER_AUTO, V3 A*, 2026-11-06 17:30 ICT, Bạch Đằng edge 366419346:12437015526:0, simulated depth 0.30 m

Output: status | model | distance_m | ETA_s | drive_s | signal_s | hazard_s | latency_ms
OK | V3[reference,snapshot] | 812.6 | 222.14 | 141.14 | 81.00 | 0.00 | 941.47
81.0 s expected waiting at 2 signalised junctions.
Optimal for the departure snapshot; in-transit conditions may change.
Excluded Bạch Đằng: estimated depth 0.30 m > SCOOTER_AUTO clearance 0.20 m.
Alternative 1: ETA 260.3s, ΔETA +38.1s, Δdistance +7.3m
Alternative 2: ETA 280.1s, ΔETA +57.9s, Δdistance +237.8m

Command
```text
.cache/lab04/venv/bin/python -m smartroute.routing.cli --from 366419346 --to 14086099584 --vehicle SCOOTER_AUTO --depart 2026-11-06T17:30:00+07:00 --model V3 --algorithm astar --flood-edge 366419346:12437015526:0 --depth 0.30
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:33.820068+00:00`. SHA-256 `df732eb328a802e115662b1cdda1c5e3037dcaa53fac494942bce64efe95738d`.

## S02_cli_suv_flood.png

Scenario — CLI suv flood

Input: OD 366419346 → 14086099584, SUV, V3 A*, 2026-11-06 17:30 ICT, Bạch Đằng edge 366419346:12437015526:0, simulated depth 0.30 m

Output: status | model | distance_m | ETA_s | drive_s | signal_s | hazard_s | latency_ms
OK | V3[reference,snapshot] | 389.7 | 99.98 | 58.46 | 40.50 | 1.03 | 941.50
40.5 s expected waiting at 1 signalised junctions.
Optimal for the departure snapshot; in-transit conditions may change.

Command
```text
.cache/lab04/venv/bin/python -m smartroute.routing.cli --from 366419346 --to 14086099584 --vehicle SUV --depart 2026-11-06T17:30:00+07:00 --model V3 --algorithm astar --flood-edge 366419346:12437015526:0 --depth 0.30
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:36.458930+00:00`. SHA-256 `8f2e2e2d5f275e6213cb72fecbb38cea14e0190cf684629d60ede4c3ba609b0d`.

## S03_viewer_normal.png

Scenario — normal

Input: {"origin": 366419346, "destination": 14086099584, "vehicle": "SCOOTER_AUTO", "model": "V3", "algorithm": "astar", "overlay": "none", "depth_m": 0.3, "depart_at": 1793961000.0}

Output: OK, ETA 98.956310 s, distance 389.708734 m, 19 edges, max depth 0.00 m, independent verifier accepted, warm render 0.035344 s. Detailed API output in viewer_normal.json.

Command
```text
/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504 (opens http://127.0.0.1:8504/?scenario=normal)
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:40.643596+00:00`. SHA-256 `a7ef4503896565fed3f2e225f94537c5c4f1ebd70d31a5929e0e97b33a7e77a8`.

## S04_viewer_flood_scooter.png

Scenario — flood_scooter

Input: {"origin": 366419346, "destination": 14086099584, "vehicle": "SCOOTER_AUTO", "model": "V3", "algorithm": "astar", "overlay": "flood", "depth_m": 0.3, "depart_at": 1793961000.0}

Output: OK, ETA 222.143046 s, distance 812.614798 m, 25 edges, max depth 0.00 m, independent verifier accepted, warm render 0.035574 s. Detailed API output in viewer_flood_scooter.json.

Command
```text
/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504 (opens http://127.0.0.1:8504/?scenario=flood_scooter)
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:42.277430+00:00`. SHA-256 `8eb344ca86173fde6285b2c596131712fa8c70046cd1f89349a8c701b340319b`.

## S05_viewer_flood_suv.png

Scenario — flood_suv

Input: {"origin": 366419346, "destination": 14086099584, "vehicle": "SUV", "model": "V3", "algorithm": "astar", "overlay": "flood", "depth_m": 0.3, "depart_at": 1793961000.0}

Output: OK, ETA 99.983616 s, distance 389.708734 m, 19 edges, max depth 0.30 m, independent verifier accepted, warm render 0.065655 s. Detailed API output in viewer_flood_suv.json.

Command
```text
/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504 (opens http://127.0.0.1:8504/?scenario=flood_suv)
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:44.154796+00:00`. SHA-256 `8f90790aca3052aaf8d4f6bd0720bd6db0f8a32c71bec353674c64e73a358ed3`.

## S06_viewer_closure.png

Scenario — closure

Input: {"origin": 366419346, "destination": 14086099584, "vehicle": "SCOOTER_AUTO", "model": "V3", "algorithm": "astar", "overlay": "closure", "depth_m": 0.3, "depart_at": 1793961000.0}

Output: OK, ETA 222.143046 s, distance 812.614798 m, 25 edges, max depth 0.00 m, independent verifier accepted, warm render 0.040744 s. Detailed API output in viewer_closure.json.

Command
```text
/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504 (opens http://127.0.0.1:8504/?scenario=closure)
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:45.749977+00:00`. SHA-256 `e713e44542bc9d18c3508a78a00cda14a2425aaccf49c3c4f2ee1f7b8971edb0`.

## S07_viewer_dijkstra_vs_astar.png

Scenario — compare

Input: {"origin": 366419346, "destination": 14086099584, "vehicle": "SCOOTER_AUTO", "model": "V3", "algorithm": "astar", "overlay": "none", "depth_m": 0.3, "depart_at": 1793961000.0}

Output: OK, ETA 98.956310 s, distance 389.708734 m, 19 edges, max depth 0.00 m, independent verifier accepted, warm render 0.042363 s. Detailed API output in viewer_compare.json.

Command
```text
/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504 (opens http://127.0.0.1:8504/?scenario=compare)
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:47.341950+00:00`. SHA-256 `0b6123456b43e3bf8f8c2150cb39472affbfd50fe87d3472831bb642756bc3cb`.

## S08_tests_green.png

Scenario — Routing and viewer verification

Input: Unchanged dcabf06 routing tree in a disposable checkout, frozen graphs/truth/goldens, current viewer tests

Output: Unchanged routing gate, captured from final_routing_gate.txt
All checks passed!
Success: no issues found in 16 source files
Required test coverage of 92% reached. Total coverage: 92.96%
138 passed, 1 deselected, 47409 warnings in 64.69s (0:01:04)
2 passed, 137 deselected in 24.03s
search.py: 97.0588% (required >=95%)
costs.py: 97.5000% (required >=95%)
verify.py: 95.9459% (required >=95%)
Strict gate overall FAIL — inherited historical scope blocker. See BLOCKERS.md.

Viewer tests executed now
..................................                                       [100%]
34 passed in 4.58s


Command
```text
python benchmarks/routing/quality_gate.py --label lab04_final
$ .cache/lab04/venv/bin/python -m pytest lab04/25125051_Lab04/01_source_code/route_demo_viewer/tests -q
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:52.523345+00:00`. SHA-256 `1e8a411436bd8ab9e24c924b17c506aea634b8b25dfdfb8f213c0b0c75247d85`.

The requested S08 filename is retained. Its visible output distinguishes passing tests from the inherited strict-gate scope failure.
