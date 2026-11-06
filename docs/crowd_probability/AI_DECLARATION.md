# AI Usage Declaration

> **Course:** CS252 - Computational Thinking | VNU-HCM University of Science  
> **Feature:** Vehicle Clearance Profiler & P7 Crowd Consensus Noise Filter  
> **Student:** Phạm Trung Duy (`25125010`)  
> **Branch:** `feat/crowd-probability`  

---

## 1. Declaration Summary

In accordance with the academic integrity policy of the Faculty of Information Technology, VNU-HCM University of Science, this document declares the extent and purpose of AI assistance utilized during the development of this feature.

| Item | Details |
| :--- | :--- |
| **AI Tool Used** | Google Antigravity (Gemini 2.5 Flash / Pro) |
| **Development Phases Assisted** | Architecture drafting, vehicle catalog compilation, test case authoring, documentation styling |
| **Human Validation** | 100% of generated code, algorithms, and vehicle clearance metrics were reviewed, verified against mathematical specifications, and executed locally |

---

## 2. Specific Contributions

| Phase | AI Role | Human Validation & Author Decision |
| :--- | :--- | :--- |
| **Catalog Compilation** | Aggregated manufacturer ground clearances and exhaust/air-intake estimates for 138 vehicle models in Vietnam | Inspected and adjusted flood thresholds according to project report design tiers (0.20m, 0.25m, 0.30m, 0.50m) |
| **Consensus Algorithm** | Drafted initial Haversine and joint probability equations | Enforced strict distance threshold prioritization over street names to avoid spurious matches across long streets |
| **Integration Bridge** | Scaffolded bridge module `smartroute_integrations.clearance` | Verified adherence to teammates' contracts (`adapters.py` and `consensus_adapter.py`) |
| **Unit Testing** | Generated parameterized test cases for spatial and temporal edge cases | Verified test assertions against project requirements and edge case boundaries |
