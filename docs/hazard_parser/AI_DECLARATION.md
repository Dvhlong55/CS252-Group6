# AI Usage Declaration (Lab 04: From Spec to Code - Phased Vibe-Coding)

**Course:** CS252 – Computational Thinking  
**Student:** Lê Quang Nguyên Phúc (MSSV: 25125070)  
**Team:** Group 06  
**Feature Branch:** `feat/llm-hazard-parser`  

---

## 1. AI Tooling Details
* **AI Coding Assistant:** Antigravity (Powered by Google Gemini 1.5 Pro / Advanced Agentic Coding Engine).
* **Scope of Usage:**
  - Facilitating Spec Kit structuring (`SPEC.md`, `PLAN.md`, `TASKS.md`).
  - Refining regex patterns and colloquial Vietnamese depth idiomatic rules.
  - Generating comprehensive unit test cases and boundary scenarios (concurrency, exponential decay thresholds).
  - Verifying protocol compatibility with teammate modules (`smartroute_integrations.overlay`).

---

## 2. Prompts & Interaction Summary

| Phase | Prompt Theme / Objective | Outcome & Verification |
|---|---|---|
| **Phase 1: Spec** | Structured requirements breakdown based on group decomposition (M4/M6, Layer 3). | Formulated C4 Component Diagram, Sequence Diagram, and State Machine. |
| **Phase 2: Contract** | Defining intermediate object schema with Trung Duy (`ParsedHazardReport`). | Standardized dataclass with Pydantic validation for LLM output. |
| **Phase 3: Core Code** | Implement resilient LLM parser with deterministic offline NLP and thread-safe hash map. | Implemented `llm_extractor.py`, `delta_overlay.py`, and `street_resolver.py`. |
| **Phase 4: Bug Squashing** | Diagnosing object truthiness bug in `ConsensusBridge` when `len(overlay) == 0`. | Replaced `overlay or InMemoryDeltaOverlay()` with `overlay if overlay is not None else ...`. |
| **Phase 5: Automated Testing** | Author comprehensive Pytest test suite covering all edge cases. | Produced 27 test cases with 100% pass rate in 0.40s. |
| **Phase 6: Two-Axis Review** | Perform two-axis review (Standards & Spec) auditing 18 findings across codebase. | Identified 9 Standards smells and 9 Spec discrepancies. |
| **Phase 7: Plan & Refactoring** | Ground design in 100% full report reading; fix closure unlocking, GPS distance, triggers, and memory purge. | Expanded test suite to 36/36 tests passed in 0.27s; resolved all 18 review findings. |

---

## 3. Student Ownership & Integrity
All architectural decisions, protocol boundaries, mathematical decay formulas ($H(t) = H_{\text{peak}} \cdot e^{-\lambda \Delta t}$), and integration logic were reviewed, verified, and debugged to adhere strictly to the project specification and course guidelines.
