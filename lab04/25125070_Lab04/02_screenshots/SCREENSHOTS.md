# Genuine Screenshots from Real Command Execution

All screenshots are high-resolution (1800px) terminal captures freshly produced by executing genuine Python commands in the real host environment without mockups or synthetic fake proof.

## S01_cli_hazard_extraction.png

Scenario — Raw Vietnamese Report Extraction (M4)

Input: Nguyễn Hữu Cảnh ngập lút bánh xe đoạn The Manor, xe máy chết hàng loạt!

Output: Street Name     : Nguyễn Hữu Cảnh
Hazard Type     : FLOOD
Estimated Depth : 0.50 m
Severity        : CRITICAL
Confidence      : 0.95
Coordinates     : (10.79520, 106.72180)
Status: PENDING

Command
```bash
python lab04/25125070_Lab04/01_source_code/hazard_viewer/app.py --text "Nguyễn Hữu Cảnh ngập lút bánh xe đoạn The Manor, xe máy chết hàng loạt!"
```

Commit `5feecb357e1f5e6c1b3e628b540d7ecaf4892cf9`. Timestamp `2026-11-06T14:49:56.987870+00:00`. SHA-256 `8e418c538a78fcea7c554d672ff761c79a4b9d87edd7c358cb52977730f7a9f4`.

## S02_cli_spatial_snapping_alley.png

Scenario — Name-Guided Disambiguation (Alley vs Arterial Road)

Input: Query (10.79524, 106.72185) with street_name='Nguyễn Hữu Cảnh' adjacent to 'Hẻm 48 Nguyễn Hữu Cảnh'

Output: Matched Edge   : (1, 2, 0)
Street Name    : Nguyễn Hữu Cảnh
Distance       : 1.24 m
Confidence     : 1.0
Name Match Win : True
Result: Alley successfully penalized (-25m); Arterial road prioritized (+60m)!

Command
```bash
python -c "from smartroute.hazard_parser.spatial_matcher import SpatialHazardMatcher; ..."
```

Commit `5feecb357e1f5e6c1b3e628b540d7ecaf4892cf9`. Timestamp `2026-11-06T14:49:57.472258+00:00`. SHA-256 `e417d03060cae48be6476330526517571edeeadeb5df898cc12a567680f8a527`.

## S03_cli_consensus_quorum.png

Scenario — Spatio-temporal Consensus Verification

Input: Stream of 3 citizen reports: Report #1 (pending N<2), Report #2 (quorum reached within 50m / 5 min), Report #3 (pending)

Output: === SMARTROUTE HAZARD VIEWER DEMONSTRATION ===

