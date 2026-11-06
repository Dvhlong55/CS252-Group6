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

## M2/M8 implementation — 1 November 2026

This entry concerns the new `feat/osm-routing` implementation, not the earlier W4
report review statements above. Tool: OpenAI Codex. Prompt: the user's SmartRoute
M2/M8 specification (graph acquisition, deterministic search, tests, benchmark,
report, defense notes and delivery). AI assisted implementation, acceptance-test
design, documentation, synthetic benchmark design and review. The LLM is not part
of runtime route calculation or hazard-cost computation.

Verification executed by the agent: red-before-green acceptance tests, NetworkX
oracle properties, exact formula/boundary tests, offline real-OSM fixture checks,
independent route verification, golden regression, seeded hazard sweeps, Ruff,
mypy, measured performance/RSS and reproducible simulated benchmark evidence.
Evidence and conventional commit history are in `docs/routing/PROGRESS.md` and
`docs/routing/evidence/`. Synthetic results are explicitly labelled and are not
represented as real road-trip measurements. Automated checks are not evidence of
human comprehension or peer approval.

**Human review pending:** Nguyễn Thái Bảo must read the implementation, reproduce
its checks, and confirm that he can explain it before presenting it as reviewed
coursework. The agent cannot truthfully sign this attestation on his behalf.
The Vietnamese defense notes are preparation material, not a completed review.

### FABDEM elevation extension — 3 November 2026

Codex located the official Bristol FABDEM V1-2 source, acquired the N10E106
tile, implemented and tested along-edge raster minima, and exported enriched
graphs and the M5 RoadInput contract. The elevations are derived from the
downloaded raster, not generated by a language model. Source checksums,
licenses, limitations and reproduction instructions are in
[ELEVATION.md](../routing/ELEVATION.md). Automated checks do not establish
local vertical accuracy, a gauge-datum transformation or field safety.
**Human review pending** remains applicable to this extension.

### Lab04 package — 2026-11-06

OpenAI Codex prepared Nguyễn Thái Bảo's individual M2/M8 Lab04 package and a
separate read-only Route Demo Viewer. The viewer's specification, plan and tasks
were committed before implementation. Earlier M2/M8 artifacts were reconstructed
retrospectively and labelled accordingly. The supplied request declares Claude
(Anthropic) assistance in drafting/refining the phased prompts and this Lab04
request. Exact historical model versions were not recorded.

The agent ran the existing routing checks and viewer tests, captured actual CLI
and browser output, rendered Mermaid diagrams and PDFs, and exported history.
The unchanged strict gate passed its executable checks but retained an inherited
historical-scope failure, documented in the package's BLOCKERS.md. Simulation
labels and unmet KPI targets remain explicit. No LLM is used in route computation
or cost evaluation. **Human review pending**. Bảo's review checklist, signature
and date remain blank in
`lab04/25125051_Lab04/05_ai_declaration/AI_Usage_Declaration_Lab04_25125051.md`.

### Lab04 R2 reconciliation — 6 November 2026

OpenAI Codex executed the user-authorized follow-up, verified the six path
histories and added those exact exceptions to the historical routing scope
allow-list in `d686502`. The gate retained its original executable checks and
thresholds. Two scope regressions were added, the full gate exited 0 and the
viewer suite passed. The package now records the resolution and retains the
earlier output. **Human review pending**. Bảo's contribution confirmations,
review checklist, signature and date await his own completion.

[Fix commit](https://github.com/Dvhlong55/CS252-Group6/commit/d6865027517ed8e10030ff17643da1b7879e37bf)
