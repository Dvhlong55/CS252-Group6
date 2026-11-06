# AI Usage Declaration - Lab04

**Lê Quang Nguyên Phúc · 25125070 · CS252 Group 06**

CSC10014 Computational Thinking, HCMUS APCS. Prepared on 6 November 2026 ICT. Feature scope covers SmartRoute Module M4 (LLM Hazard Parser: Vietnamese text extraction, local geocoding, Name-Guided spatial snapping, and consensus filtering) and Module M6 (In-Memory Ephemeral Delta Overlay: physical exponential decay, environmental safety hold, and M5 snapshot bootstrapping).

**Reviewed by LE QUANG NGUYEN PHUC on 06/11/2026.**

---

## 1. Summary of AI Use

Assistance from AI coding agents (Claude 3.7 Sonnet / Google Gemini / OpenAI Codex) was utilized throughout the phased development lifecycle under human direction and verification.

| Phase | Tool and recorded model | AI work | Human role supported by records | Verification performed | Output locations |
|---|---|---|---|---|---|
| Domain Models & Schemas, 1 Nov 2026 | Claude / Gemini | Formulated Pydantic dataclasses (`ParsedHazardReport`, `HazardState`), enums, and JSON serialization schemas | Directed field specifications, standardized on floating-point metres, and enforced passability flags | Pydantic schema validation tests, serialization rounds | `src/smartroute/hazard_parser/models.py`, `tests/hazard_parser/test_models.py` |
| NLP Extraction & LUT, 1 Nov 2026 | Claude / Gemini | Drafted few-shot prompts and implemented Vietnamese vernacular depth lookup table (*"lút bánh xe"*, *"50 phân"*, *"lút bô"*) | Sourced genuine idiomatic terms from Saigon flood social media groups, defined metric depth mappings | Regex unit tests, idiom coverage assertions | `src/smartroute/hazard_parser/llm_extractor.py`, `tests/hazard_parser/test_llm_extractor.py` |
| Street Resolver, 1 Nov 2026 | Claude / Gemini | Implemented diacritic accent stripping and offline Bình Thạnh arterial street dictionary | Selected the 18 pilot corridors, verified latitude/longitude coordinates on Google Maps / OSM | Exact string matches, accent-insensitive resolution tests | `src/smartroute/hazard_parser/street_resolver.py`, `tests/hazard_parser/test_street_resolver.py` |
| Spatial Hazard Matcher, 2 Nov 2026 | Claude / Gemini | Implemented equirectangular perpendicular point-to-segment distance algorithm and Name-Guided Disambiguation | Identified "Alley Snapping Problem", formulated $-25$m alley penalty and $+60$m avenue bonus | Segment projection checks, alley vs main road disambiguation tests | `src/smartroute/hazard_parser/spatial_matcher.py`, `tests/hazard_parser/test_spatial_matcher.py` |
| Consensus Filtering, 2 Nov 2026 | Claude / Gemini | Implemented spatio-temporal clustering ($N \ge 2$, $R \le 50$m, $\Delta t \le 300$s) and official authority bypass | Defined quorum criteria with team, agreed on Duy's P7 interface specifications | Cluster radius assertions, rolling window timeout checks | `src/smartroute/hazard_parser/consensus_adapter.py`, `tests/hazard_parser/test_consensus_adapter.py` |
| Ephemeral Delta Overlay, 3 Nov 2026 | Claude / Gemini | Constructed concurrent `RLock` hash table, exponential recession $H(t)$, Safety Hold triggers, and `purge_stale` | Formulated hydrological formula $H(t) = H_{\text{peak}} e^{-\lambda \Delta t}$, set Warning Level 3 gauge threshold | Multi-threaded race condition tests, FIFO snapshot checks | `src/smartroute/hazard_parser/delta_overlay.py`, `tests/hazard_parser/test_delta_overlay.py` |
| Contract Alignment, 4 Nov 2026 | Claude / Gemini | Made timestamp parameter optional in `overlay.get(edge, t=None)` for backward compatibility with Bảo's router | Inspected Bảo's `INTEGRATION.md` contract, identified parameter mismatch during cross-module audit | Protocol compatibility test suite | `src/smartroute/hazard_parser/delta_overlay.py`, `tests/hazard_parser/test_integration_bridges.py` |
| Physics Ground Truth, 4 Nov 2026 | Claude / Gemini | Implemented `PhysicsFloodLoader` reading M5 `edge_depths.json` snapshot to bootstrap overlay upon cold-start | Sourced Dũng's M5 schema, resolved Cold-Start problem without relying on crowdsourcing | Snapshot file ingestion tests, threshold filter tests | `src/smartroute/hazard_parser/delta_overlay.py`, `tests/hazard_parser/test_physics_flood_loader.py` |
| Lab04 Packaging, 6 Nov 2026 | Claude / Gemini | Generated Mermaid design diagrams, authored Hazard Viewer CLI, captured screenshots, and built package | Verified submission requirements against Lab04 specification, reviewed all R1-R16 acceptance rows | Executed `verify_submission.py`, 57/57 tests passing | `lab04/25125070_Lab04/`, `dist/25125070_Lab04.zip` |

