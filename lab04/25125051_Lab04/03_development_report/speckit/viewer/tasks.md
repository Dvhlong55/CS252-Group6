# Tasks - Route Demo Viewer

Specification and plan precede this task breakdown. Paths are repository-relative. Checked items will carry actual commit hashes after execution.

## Setup and foundation
- [x] T001 Write isolated dependency instructions in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/requirements-viewer.txt`. (execution/source commit `dc2d263`).
- [x] T002 Add module import/fixture setup in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/tests/conftest.py` (depends T001). (execution/source commit `dc2d263`).

## US1 - inspect a route
- [x] T003 [P] [US1] Write formatting, rejected-route and geometry tests in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/tests/test_render.py` and run red (depends T002). (execution/source commit `dc2d263`).
- [x] T004 [US1] Implement pure metric formatting and offline Folium map in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/render.py` (depends T003). (execution/source commit `7d99447`).
- [x] T005 [US1] Implement sidebar, departure handling, API call and metric panel in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/app.py` (depends T004). (execution/source commit `7d99447`).

## US2 - inspect simulated hazards
- [x] T006 [P] [US2] Write real-graph flood/closure scenarios in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/tests/test_scenarios.py` and run red (depends T002). (execution/source commit `dc2d263`).
- [x] T007 [US2] Implement preset overlay and hazard styling in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/render.py` (depends T006). (execution/source commit `7d99447`).
- [x] T008 [US2] Wire hazard depth/closure controls and alternative summaries in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/app.py` (depends T005, T007). (execution/source commit `7d99447`).

## US3 - reproduce evidence
- [x] T009 [P] [US3] Add startup HTTP 200 test in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/tests/test_smoke.py` (depends T002). (execution/source commit `dc2d263`).
- [x] T010 [US3] Add Dijkstra/A* comparison and JSON evidence in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/app.py` (depends T008). (execution/source commit `7d99447`).
- [x] T011 [US3] Implement actual CLI/browser capture in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py` (depends T009, T010). (execution/source commit `dcf4dae`).

## Verification and documentation
- [x] T012 [P] Document commands and simulation assumptions in `lab04/25125051_Lab04/01_source_code/route_demo_viewer/README.md` (depends T008). (execution/source commit `7d99447`).
- [x] T013 Run viewer tests and save `lab04/25125051_Lab04/03_development_report/evidence/viewer_tests.txt` (depends T003-T010). (execution/source commit `7d99447`).
- [x] T014 Rerun unchanged routing gate and preserve `lab04/25125051_Lab04/03_development_report/evidence/final_routing_gate.txt` (depends T013). (execution/source commit `dcabf06` measured FAIL in inherited scope audit).
- [x] T015 Capture scenarios and provenance in `lab04/25125051_Lab04/02_screenshots/SCREENSHOTS.md` (depends T011-T014). (execution/source commit `dcf4dae`).

## Dependencies and execution order
Setup precedes red tests. Render and scenario tests can be authored independently. Shared `render.py` and `app.py` changes are sequential. The MVP is US1, followed by hazard comparison and reproducible captures. Tests include metric formatting, fixture geometry, flood exclusion, SUV comparison, closure exclusion, invalid input and warm rendering. A real HTTP smoke test and blocked-external-network browser capture verify the normal entry point. No callable subagent tool is available in this session.

## Verification follow-up - 6 November 2026
SC-005/R2 passed after the authorized six-path scope reconciliation in `d686502` and full rerun recorded in `6cdca20`. T014 retains its original execution provenance above. The earlier log is preserved as `final_routing_gate_before_r2_fix.txt`, alongside the current successful `final_routing_gate.txt`.
