> Reconstructed retrospectively on 2026-11-06 from the archived build/fix/Thanh Đa prompts, git history, docs/routing/PROGRESS.md, docs/routing/DECISIONS.md and docs/routing/ELEVATION.md.

# M2 graph architecture and M8 routing specification

## User Scenarios & Testing
### Story 1 - vehicle-aware planning
As a driver, I want a safe modelled route for my vehicle and departure time.
Given a committed graph and a valid overlay, when a scooter requests V3 routing, then returned edges respect its configured clearance and access permissions.
### Story 2 - integration
As the UI owner, I want a stable route result with coordinates, status and timing fields.
Given integer OSM nodes or latitude/longitude pairs, when `api.plan_route` succeeds, then the caller receives a verified `RouteResult` and independently verified alternatives.
### Story 3 - reproducible evaluation
As the benchmark owner, I want repeatable algorithms and separately measured runtime.
Given frozen graphs and truth parameters, when a seeded benchmark runs again, then scenario data reproduce while telemetry may vary.
### Story 4 - terrain exchange
As the flood-module owner, I want datum-labelled terrain estimates with explicit missing structure values.
Given the committed FABDEM crop, when `elevation.build_elevation_exports` runs, then RoadInput identifies estimated and missing elevations.

## Functional Requirements
- FR-001 preserve OSM multigraph direction, parallel keys, access restrictions and signal nodes.
- FR-002 load checksum-validated offline G-B and G-A graph caches.
- FR-003 expose deterministic Dijkstra and A* with infinity pruning.
- FR-004 keep V1 distance objectives separate from elapsed-time fields.
- FR-005 implement agreed V2/V3 signal, traffic and hazard costs.
- FR-006 verify clearance and closures again at actual route arrival times.
- FR-007 use an explicit FIFO envelope for supported immutable forecast mode.
- FR-008 expose typed route statuses and explanatory failure messages.
- FR-009 preserve golden records and independently frozen benchmark truth.
- FR-010 export along-edge FABDEM minima with EGM2008 provenance and missing values.

## Key Entities
`Vehicle`, `EdgeId`, `HazardState`, `HazardOverlay`, `CostBreakdown`, `RouteResult`, immutable graph cache, FABDEM raster, RoadInput payload.

## Success Criteria
- SC-001 correctness against NetworkX oracles and exact formula/boundary tests.
- SC-002 model-input safety in seeded verification sweeps.
- SC-003 existing lint, typing, coverage, golden and performance gates pass.
- SC-004 unchanged source graph topology through elevation enrichment.
- SC-005 honest scorecard retains unmet simulated ETA and saving targets.

## Assumptions and history
OSM tags, reference speed and synthetic hazards limit interpretation. The acquisition boundary was corrected after the first build. This retrospective specification includes later additions and therefore cannot establish the order in which the earlier requirements were written. Anchors include `76336ad`, `245615f`, `1d55b36`, `f09036e`, `08338a9`.
