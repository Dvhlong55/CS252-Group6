# Lab04 verification report

Run began `2026-11-06T13:32:23.125995+07:00`. Checked branch `docs/lab04-25125051`. Final export/delivery HEAD `17e8da9ab9b834b54773e00c0cb80978fab455fa`.

| Requirement | Status | Evidence/result |
|---|---|---|
| R1 Feature source | PASS | 341 listed files exist, have attributed history and match HEAD/archive bytes |
| R2 Runnable source and full gate | PASS | A stale scope list omitted six committed FABDEM/declaration paths. The fix adds exactly those paths with original thresholds preserved. Full gate exit 0 and rerun viewer tests pass. [Fix d686502](https://github.com/Dvhlong55/CS252-Group6/commit/d6865027517ed8e10030ff17643da1b7879e37bf) |
| R3 Feature behaviour preserved | PASS | Routing source, truth and goldens match baseline. Gate matches exact authorized R2 fix d686502 |
| R4 Real screenshots | PASS | 8 valid, wide, perceptually distinct PNGs with complete provenance |
| R5 Demonstrative scenarios | PASS | Same-input flood pair, closure exclusion, offline browser captures and warm timing assertions pass |
| R6 Development report | PASS | All headings in order, 4299 prose words, 26 PDF pages and all referenced images |
| R7 Phased method | PASS | Timeline hashes resolve, retrospective labels retained, forward spec and completed task provenance present |
| R8 Forward phase history | PASS | Constitution/spec → plan → tasks → tests/implementation, with required commit trailers |
| R9 Mermaid design artifacts | PASS | Seven rendered Mermaid diagrams cover architecture, use case, activity, sequence, state machine and package types |
| R10 Own contribution | PASS | Contribution separates attributed direction, generated work and pending personal attestation |
| R11 Git logs | PASS | All seven log files present and 47 CSV/oneline commits resolve |
| R12 AI declaration | PASS | Per-phase Codex/Claude declaration, PDF, blank signature and append-only group entry verified |
| R13 Sourced metrics | PASS | 33 displayed metric values match cited evidence within displayed rounding |
| R14 Honesty labels | PASS | Simulation labels and original unmet MAPE/saving targets retained |
| R15 Package integrity | PASS | Five-item index, complete byte-matching ZIP, size limits and recursive privacy/credential checks pass |
| R16 Branch hygiene | PASS | Required branch pushed at HEAD, local and remote main/demo refs preserved |

The log-export commit is intentionally absent from its own exported log files. This report records the later checked HEAD. Viewer tests are executed on every verification run. The complete ZIP is rebuilt after generated reports change.