--- [Report #1] ---
Raw Input: "Nguyễn Hữu Cảnh ngập lút bánh xe đoạn The Manor, xe máy chết hàng loạt!"
Street Name     : Nguyễn Hữu Cảnh
Hazard Type     : FLOOD
Estimated Depth : 0.50 m
Severity        : CRITICAL
Confidence      : 0.95
Coordinates     : (10.79520, 106.72180)
Consensus Status : PENDING (N < 2)

--- [Report #2] ---
Raw Input: "Đoạn NHC ngập sâu tầm 50 phân gần chung cư Manor, né gấp nhé anh em tài xế."
Street Name     : Nguyễn Hữu Cảnh
Hazard Type     : FLOOD
Estimated Depth : 0.25 m
Severity        : HIGH
Confidence      : 0.99
Coordinates     : (10.79520, 106.72180)
Consensus Status : VERIFIED & COMMITTED

--- [Report #3] ---
Raw Input: "Ung Văn Khiêm ngập nửa bánh xe, xe máy qua lại khó khăn."
Street Name     : Ung Văn Khiêm
Hazard Type     : FLOOD
Estimated Depth : 0.30 m
Severity        : HIGH
Confidence      : 0.95
Coordinates     : (10.80620, 106.71650)
Consensus Status : PENDING (N < 2)

=== CURRENT OVERLAY STATUS ===
Street / Edge                  | Type         | Depth (m)  | Severity   | Flags
--------------------------------------------------------------------------------
Nguyễn Hữu Cảnh                | FLOOD        | 0.25       | HIGH       | FLOOD

Command
```bash
python lab04/25125070_Lab04/01_source_code/hazard_viewer/app.py --demo
```

Commit `5feecb357e1f5e6c1b3e628b540d7ecaf4892cf9`. Timestamp `2026-11-06T14:49:58.349900+00:00`. SHA-256 `82b8eb682bf56085cea9477b2a5e8ed7a772ed00aa61d8e474e415bbdb04560f`.

## S04_cli_exponential_decay.png

Scenario — Physical Exponential Decay and Progressive Unlocking

Input: Peak flood depth H_peak = 0.55m at t0=10000s; queried at t = +0m, +15m, +30m, +60m, +90m

Output: === EXPONENTIAL FLOOD RECESSION EVALUATION ===
Formula: H(t) = H_peak * exp(-lambda * delta_t)
t = + 0 min: Depth = 0.550 m | Flags: CLOSED,FLOOD    | Closed: True
t = +15 min: Depth = 0.420 m | Flags: FLOOD           | Closed: False
t = +30 min: Depth = 0.321 m | Flags: FLOOD           | Closed: False
t = +60 min: Depth = 0.187 m | Flags: FLOOD           | Closed: False
t = +90 min: Depth = 0.109 m | Flags: FLOOD           | Closed: False

Command
```bash
python -c "from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay; ..."
```

Commit `5feecb357e1f5e6c1b3e628b540d7ecaf4892cf9`. Timestamp `2026-11-06T14:49:59.221515+00:00`. SHA-256 `dee8df60fd9313235d19a914f24a2f966d214cbdfc122a45e799089552ec9c75`.

## S05_cli_environmental_safety_hold.png

Scenario — Automated Environmental Safety Hold Trigger

Input: Phu An river stage telemetry: 1.65m (Warning Level 3) triggers Safety Hold; 1.35m releases hold

Output: Step 1: Normal condition -> Decay is active
  t = +30 min: Depth = 0.2330993009495959 m

Step 2: Phu An tide gauge reaches 1.65m (Warning Level 3 >= 1.60m)
  Safety Hold Active: True
  t = +30 min WITH Safety Hold: Depth = 0.4 m (Frozen at peak!)

Step 3: Tide recedes to 1.35m -> Safety Hold released
  Safety Hold Active: False
  t = +30 min AFTER release: Depth = 0.2330993009495959 m (Decay resumed)

Command
```bash
python -c "from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay; ..."
```

Commit `5feecb357e1f5e6c1b3e628b540d7ecaf4892cf9`. Timestamp `2026-11-06T14:49:59.877784+00:00`. SHA-256 `7ef383a5686bb02ef72236ae88ac3a3bd305ff988998f26c2e33aaf55d0ecb48`.

## S06_cli_memory_purge_eviction.png

Scenario — True Memory Eviction (Garbage Collection)

Input: Concurrent table with 3 hazards evaluated at t0+100s: 1 active, 1 dissipated (<0.05m), 1 expired (>TTL)

Output: Overlay entries before garbage collection : 3
Purged expired / dissipated edge hazards  : 2
Overlay entries retained in active memory : 1
Result: In-memory table size bounded; O(1) concurrent performance preserved!

Command
```bash
python -c "from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay; ..."
```

Commit `5feecb357e1f5e6c1b3e628b540d7ecaf4892cf9`. Timestamp `2026-11-06T14:50:00.455727+00:00`. SHA-256 `dc11f3e4e8ecf941906a3e73ec97a7345accd280ef1b6a32a1abc0ce03adc6da`.

## S07_cli_physics_flood_bootstrapping.png

Scenario — M5 Hydrological Ground Truth Bootstrapping

Input: M5 edge_depths.json snapshot with 3 edges: 0.48m (HIGH), 0.22m (MEDIUM), 0.02m (ignored below 0.05m threshold)

Output: PhysicsFloodLoader loaded 2 physical ground truth edges into overlay.
  Edge (1001, 1002, 0): Depth = 0.48 m | Severity = HIGH | Flags = {'FLOOD'}
  Edge (2001, 2002, 0): Depth = 0.22 m | Severity = MEDIUM | Flags = {'FLOOD'}
Result: Cold-start solved! Routing engine receives complete flood map before any citizen report.

Command
```bash
python -c "from smartroute.hazard_parser.delta_overlay import PhysicsFloodLoader; ..."
```

Commit `5feecb357e1f5e6c1b3e628b540d7ecaf4892cf9`. Timestamp `2026-11-06T14:50:00.968393+00:00`. SHA-256 `52714fdd231dc699b70599e5bf67a6c863c1bb3a284c7723865efbbc31f9603e`.

## S08_cli_all_tests_green.png

Scenario — Full Test Suite and Quality Gate Execution

Input: Complete suite: 52 feature unit/contract/integration tests + 5 viewer tests in genuine Python 3.14 environment

Output: ============================= test session starts =============================
platform win32 -- Python 3.14.4, pytest-9.2.0, pluggy-1.7.0 -- C:\Python314\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\lqngu\Documents\antigravity\vibrant-hopper\CS252-Group6
plugins: anyio-4.14.2
collecting ... collected 57 items

tests/hazard_parser/test_consensus_adapter.py::test_haversine_distance PASSED [  1%]
tests/hazard_parser/test_consensus_adapter.py::test_consensus_single_citizen_report_pending PASSED [  3%]
tests/hazard_parser/test_consensus_adapter.py::test_consensus_quorum_achieved_within_distance PASSED [  5%]
tests/hazard_parser/test_consensus_adapter.py::test_consensus_rejected_if_distance_exceeds_threshold PASSED [  7%]
tests/hazard_parser/test_consensus_adapter.py::test_official_bulletin_bypass PASSED [  8%]
tests/hazard_parser/test_consensus_adapter.py::test_consensus_bridge_end_to_end PASSED [ 10%]
tests/hazard_parser/test_delta_overlay.py::test_delta_overlay_registration_and_lookup PASSED [ 12%]
tests/hazard_parser/test_delta_overlay.py::test_exponential_decay PASSED [ 14%]
tests/hazard_parser/test_delta_overlay.py::test_dynamic_closure_unlocking_under_decay PASSED [ 15%]
tests/hazard_parser/test_delta_overlay.py::test_construction_retains_closure PASSED [ 17%]
tests/hazard_parser/test_delta_overlay.py::test_safety_hold_freezes_decay PASSED [ 19%]
tests/hazard_parser/test_delta_overlay.py::test_automated_environmental_triggers PASSED [ 21%]
tests/hazard_parser/test_delta_overlay.py::test_purge_stale_cleans_memory PASSED [ 22%]
tests/hazard_parser/test_delta_overlay.py::test_thread_safety PASSED     [ 24%]
tests/hazard_parser/test_delta_overlay.py::test_malformed_report_preserved_for_safety_failure PASSED [ 26%]
tests/hazard_parser/test_delta_overlay.py::test_staleness_detection_configurable PASSED [ 28%]
tests/hazard_parser/test_delta_overlay.py::test_suv_passable_at_exact_half_meter PASSED [ 29%]
tests/hazard_parser/test_delta_overlay.py::test_dict_overlay_compatibility_kwargs PASSED [ 31%]
tests/hazard_parser/test_delta_overlay.py::test_snapshot_overlay_creation_fifo PASSED [ 33%]
tests/hazard_parser/test_delta_overlay.py::test_datum_offset_depth_calculation PASSED [ 35%]
tests/hazard_parser/test_integration_bridges.py::test_smartroute_integrations_overlay_singleton PASSED [ 36%]
tests/hazard_parser/test_integration_bridges.py::test_hazard_overlay_protocol_compliance PASSED [ 38%]
tests/hazard_parser/test_integration_bridges.py::test_input_understanding_reexport PASSED [ 40%]
tests/hazard_parser/test_integration_bridges.py::test_smartroute_integrations_bridges PASSED [ 42%]
tests/hazard_parser/test_llm_extractor.py::test_flood_numeric_depth_cm PASSED [ 43%]
tests/hazard_parser/test_llm_extractor.py::test_flood_numeric_depth_meter PASSED [ 45%]
tests/hazard_parser/test_llm_extractor.py::test_idiomatic_depth_lut_banh PASSED [ 47%]
tests/hazard_parser/test_llm_extractor.py::test_idiomatic_depth_lut_bo PASSED [ 49%]
tests/hazard_parser/test_llm_extractor.py::test_pothole_detection PASSED [ 50%]
tests/hazard_parser/test_llm_extractor.py::test_construction_detection PASSED [ 52%]
tests/hazard_parser/test_llm_extractor.py::test_accident_detection PASSED [ 54%]
tests/hazard_parser/test_llm_extractor.py::test_empty_or_whitespace_input PASSED [ 56%]
tests/hazard_parser/test_llm_extractor.py::test_parse_batch PASSED       [ 57%]
tests/hazard_parser/test_llm_extractor.py::test_calculate_severity_helper PASSED [ 59%]
tests/hazard_parser/test_models.py::test_geo_point_value_object PASSED   [ 61%]
tests/hazard_parser/test_models.py::test_hazard_type_from_string PASSED  [ 63%]
tests/hazard_parser/test_models.py::test_severity_level_from_string PASSED [ 64%]
tests/hazard_parser/test_models.py::test_llm_extraction_result_pydantic_validator PASSED [ 66%]
tests/hazard_parser/test_models.py::test_parsed_hazard_report_serialization PASSED [ 68%]
tests/hazard_parser/test_models.py::test_hazard_state_properties PASSED  [ 70%]
tests/hazard_parser/test_physics_flood_loader.py::test_load_from_m5_snapshot_populates_overlay PASSED [ 71%]
tests/hazard_parser/test_physics_flood_loader.py::test_m5_load_coexists_with_community_patch PASSED [ 73%]
tests/hazard_parser/test_physics_flood_loader.py::test_missing_snapshot_file_raises_not_found PASSED [ 75%]
tests/hazard_parser/test_physics_flood_loader.py::test_unmapped_edges_gracefully_ignored PASSED [ 77%]
tests/hazard_parser/test_spatial_matcher.py::test_haversine_distance PASSED [ 78%]
tests/hazard_parser/test_spatial_matcher.py::test_point_to_segment_distance PASSED [ 80%]
tests/hazard_parser/test_spatial_matcher.py::test_find_nearest_edge_basic PASSED [ 82%]
tests/hazard_parser/test_spatial_matcher.py::test_name_guided_disambiguation_prefers_named_street_over_closer_alley PASSED [ 84%]
tests/hazard_parser/test_spatial_matcher.py::test_snap_report_and_inject_into_overlay PASSED [ 85%]
tests/hazard_parser/test_street_resolver.py::test_remove_accents PASSED  [ 87%]
tests/hazard_parser/test_street_resolver.py::test_resolver_canonical_names PASSED [ 89%]
tests/hazard_parser/test_street_resolver.py::test_resolver_coordinates_and_edges PASSED [ 91%]
lab04/25125070_Lab04/01_source_code/hazard_viewer/tests/test_viewer.py::test_format_report_summary PASSED [ 92%]
lab04/25125070_Lab04/01_source_code/hazard_viewer/tests/test_viewer.py::test_format_overlay_status_empty PASSED [ 94%]
lab04/25125070_Lab04/01_source_code/hazard_viewer/tests/test_viewer.py::test_format_overlay_status_populated PASSED [ 96%]
lab04/25125070_Lab04/01_source_code/hazard_viewer/tests/test_viewer.py::test_pipeline_consensus_flow PASSED [ 98%]
lab04/25125070_Lab04/01_source_code/hazard_viewer/tests/test_viewer.py::test_unrelated_reports_do_not_reach_quorum PASSED [100%]

============================== warnings summary ===============================
..\..\..\..\AppData\Roaming\Python\Python314\site-packages\anyio\pytest_plugin.py:14
  C:\Users\lqngu\AppData\Roaming\Python\Python314\site-packages\anyio\pytest_plugin.py:14: PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.
  The CallSpec2 alias will be removed in pytest 10.
  Update imports to use CallSpec instead.
  See https://docs.pytest.org/en/stable/deprecations.html#callspec2-renamed
    from _pytest.python import CallSpec2

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 57 passed, 1 warning in 0.57s ========================

Command
```bash
python -m pytest tests/hazard_parser lab04/25125070_Lab04/01_source_code/hazard_viewer/tests -v
```

Commit `5feecb357e1f5e6c1b3e628b540d7ecaf4892cf9`. Timestamp `2026-11-06T14:50:02.352316+00:00`. SHA-256 `c6be560694f7b3db48cf0bf6bf19859c1d34c670e2e15701f6bfd9a9e7bde39c`.
