# Architectural & Implementation Plan: LLM Hazard Parser & Delta Overlay

**Author:** Lê Quang Nguyên Phúc (MSSV: 25125070)  
**Role:** Module M4 & M6 Lead Developer  

---

## 1. C4 Component Architecture

The module lives under `src/smartroute/hazard_parser` with compatibility bridges exposed for teammate integration:

```mermaid
classDiagram
    class RawTextReport {
        +str text
        +float timestamp
        +str source
    }

    class LLMHazardParser {
        +parse(text: str, timestamp: float) ParsedHazardReport
        +parse_batch(reports: list) list~ParsedHazardReport~
        -_extract_with_llm(text: str) dict
        -_extract_fallback_nlp(text: str) dict
    }

    class StreetResolver {
        +dict BINH_THANH_STREETS
        +resolve(query_text: str) ResolvedLocation
        +map_to_osm_edges(street_name: str) list~tuple~
    }

    class ParsedHazardReport {
        +str report_id
        +str street_name
        +str hazard_type
        +float depth_m
        +str severity
        +tuple coordinates
        +float timestamp
        +bool verified
    }

    class ConsensusBridge {
        +register_incoming(report: ParsedHazardReport)
        +evaluate_consensus(window_s, distance_m) list
        +is_verified(report: ParsedHazardReport) bool
    }

    class InMemoryDeltaOverlay {
        -dict _edge_hazards
        -dict _street_hazards
        -Lock _lock
        +register_hazard(hazard: ParsedHazardReport, ttl_s: float)
        +get(edge: tuple, t: float) HazardState
        +get_by_street(street: str, t: float) HazardState
        +apply_decay(now: float)
        +set_safety_hold(active: bool)
        +is_stale(now: float) bool
        +to_dict() dict
    }

    class HazardState {
        +float depth_m
        +frozenset flags
        +float t_report
    }

    RawTextReport --> LLMHazardParser : input
    LLMHazardParser --> StreetResolver : normalizes
    LLMHazardParser --> ParsedHazardReport : produces
    ParsedHazardReport --> ConsensusBridge : forwards to Duy
    ConsensusBridge --> InMemoryDeltaOverlay : commits when N>=2
    InMemoryDeltaOverlay --> HazardState : serves to Bảo/Long
```

---

## 2. Package Organization

```
src/
├── smartroute/
│   └── hazard_parser/
│       ├── __init__.py           # Clean package exports
│       ├── models.py             # Domain models, Enums, Pydantic & Dataclass contracts
│       ├── street_resolver.py    # Bình Thạnh pilot street resolver & alias dictionary
│       ├── llm_extractor.py      # LLM parser (API + deterministic rule-based fallback)
│       ├── delta_overlay.py      # In-memory ephemeral hash map with decay & safety hold
│       ├── consensus_adapter.py  # Bridge contract with Trung Duy's P7 module
│       └── demo.py               # Interactive CLI / Live demo runner for evaluations
├── input_understanding/
│   └── hazard_parser.py          # Root template adapter
smartroute_integrations/
└── overlay.py                    # Bridge adapter required by Bảo's routing engine
tests/
└── hazard_parser/
    ├── __init__.py
    ├── test_llm_extractor.py     # Unit tests for text parsing across Vietnamese news/reports
    ├── test_street_resolver.py   # Unit tests for Bình Thạnh street normalization
    ├── test_delta_overlay.py     # Unit tests for hash map, decay curve, safety hold, TTL
    ├── test_integration_duy.py   # Test intermediate object contract with Duy's consensus
    └── test_bridge_bao.py        # Test HazardOverlay protocol compliance with Bảo's search
```

---

## 3. Implementation Phases

- **Phase 1: Domain Models & Contract Definition (`models.py`)**  
  Implement strict frozen dataclasses and Pydantic models for `ParsedHazardReport`, `HazardState`, `HazardType`, and `SeverityLevel`.
- **Phase 2: Street Name Normalizer for Bình Thạnh (`street_resolver.py`)**  
  Build high-precision normalization for iconic Bình Thạnh flooding corridors: Nguyễn Hữu Cảnh, Xô Viết Nghệ Tĩnh, Đinh Bộ Lĩnh, Ung Văn Khiêm, Bạch Đằng, Điện Biên Phủ, Nơ Trang Long, D2/Nguyễn Gia Trí.
- **Phase 3: Resilient LLM Extractor (`llm_extractor.py`)**  
  Build dual-mode parser: structured JSON prompting for LLM APIs (Gemini / OpenAI / LiteLLM) + regex/rule-based NLP parser covering Vietnamese colloquial depth idioms (*"ngập nửa bánh xe"*, *"lút bô"*, *"ngập sâu 35cm"*).
- **Phase 4: In-Memory Delta Overlay (`delta_overlay.py`)**  
  Implement concurrent dictionary storage, exponential decay, Safety Hold state toggle, and edge lookup method adhering to `HazardOverlay` Protocol.
- **Phase 5: Consensus Bridge & Teammate Integration (`consensus_adapter.py` & `smartroute_integrations/overlay.py`)**  
  Expose seamless bridges so both Duy's consensus module and Bảo's routing engine run without configuration overhead.
- **Phase 6: Verification & Test Suite (`tests/hazard_parser/`)**  
  Achieve $\ge 90\%$ test coverage with adversarial, edge-case, and concurrency tests.
- **Phase 7: Interactive CLI & Live Demo (`demo.py`)**  
  Provide rich, colorful terminal demonstration displaying parsed cards, decay curves, and edge lookups.
