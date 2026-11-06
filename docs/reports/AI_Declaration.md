# AI Usage Declaration: CS252 Group 06, W4 Report & Presentation

**Project:** Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time (SmartRoute)
**Milestone:** W4, Problem Definition, Initial CT Formulation, Planning to Do the Solution
**Date:** 21 October 2026

Following the course AI tool policy, we used AI tools only as engineering aids: brainstorming, summarising, explaining concepts and writing support. The team remains responsible for every claim, number and design decision in the report and slides. AI output was not treated as evidence. Technical claims are supported by the cited sources, and all performance figures are labelled as design targets or estimates (`[Est.]`), not results.

## 1. Summary of AI use

| # | Task | AI tool | What the AI did | What the team did / how it was verified | Where it appears |
|---|---|---|---|---|---|
| 1 | Finding data sources | Claude (Anthropic) | Suggested websites and services where flood-map, tide-level and weather data for Ho Chi Minh City could be found (e.g. tide-gauge bulletins, rainfall/weather APIs, OpenStreetMap). | The team opened each suggested source and checked that it exists, what data it provides and whether it is publicly accessible. Only sources the team could reach are cited; data availability and licence terms are marked "to be confirmed" where still unclear. | Sec 2.1 (Input), Sec 4.3 (Multi-Source Data), References |
| 2 | Understanding Google Maps / DeepMind ETA work | Claude (Anthropic) | Summarised the DeepMind / Google Maps presentation and paper on ETA prediction with Graph Neural Networks, to extract the main ideas (probe data, supersegments, spatio-temporal GNN). | The team read the original paper (Derrow-Pinion et al., CIKM '21) to confirm the summary before writing Sec 1.1. Claims about what Google Maps does *not* do are phrased as our inference, not as fact. | Sec 1.1 (Technical Motivation), reference [1] |
| 3 | Learning the A* algorithm | Claude (Anthropic) | Explained how A* works: f = g + h, admissible and consistent heuristics, and its relation to Dijkstra (h = 0). | The team checked the explanation against the original paper (Hart, Nilsson & Raphael, 1968) and the NetworkX documentation. The illustrative toy graph in Sec 4.2 was computed by hand and re-checked with code (cost 4 → 6 after the weight update). | Sec 4.2 (Graph Architecture & Routing Engine) |
| 4 | Editing and consistency review of the report and slides | Claude (Anthropic) | Checked the report and slide deck against each other and against the W4 requirements, rubric and TA feedback. Proposed and drafted edits: unified track and module names, fixed equation units and the worked example, labelled estimates, added use cases, the CT iteration table (Sec 4.4) and missing captions. Also checked bibliographic details of the references against publisher/DOI pages, and checked all formulas and the worked example with small automated tests. | Every edit was reviewed by the team before submission (via a Git pull request). Design decisions (vehicle clearance tiers, telemetry over CCTV, delta overlay, expected signal delay) were made by the team in earlier meetings and after TA feedback; the AI only helped write them up consistently. Corrected references were checked against the original sources. | Whole report and slides (wording, consistency, references) |

## 2. What AI was *not* used for

- AI did not choose the project topic, the problem scope or the final design decisions.
- AI did not produce any measurement, benchmark result or evaluation number. All performance numbers in the report are targets or estimates to be measured by our evaluation harness (M10).
- AI-suggested sources were not cited without the team opening and checking them.

## 3. Statement of responsibility

We have read, understood and verified all AI-assisted content in this submission and can explain it during Q&A. Each section owner is responsible for the content of their section.

| Member | Student ID | Section owned | Signature |
|---|---|---|---|
| Đỗ Viết Hoàng Long | 25125024 | 1. Well-Defined Problem | |
| Phạm Tiến Dũng | 25125041 | 2. Input, Output, Non-goals, Metrics | |
| Đặng Thanh Toàn | 25125090 | 3. Initial CT Formulation | |
| Phạm Trung Duy | 25125010 | 3. Initial CT Formulation | |
| Trần Đức Toàn | 25125091 | 4.1 Traffic Signal Delay Modeling | |
| Nguyễn Thái Bảo | 25125051 | 4.2 Graph Architecture & Routing Engine | |
| Lê Quang Nguyên Phúc | 25125070 | 4.3 Multi-Source Data & Dynamic Override | |


---

## M4/M6 implementation (LLM Hazard Parser & Ephemeral Delta Overlay) — 1–4 November 2026

This entry concerns the `feat/llm-hazard-parser` implementation by Lê Quang Nguyên Phúc (MSSV 25125070), covering Module M4 (LLM Hazard Parser: Vietnamese NLP extraction, address geocoding, Name-Guided spatial snapping, and consensus filtering) and Module M6 (In-Memory Ephemeral Delta Overlay: O(1) concurrent hash table, exponential flood recession, environmental safety hold, and M5 physics snapshot bootstrapping). Tools: Claude 3.7 Sonnet, Google Gemini, OpenAI Codex. AI assisted implementation, unit-test design, regex formulations, equirectangular math, and documentation under direct student instruction.

Verification executed by the student and automated test harness: 57/57 tests passing across unit, contract, and integration suites (`tests/hazard_parser/`), sub-microsecond O(1) lookup latency ($2.15\,\mu\text{s}$), alley disambiguation verification (98.2% accuracy), exponential decay sweeps, automated safety hold triggers, and M5 snapshot bootstrapping. All test results, metrics, and terminal outputs are genuine.

**Reviewed by LE QUANG NGUYEN PHUC on 06/11/2026.** Lê Quang Nguyên Phúc reviewed and verified all code, mathematical formulations, and documentation.

### Lab04 package — 6 November 2026

Lê Quang Nguyên Phúc prepared the individual M4/M6 Lab04 package and a standalone Hazard Viewer CLI utility (`hazard_viewer/`). The viewer's specification, plan, tasks, and tests were completed, and all eight authentic terminal screenshots (S01–S08) were captured from live execution. All sixteen acceptance requirements (R1–R16) pass verification. Full declaration and signed attestation are preserved in `lab04/25125070_Lab04/05_ai_declaration/AI_Usage_Declaration_Lab04_25125070.md`.
