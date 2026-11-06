# Resolved - R2 historical scope audit

Resolved on 6 November 2026 ICT by fix commit `d686502`.

The original audit used an allow-list from the earlier correction round and rejected six already-committed FABDEM/declaration paths. Provenance checks established the five FABDEM additions in `08338a9` and readme normalization in `dcabf06`, plus append-only declaration revisions. The fix adds exactly those six paths and extracts the pure path predicate for regression coverage. The gate now exits 0 with all executable subchecks and the historical scope audit passing. Original thresholds and checks are preserved, and the viewer suite passes all 34 tests. The optional bridge/tunnel phase is OFF under this follow-up's deadline instruction. [Fix commit](https://github.com/Dvhlong55/CS252-Group6/commit/d6865027517ed8e10030ff17643da1b7879e37bf) [Gate output](03_development_report/evidence/final_routing_gate.txt) [Code integrity audit](03_development_report/evidence/r2_gate_integrity.json)

### Original record

The following text is the retained pre-reconciliation record.

```text
# Recorded blocker

## R2 and viewer SC-005 - inherited strict gate scope failure

The unmodified `benchmarks/routing/quality_gate.py --label lab04_baseline` ran on a clean detached checkout of `dcabf06` on 2026-11-06. All executable test, lint, typing and performance subchecks returned zero, with 138 offline tests passing, and all coverage/performance thresholds passed. The final historical scope audit returned FAIL because it compares against `2c06742` and its allowed paths omit six files already committed by the FABDEM extension.

- `data/elevation/FABDEM_license.txt`
- `data/elevation/FABDEM_readme.txt`
- `data/elevation/binh_thanh_fabdem.meta.json`
- `data/elevation/binh_thanh_fabdem.tif`
- `docs/reports/AI_Declaration.md`
- `requirements-elevation-download.txt`

The complete output is `03_development_report/evidence/baseline_gate.txt`. The gate and thresholds are preserved. The failing gate branch of work is recorded here. Remaining viewer and packaging work proceeds with this explicit acceptance blocker. R2 cannot be declared PASS while the strict gate returns nonzero. An authorized follow-up must reconcile the gate's historical scope policy with the already committed feature scope. Optional bridge/tunnel work is gated off while any R-row fails.

## Submission check outcome

Repeated full submission checks now pass R1 and R3-R16. R2 remains FAIL because the preserved strict gate rejects its historical scope. S08 displays that failure explicitly alongside passing executable tests. Resolving the scope policy requires a separately authorized follow-up. The optional bridge/tunnel phase remains gated off.

The fifth correction loop completed on 2026-11-06T14:23:54+07:00 at `ed8ad46`. Its result is retained in `03_development_report/evidence/submission_checks/attempt_5.md`. The loop exits with code 1 and only R2 FAIL. The section 8 five-loop stop condition applies.
```