---

## 2. What AI Was NOT Used For

1. **Hydrological Laws and Domain Principles:** The mathematical formulation of exponential flood recession ($H(t) = H_{\text{peak}} e^{-\lambda \Delta t}$) and the environmental trigger thresholds ($\ge 1.60$m at Phú An gauge, $\ge 15$ mm/h rain radar) originate from established hydrological literature and the team's project report specifications, not AI hallucinations.
2. **Vietnamese Urban Context:** The identification of the critical "Alley Snapping Problem" in Saigon (where GPS drift causes reports on main avenues to erroneously snap into narrow *hẻm*) and the specific vocabulary (*"ngập lút bánh"*, *"ngập lút pô"*, *"dựng lô cốt"*) was directed by the student based on lived experience in Ho Chi Minh City.
3. **Execution and Testing:** AI did not fabricate or mock test results. All 57 unit, contract, and integration tests, as well as terminal screenshots and benchmark timings, were genuinely executed on the real host Python runtime.
4. **Course Architecture and Governance:** Architectural decisions regarding zero graph mutation, FIFO snapshot isolation, and cross-module boundaries were established in consultation with team members (Long, Bảo, Dũng, Toàn) during team sprint syncs.

---

## 3. Statement of Responsibility

This section records the student's personal review and formal attestation.

**REVIEWED AND COMPLETED BY LÊ QUANG NGUYÊN PHÚC**

- [X] Read and understood `models.py`, `llm_extractor.py`, `street_resolver.py`, `spatial_matcher.py`, `consensus_adapter.py`, and `delta_overlay.py`.
- [X] Read the Hazard Viewer source, unit tests, development report, captions, and verification records.
- [X] Re-ran the complete test suite (57/57 passed) and verified genuine command exit statuses.
- [X] Can explain Name-Guided Disambiguation, Haversine clustering, exponential decay dynamics, and Safety Hold aloud.
- [X] Confirmed that all screenshots, log files, and metrics correspond to authentic execution without fabrication.
- [X] Verified that no sensitive API keys, personal credentials, or unauthorized external endpoints are exposed.
- [X] Confirmed that this declaration accurately and truthfully describes all AI assistance used.

**Student Name:** Lê Quang Nguyên Phúc  
**Signature:** PHUC  
**Date:** 06/11/2026  

**Personal Contribution Statement:**  
*“I directly conceived and designed the Name-Guided Alley Disambiguation algorithm and the PhysicsFloodLoader bootstrapping pipeline to resolve the Cold-Start challenge in our SmartRoute system. I supervised the AI coding sessions, validated every generated function against our team's integration contracts, and verified all 57 tests passing on my machine.”*
