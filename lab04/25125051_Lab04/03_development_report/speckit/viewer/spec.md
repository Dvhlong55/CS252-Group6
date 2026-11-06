# Feature Specification - Route Demo Viewer

**Feature Branch** `docs/lab04-25125051`

**Created** 2026-11-06

**Status** Specified before implementation

**Input** Lab04 request for a separate read-only M2/M8 demonstration.

## User Scenarios & Testing

### User Story 1 - inspect a route (Priority P1)
As a student demonstrating M2/M8, I want to select an origin, destination, vehicle, model, algorithm and departure time and see the verified route and metrics.

**Independent Test** Select the baseline Bạch Đằng demonstration pair with clear conditions and verify an OK route, visible map and finite ETA.

- **Given** the committed Bình Thạnh graph, **When** the user selects a preset trip and V3 A*, **Then** the viewer renders the API result and verifier status.
- **Given** manually entered coordinates, **When** the API rejects an invalid location, **Then** the viewer displays INVALID_INPUT with its explanation.

### User Story 2 - compare flood and closure outcomes (Priority P1)
As a reviewer, I want a controlled hazard on a named street to show vehicle-clearance decisions.

**Independent Test** Apply a simulated 0.30 m flood to Bạch Đằng edge `366419346:12437015526:0` for the existing demonstration OD. Assert from API edge IDs that a scooter avoids it and the SUV route cost is no greater.

- **Given** a 0.30 m simulated flood, **When** a scooter requests V3 routing, **Then** every returned edge has depth within its clearance.
- **Given** the same OD and flood, **When** an SUV requests V3 routing, **Then** its route can use the edge and its objective cost is no greater than the scooter's for this preset.
- **Given** a closed demonstration edge, **When** routing runs, **Then** the edge is absent from the result and a changed path or NO_SAFE_ROUTE is shown.

### User Story 3 - reproduce algorithm evidence (Priority P2)
As the lab examiner, I want Dijkstra and A* outputs from the same inputs alongside measured runtime and expanded nodes.

**Independent Test** Enable algorithm comparison and assert equal objective costs for verified routes.

- **Given** a fixed request, **When** both algorithms run, **Then** their objectives agree within numeric tolerance and each observed runtime is labelled.
- **Given** the headless app, **When** the capture script loads each scenario, **Then** it saves a real browser screenshot with a provenance record.

### Edge Cases
Invalid coordinate text must yield a visible validation message. Invalid API results must never draw a rejected route. A zero-length route displays its point. V1/V2 hazard-unaware candidates may be rejected by the API verifier. A missing cache yields an explicit setup error. Closure highlighting persists independently of depth. Short hazard edges need a visible marker as well as a line.

## Requirements

### Functional Requirements
- **FR-001** expose preset and manual origin/destination inputs.
- **FR-002** offer scooter, sedan, manual motorbike and SUV.
- **FR-003** offer V1, V2 and V3 and Dijkstra/A*.
- **FR-004** accept a departure date/time with explicit ICT timezone.
- **FR-005** offer none, Bạch Đằng flood and closure with a 0-0.60 m depth control.
- **FR-006** call `plan_route` and use its accepted geometry and alternatives.
- **FR-007** display status, ETA, distance, edge count, maximum depth, H_safe, verifier outcome, runtime and expanded nodes.
- **FR-008** draw hazard edges red and impassable hazard edges dashed, with a visible marker for short edges.
- **FR-009** use offline graph geometry for context and bundled local presentation assets.
- **FR-010** keep metric formatting and map construction in pure `render.py` functions.
- **FR-011** provide reproducible screenshot capture at 1440 by 900 CSS pixels and device scale factor 2.
- **FR-012** present simulated inputs and the independent Lab04 viewer purpose clearly.

### Key Entities
Request inputs use documented `Vehicle` and `HazardState` values. The preset stores exact OSM nodes and a keyed hazard edge. `RouteResult` supplies metrics and verified coordinates. Screenshot metadata binds the request, response, UTC timestamp and repository commit.

## Success Criteria
- **SC-001** every preset's route calculation and map construction completes under 5 seconds after graph load on the development machine. Browser capture separately measures warm page readiness.
- **SC-002** scooter excludes the 0.30 m flood edge and SUV objective cost is no greater for the selected demonstration pair.
- **SC-003** closure removes the edge from the returned path or produces NO_SAFE_ROUTE.
- **SC-004** pure-render tests, scenarios, invalid-input cases and a real HTTP smoke test pass.
- **SC-005** the unchanged full routing gate passes. Follow-up annotation dated 6 November 2026 records that commit `d686502` reconciled six exact historical scope exceptions and the full gate subsequently passed. The original prerequisite is retained in BLOCKERS.md.

## Assumptions
`demo_manifest.csv` contains outcomes rather than landmark coordinates. Its source `benchmarks/routing/defense_demo.py` supplies exact OSM nodes. Presets therefore use truthful street/demo labels derived from those nodes. The initial departure defaults to 2026-11-06 17:30 ICT for a clearly labelled evening simulation. Graph load is excluded from the warm rendering criterion. The package's recorded route status enum governs displayed values.
