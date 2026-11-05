# Integration reconnaissance — 2026-11-01 (ICT)

Base: `origin/main` e7f3aa6; `demo` does not exist. `git fetch --all` completed.
GitHub CLI confirms collaborator `push: true`. Connector access returns 404; use CLI.
Only remote branches: main, docs/project-report-w4, docs/bao-week4-presentation.
All source directories contain placeholders; src/main.py and requirements.txt are empty.
No existing Python version constraint, package, CI, test framework or lint configuration.
No executable teammate signature or EdgeID convention exists on any available branch.
Report formulas were read; the request's explicit M2/M8 ownership governs this delivery.

| Owner | Existing callable | Integration boundary |
|---|---|---|
| Dũng | None available | CostFunction(edge, data, arrival_epoch_s, vehicle) |
| Đức Toàn | None available | signal delay(R_s, G_s, CF) -> seconds |
| Phúc | None available | get((u,v,key), epoch_s), is_stale(epoch_s) |
| Duy | None available | vehicle clearance table in metres |
| Long | None available | plan_route; JSON; Folium (lat, lon) |
| Thanh Toàn | No scenarios implemented | seeded harness, explicit simulated truth |

Use additive `src/smartroute/routing/` under the existing src layout, leaving all
teammate directories untouched. Tests: tests/routing; data: data/graphs;
benchmarks: benchmarks/routing; documentation: docs/routing. Python 3.11 locally,
package minimum 3.10. Public import remains `smartroute.routing` after editable install.

Optional bridge modules: `smartroute_integrations.weff.W_eff`,
`smartroute_integrations.signal.signal_delay`,
`smartroute_integrations.overlay.overlay`, `smartroute_integrations.clearance.H_SAFE`.
These are new opt-in boundaries, not discovered teammate signatures. Tests inject
realistic present modules and missing modules; no absent-module test is skipped.
