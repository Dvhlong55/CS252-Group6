# Route Demo Viewer Constitution

## Core Principles

### I. Public-contract integration
The viewer MUST call the documented `smartroute.routing.api.plan_route` facade and render its returned status, geometry and metrics. Graphs and existing routing code MUST be treated as read-only inputs.

### II. Explicit provenance
The viewer MUST identify demonstration flood and closure inputs as simulation. Captures MUST record actual commands, inputs, observed outputs, timestamps and commits. Human review and signatures MUST remain pending.

### III. Forward phase order
Specification, plan and numbered tasks MUST be committed before viewer implementation. Requested acceptance tests MUST run before implementation where practical and again after implementation.

### IV. Offline operation
Runtime MUST use committed checksum-validated graph data and local presentation assets. Acquisition and dependency installation are setup actions. External map tiles MUST be omitted.

### V. Honest verification
The existing routing tests, golden data, frozen truth and thresholds MUST retain their original checks. Every failed acceptance condition MUST be reported. The inherited strict-gate scope issue was recorded at specification time. Follow-up annotation dated 6 November 2026 records its resolution in `d686502`, with the original record retained in BLOCKERS.md.

## Scope and constraints
The Lab04 viewer has its own directory and demonstration purpose. Hoàng Long owns the team's integrated UI. Clearances and cost formulas come from the routing package. A viewer failure must expose the API's status or a concise setup error.

## Development Workflow
Use the installed Spec Kit templates for constitution, specification, planning, tasks and implementation. User-specified branch and output paths govern this run. Small commits carry the `Lab04: 25125051` trailer. Record test results and verify browser rendering before packaging.

## Governance
Version 1.0.0. Adopted for this agent run on 2026-11-06. Amendments require a dated rationale and follow-up validation. Adoption records the supplied constraints and carries no human-review attestation.
