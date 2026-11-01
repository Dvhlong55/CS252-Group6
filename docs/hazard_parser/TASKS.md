# Tasks Breakdown: LLM Hazard Parser & Delta Overlay

**Sprint Goal:** Complete, test, and document Module M4/M6 on branch `feat/llm-hazard-parser`.  
**Deadline:** Thursday 23:59 (ahead of benchmark integration).  

---

- [x] **Task 1: Spec & Design Artifacts (Lab04 Requirement)**
  - [x] 1.1 Draft `SPEC.md` with User Journeys, User Stories, and Use Case diagram.
  - [x] 1.2 Generate Mermaid Sequence Diagram and State Machine for hazard lifecycle.
  - [x] 1.3 Draft `PLAN.md` with C4 Component architecture and teammate boundaries.
  - [x] 1.4 Commit initial specification docs to git.

- [ ] **Task 2: Core Domain Models & Schemas (`models.py`)**
  - [ ] 2.1 Define Enums: `HazardType` (`FLOOD`, `POTHOLE`, `CONSTRUCTION`, `ACCIDENT`) and `SeverityLevel`.
  - [ ] 2.2 Define `ParsedHazardReport` with coordinate snapping and verification flags.
  - [ ] 2.3 Define `HazardState` matching Bảo's routing engine signature (`depth_m`, `flags`, `t_report`).
  - [ ] 2.4 Define Pydantic schema for strict LLM JSON extraction validation.

- [ ] **Task 3: Bình Thạnh Street Resolver (`street_resolver.py`)**
  - [ ] 3.1 Build street database for Bình Thạnh pilot (name aliases, colloquial landmarks, bounding coords).
  - [ ] 3.2 Implement regex & Levenshtein-based fuzzy matcher for street names.
  - [ ] 3.3 Map street names to representative coordinates and OSM edge IDs.

- [ ] **Task 4: Dual-Mode LLM Hazard Extractor (`llm_extractor.py`)**
  - [ ] 4.1 Implement structured system prompt for LLM API extraction (Vietnamese news/social posts).
  - [ ] 4.2 Implement deterministic Vietnamese Rule-Based NLP extractor for 100% offline test reliability.
  - [ ] 4.3 Handle colloquial height indicators (*"ngập nửa bánh xe"* $\to 0.30\text{ m}$, *"ngập tới đầu gối"* $\to 0.45\text{ m}$, *"lút bô"* $\to 0.35\text{ m}$).
  - [ ] 4.4 Add fallback resilience: if API key is missing or fails, seamlessly engage rule-based parser.

- [ ] **Task 5: In-Memory Delta Overlay (`delta_overlay.py`)**
  - [ ] 5.1 Implement thread-safe hash map with R/W locks for low contention.
  - [ ] 5.2 Implement exponential decay $H(t) = H_{\text{peak}} \cdot e^{-\lambda(t - t_{\text{report}})}$ over 90–120 minutes.
  - [ ] 5.3 Implement Safety Hold rule ($\lambda = 0$ when tide $\ge 1.60\text{ m}$ or rain $> 15\text{ mm/h}$).
  - [ ] 5.4 Implement self-cleaning TTL eviction for entries below 5 cm or expired time.
  - [ ] 5.5 Comply with `HazardOverlay` protocol: `.get(edge, t)` and `.is_stale(now)`.

- [ ] **Task 6: Teammate Consensus & Integration Bridges**
  - [ ] 6.1 Create `consensus_adapter.py` providing the `ParsedHazardReport` buffer for Duy's P7 filter.
  - [ ] 6.2 Create `smartroute_integrations/overlay.py` exposing `overlay` object for Bảo's A*/Dijkstra router.
  - [ ] 6.3 Create `src/input_understanding/hazard_parser.py` satisfying template structure.

- [ ] **Task 7: Test Suite & Quality Verification**
  - [ ] 7.1 Unit tests for street resolver (`test_street_resolver.py`).
  - [ ] 7.2 Unit tests for LLM parser on realistic Vietnamese reports (`test_llm_extractor.py`).
  - [ ] 7.3 Unit tests for Delta Overlay, decay, safety hold, and TTL (`test_delta_overlay.py`).
  - [ ] 7.4 End-to-end integration tests with Duy's consensus buffer and Bảo's router (`test_integration_duy.py`, `test_bridge_bao.py`).
  - [ ] 7.5 Run test suite via `pytest` and verify 100% passes.

- [ ] **Task 8: Interactive Terminal Demo & Evidence Capture**
  - [ ] 8.1 Build rich CLI demo (`demo.py`) showing raw text parsing, consensus verification, and decay progression.
  - [ ] 8.2 Run demo and save terminal outputs/screenshots for Lab 4 submission.
  - [ ] 8.3 Write Lab 04 Development Report (`REPORT.md`).
