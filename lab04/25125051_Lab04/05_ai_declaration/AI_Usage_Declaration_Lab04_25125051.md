# AI Usage Declaration - Lab04

**Nguyễn Thái Bảo · 25125051 · CS252 Group 06**

CSC10014 Computational Thinking, HCMUS APCS. Prepared on 6 November 2026 ICT. Feature scope covers SmartRoute M2 Graph Architecture, M8 Routing Engine, FABDEM terrain export and the separate Lab04 Route Demo Viewer.

**Human review pending. TO BE COMPLETED BY NGUYỄN THÁI BẢO.**

## 1. Summary of AI use

Historical tool and model details are limited to the records supplied. OpenAI Codex model versions were not recorded in the original project evidence. Claude's assistance is declared in the supplied phased-prompt history. The current package was produced by an OpenAI Codex agent following that request.

| Phase | Tool and recorded model | AI work | Human role supported by records | Verification performed | Output locations |
|---|---|---|---|---|---|
| Initial build, 1 November 2026 | OpenAI Codex, version not recorded | Contracts, graph cache, deterministic search, costs, verifier, API, CLI, tests and documentation | Supplied prompts attribute scope direction and module ownership to Bảo. Manual code authorship and comprehension require confirmation | Source fixtures, oracle checks, formula checks, golden regression and retained gate evidence | `src/smartroute/routing/`, `tests/routing/`, `docs/routing/evidence/` |
| Initial and follow-up prompt writing | Claude, Anthropic, version not recorded | Helped Bảo draft and refine phased Codex prompts | Supplied request states that Bảo directed requirements with the team. He must confirm his specific edits and decisions | Prompt copies and their matching commit timeline were checked against repository history | `03_development_report/prompts/` |
| Fix and self-grade rounds, 1-2 November 2026 | OpenAI Codex, version not recorded | F1-F10 fixes, independent-truth controls, FIFO forecast mode, graph-access evaluation, self-grades and evidence interpretation | Recorded requests direct the correction goals. Bảo's personal review actions remain to be confirmed | Frozen truth, golden checks, coverage gates and SELF_GRADE_round0 through round3 retained | `docs/routing/FIX_LOG.md`, `docs/routing/evidence/`, `benchmarks/routing/` |
| Thanh Đa refresh, 2 November 2026 | OpenAI Codex, version not recorded | Fresh OSM acquisition, graph regeneration, physical-road coverage and limited reassessment | Archived request supplies the refresh scope | `round3_fresh_gate.txt`, `road_length_coverage.csv`, retained raw OSM and graph fingerprints | `data/graphs/`, `docs/routing/evidence/` |
| FABDEM, 3 November 2026 | OpenAI Codex, version not recorded | Terrain sampling, provenance checks, explicit missing structures, enriched exports and schema validation | Module scope is attributed to Bảo. Original elevation prompt was unavailable, so the package reconstructs it from commits and docs | `elevation_checks_2026-11-03.md`, `elevation_contract_check.json`, `tests/routing/test_elevation.py` | `src/smartroute/routing/elevation.py`, `data/graphs/elevation/` |
| Lab04 prompt, 6 November 2026 | Claude, Anthropic, version not recorded | Helped write/refine the supplied Lab04 packaging and phased-viewer request | User supplied the request to Codex. Bảo must confirm the detailed personal contribution bullets | Active and supplied prompt copies preserved with dates and outcome references | `03_development_report/prompts/CODEX_PROMPT_lab04*.md` |
| Lab04 viewer and package, 6 November 2026 | OpenAI Codex agent | Inspected source, initialized Spec Kit templates, committed forward phases, authored viewer/tests, captured real output, wrote report/declaration and exported logs | This run follows Bảo's supplied instructions. No personal review or signature is inferred | `baseline_gate.txt`, `final_routing_gate.txt`, `viewer_tests.txt`, browser API records, screenshots and submission verifier | `lab04/25125051_Lab04/` |
| Lab04 R2 reconciliation, 6 November 2026 | OpenAI Codex agent | Verified six path histories, updated the exact scope allow-list, added regression tests and refreshed evidence/package | User authorized the follow-up. Personal review awaits Bảo | Full gate exit 0, scope regressions, viewer suite, gate-integrity audit and submission checks | `benchmarks/routing/quality_gate.py`, `tests/routing/test_quality_gate_scope.py`, Lab04 evidence |

The evidence paths above are repository-relative except shortened names inside `docs/routing/evidence/` or `03_development_report/evidence/`, as indicated. The original module artifacts in `speckit/m2m8/` are labelled “Reconstructed retrospectively on 2026-11-06”. Only the viewer artifacts were authored in advance of their implementation during this run.

The agent's self-grades are same-session assessments. Automated checks verify the tested contracts and reproducibility assumptions. The R2 follow-up reconciled six previously committed FABDEM/declaration paths with the historical scope allow-list after checking their provenance, then reran the full gate successfully with its original thresholds. The earlier output is retained alongside the final evidence. Human review pending. [Fix commit](https://github.com/Dvhlong55/CS252-Group6/commit/d6865027517ed8e10030ff17643da1b7879e37bf) [Resolution record](../BLOCKERS.md) [Verification report](../VERIFICATION_REPORT.md)

## 2. What AI was not used for

Route computation and cost evaluation execute deterministic Python functions. No LLM is used in route computation or cost evaluation. Road geometry comes from retained OpenStreetMap data and terrain estimates come from the provenance-checked FABDEM raster. Simulated floods and reference traffic assumptions are labelled explicitly in the demonstration and report.

The broader project's hazard-parser module is a teammate responsibility. This declaration concerns Bảo's routing feature and separate demonstration. Project design choices come from the supplied requirements and team context. Personal claims about negotiating, reviewing or approving those choices remain for Bảo to confirm.

Streamlit, Folium, Leaflet, Mermaid, Playwright, Pytest, Pillow and the PDF renderer are execution and presentation tools. Screenshots are actual browser captures or images of actual captured CLI output. Deterministic rendering generated the report PDF and diagrams from the retained source artifacts.

## 3. Statement of responsibility

This section awaits the student's own attestation after review. The blank fields below are intentional. Bảo should sign only after completing the checklist and correcting any remaining claims that do not reflect his personal contribution.

**TO BE COMPLETED BY NGUYỄN THÁI BẢO**

- [ ] Read `types.py`, `costs.py`, `search.py`, `verify.py`, `api.py`, `temporal.py` and `elevation.py`.
- [ ] Read the viewer source, its tests, report, captions and R2 reconciliation record.
- [ ] Re-run the documented checks and understand their outcomes and the retained historical failure evidence.
- [ ] Explain A*, deterministic tie-breaking, infinity pruning, H_safe tiers and FIFO assumptions.
- [ ] Confirm the report's `[TO CONFIRM BY BẢO]` bullets with accurate personal actions.
- [ ] Check simulation labels, source licenses, datum limitations and unmet KPIs.
- [ ] Confirm that this declaration accurately describes the AI assistance used.

Student name ______________________________

Signature _________________________________

Date ______________________________________

Personal corrections or additional contribution details

____________________________________________________________

____________________________________________________________
