# Archived submission verification

This checkpoint predates the R2 reconciliation. Current results are in `../../../VERIFICATION_REPORT.md`.

### Original record

```text
# Lab04 verification report

Run began `2026-11-06T13:32:23.125995+07:00`. Checked branch `docs/lab04-25125051`. Final export/delivery HEAD `11be2b01f0a60bc8bb8fca2fda513275977cc845`.

| Requirement | Status | Evidence/result |
|---|---|---|
| R1 Feature source | FAIL | [Errno 2] No such file or directory: '/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/lab04/25125051_Lab04/01_source_code/source_snapshot.zip' |
| R2 Runnable source and full gate | FAIL | Viewer tests PASS. Unchanged strict routing gate FAIL on inherited historical scope, see BLOCKERS.md |
| R3 Feature behaviour preserved | PASS | Routing source, strict gate, frozen truth and golden records match baseline |
| R4 Real screenshots | PASS | 8 valid, wide, perceptually distinct PNGs with complete provenance |
| R5 Demonstrative scenarios | PASS | Same-input flood pair, closure exclusion, offline browser captures and warm timing assertions pass |
| R6 Development report | PASS | All headings in order, 4189 prose words, 25 PDF pages and all referenced images |
| R7 Phased method | PASS | Timeline hashes resolve, retrospective labels retained, forward spec and completed task provenance present |
| R8 Forward phase history | PASS | Constitution/spec → plan → tasks → tests/implementation, with required commit trailers |
| R9 Mermaid design artifacts | PASS | Seven rendered Mermaid diagrams cover architecture, use case, activity, sequence, state machine and package types |
| R10 Own contribution | PASS | Contribution separates attributed direction, generated work and pending personal attestation |
| R11 Git logs | FAIL | [Errno 2] No such file or directory: '/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/lab04/25125051_Lab04/04_git_logs/git_log_feature_oneline.txt' |
| R12 AI declaration | PASS | Per-phase Codex/Claude declaration, PDF, blank signature and append-only group entry verified |
| R13 Sourced metrics | FAIL | nothing to repeat at position 92 |
| R14 Honesty labels | PASS | Simulation labels and original unmet MAPE/saving targets retained |
| R15 Package integrity | FAIL | Delivery ZIP absent |
| R16 Branch hygiene | FAIL | Current Lab04 HEAD has not been pushed |

The log-export commit is intentionally absent from its own exported log files. This report records the later checked HEAD. Viewer tests are executed on every verification run. The complete ZIP is rebuilt after generated reports change.
```
