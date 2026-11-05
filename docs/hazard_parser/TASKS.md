# Tasks Breakdown: LLM Hazard Parser & Delta Overlay

**Sprint Goal:** Complete, test, and document Module M4/M6 on branch `feat/llm-hazard-parser`.  
**Deadline:** Thursday 23:59 (ahead of benchmark integration).  

---

- [x] **Task 1: Spec & Design Artifacts (Lab04 Requirement)**
  - [x] 1.1 Draft `SPEC.md` with User Journeys, User Stories, and Use Case diagram.
  - [x] 1.2 Generate Mermaid Sequence Diagram and State Machine for hazard lifecycle.
  - [x] 1.3 Draft `PLAN.md` with C4 Component architecture and teammate boundaries.
  - [x] 1.4 Commit initial specification docs to git.

- [x] **Task 2: Core Domain Models & Schemas (`models.py`)**
  - [x] 2.1 Define Enums: `HazardType` (`FLOOD`, `POTHOLE`, `CONSTRUCTION`, `ACCIDENT`) and `SeverityLevel`.
  - [x] 2.2 Define `ParsedHazardReport` with coordinate snapping, `GeoPoint`, and `is_official_bulletin` flag.
  - [x] 2.3 Define `HazardState` matching Bảo's routing engine signature (`depth_m`, `flags`, `t_report`).
  - [x] 2.4 Define Pydantic schema for strict LLM JSON extraction validation.

- [x] **Task 3: Bình Thạnh Street Resolver (`street_resolver.py`)**
  - [x] 3.1 Build street database for Bình Thạnh pilot (name aliases, colloquial landmarks, bounding coords).
  - [x] 3.2 Implement regex & Levenshtein-based fuzzy matcher for street names.
  - [x] 3.3 Map street names to representative coordinates and OSM edge IDs.
  - [x] 3.4 Deduplicate `ResolvedLocation` construction helper.

- [x] **Task 4: Dual-Mode LLM Hazard Extractor (`llm_extractor.py`)**
  - [x] 4.1 Implement structured system prompt for LLM API extraction (Vietnamese news/social posts).
  - [x] 4.2 Implement multi-provider support: Gemini REST API + OpenAI Chat Completions endpoint.
  - [x] 4.3 Implement deterministic Vietnamese Rule-Based NLP extractor for 100% offline test reliability.
  - [x] 4.4 Handle colloquial height indicators (*"ngập nửa bánh xe"* $\to 0.30\text{ m}$, *"ngập tới đầu gối"* $\to 0.45\text{ m}$, *"lút bô"* $\to 0.35\text{ m}$).
  - [x] 4.5 Consolidate severity switch into shared `calculate_severity()` helper.

- [x] **Task 5: In-Memory Delta Overlay (`delta_overlay.py`)**
  - [x] 5.1 Implement thread-safe hash map with R/W locks for low contention.
  - [x] 5.2 Implement exponential decay $H(t) = H_{\text{peak}} \cdot e^{-\lambda(t - t_{\text{report}})}$ over 90–120 minutes.
  - [x] 5.3 Implement dynamic closure unlocking: drop `CLOSED` flag dynamically when flood recedes $< 0.50\text{ m}$.
  - [x] 5.4 Implement automated environmental triggers for Safety Hold: tide $\ge 1.60\text{ m}$ or rain $\ge 15\text{ mm/h}$.
  - [x] 5.5 Implement true memory garbage collection via `purge_stale(now)` while keeping `.get()` projection-safe.
  - [x] 5.6 Comply with `HazardOverlay` protocol: `.get(edge, t)` and `.is_stale(now)`.

- [x] **Task 6: Teammate Consensus & Integration Bridges**
  - [x] 6.1 Create `consensus_adapter.py` providing the `ParsedHazardReport` buffer for Duy's P7 filter.
  - [x] 6.2 Enforce physical GPS distance check $\le 50\text{ m}$ in consensus quorum even on matching street names.
  - [x] 6.3 Require official bulletin flag for single-report bypass (citizen reports strictly require $N \ge 2$).
  - [x] 6.4 Create `smartroute_integrations/overlay.py` exposing `overlay` object for Bảo's A*/Dijkstra router.
  - [x] 6.5 Create `src/input_understanding/hazard_parser.py` satisfying template structure.

- [x] **Task 7: Test Suite & Quality Verification**
  - [x] 7.1 Unit tests for street resolver (`test_street_resolver.py`).
  - [x] 7.2 Unit tests for LLM parser on realistic Vietnamese reports (`test_llm_extractor.py`).
  - [x] 7.3 Unit tests for Delta Overlay, decay, safety hold, automated triggers, and memory purge (`test_delta_overlay.py`).
  - [x] 7.4 End-to-end integration tests with Duy's consensus buffer and Bảo's router (`test_consensus_adapter.py`, `test_integration_bridges.py`).
  - [x] 7.5 Run test suite via `pytest` and verify 100% passes (36/36 passed).

- [x] **Task 8: Interactive Terminal Demo & Evidence Capture**
  - [x] 8.1 Build rich CLI demo (`demo.py`) showing raw text parsing, consensus verification, progressive road re-opening, and environmental triggers.
  - [x] 8.2 Run demo and verify clean 6-phase terminal output.
  - [x] 8.3 Write Lab 04 Development Report (`REPORT.md`).

- [x] **Task 9: Code Review Audit & Two-Axis Refinements**
  - [x] 9.1 Address all 9 Standards findings (PEP 8, docstrings, type annotations, Fowler smell deduplication).
  - [x] 9.2 Address all 9 Spec findings (progressive road re-opening, spatial clustering distance, environmental triggers, purge).
  - [x] 9.3 Maintain clean bare-prefix git commits adhering to `Team_Contract.md`.
