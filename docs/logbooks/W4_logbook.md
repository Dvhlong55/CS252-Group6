# Logbook: Week 4 (W4 Report & Presentation)

**Milestone:** W4, Well-Defined Problem · Initial CT Formulation · Planning to Do the Solution
**Period:** 15–21 October 2026
**Deliverables:** [`docs/reports/main.pdf`](../reports/main.pdf) (report) · [`presentation/CS252_GROUP_06.pdf`](../../presentation/CS252_GROUP_06.pdf) (slides) · [`docs/reports/AI_Declaration.md`](../reports/AI_Declaration.md)

## 1. Task allocation

Each section owner writes their part of the report and presents it on the slides. Each sub-group in Section 4 researches at least two competing tracks.

| Report section | Owner(s) | Competing tracks (Section 4) | Status |
|---|---|---|---|
| 1. Well-Defined Problem | Đỗ Viết Hoàng Long | n/a | Done |
| 2. Input, Output, Non-goals, Metrics | Phạm Tiến Dũng | n/a | Done |
| 3. Initial CT Formulation (4 pillars) | Đặng Thanh Toàn, Phạm Trung Duy | n/a | Done |
| 4.1 Traffic Signal Delay Modeling | Trần Đức Toàn | S-A deterministic SPaT vs S-B stochastic expected delay | Done |
| 4.2 Graph Architecture & Routing Engine | Nguyễn Thái Bảo | R-A library Dijkstra vs R-B custom A* | Done |
| 4.3 Multi-Source Data & Dynamic Override | Lê Quang Nguyên Phúc | I-A CCTV vision vs I-B telemetry fusion; G-A full rebuild vs G-B delta overlay | Done |
| Report integration, repository | Đỗ Viết Hoàng Long | n/a | Done |
| Consistency review, slides, final fixes | Đặng Thanh Toàn | n/a | Done |

## 2. Meetings

| Date | Attendees | Agenda / outcome |
|---|---|---|
| 21/10/2026 (Google Meet) | All 7 members: Đỗ Viết Hoàng Long, Phạm Tiến Dũng, Nguyễn Thái Bảo, Đặng Thanh Toàn, Lê Quang Nguyên Phúc, Phạm Trung Duy, Trần Đức Toàn | W4 review: walked through the integrated report and slides section by section; agreed on the consistency fixes (track names, module names, estimate labels, worked example) and the decisions in §3; assigned remaining tasks in §6 (slide equations p.25/p.33, fonts, rehearsal). |

The W3 TA feedback that triggered several decisions is summarised in §3.

## 3. Key decisions this week (tentative; to be validated by benchmarks)

| Decision | Trigger | Report section |
|---|---|---|
| Use telemetry fusion (gauges, radar, crowd reports) instead of continuous CCTV processing; keep CCTV only for offline admin verification | TA review: scraping risk, latency, access policy | 4.3.3 |
| Replace a blanket flood ban with four vehicle clearance tiers (H_safe = 0.20 / 0.25 / 0.30 / 0.50 m, design assumptions) | TA review: shallow water is passable for motorbikes | 2.1, 4.3.2 |
| Build on an OSM graph with our own search instead of the Google Maps API | TA review: cost and no access to the cost function | 4.2 |
| Add an override overlay on top of OSM for floods and closures (delta overlay, not full rebuild) | TA review: OSM updates slowly | 4.3.4 |
| Expected signal delay (S-B) at every junction; deterministic SPaT only as a planned extension | Internal debate: data feasibility, fragility | 4.1 |
| Library Dijkstra (R-A) as baseline; custom A* (R-B) only if search control is needed | Internal debate | 4.2 |

The full iteration table is in Report Section 4.4.

## 4. Timeline (from repository history)

| Date | Work |
|---|---|
| 15–16 Oct | Repository initialised with the course layout; team contract and roster |
| 19 Oct | Report template set up; Sections 4.2, 4.1, 4.3, 2 and 3 integrated; architecture, clearance tiers and cost equations unified (PR #1) |
| 21 Oct | PR #1 merged; consistency, rubric and citation fixes across report and slides; report PDF, slides and AI declaration added |

## 5. AI tool usage

Summarised in [`AI_Declaration.md`](../reports/AI_Declaration.md): data-source suggestions, a summary of the Google Maps / DeepMind ETA paper, an explanation of A*, and a consistency and citation review of the report and slides. All AI-assisted content was verified against primary sources and reviewed by the team.

## 6. Issues and next steps

- [ ] Slides p.25 and p.33: replace the image equations with native text (ΔW_hazard tiers; d_signal formula)
- [ ] Slides p.10, p.24, p.43: set the deck font on three text boxes
- [ ] Rehearse the presentation (English, about 3 min per section)
- [ ] Next milestone: confirm data access (tide bulletins, rainfall feed, signal timings) and build the OSMnx graph for the pilot districts
- [ ] Open questions are listed in Report Section 4.4
