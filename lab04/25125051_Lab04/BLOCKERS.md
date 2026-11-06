# Recorded blocker

## R2 and viewer SC-005 - inherited strict gate scope failure

The unmodified `benchmarks/routing/quality_gate.py --label lab04_baseline` ran on a clean detached checkout of `dcabf06` on 2026-11-06. All commands returned zero, with 138 offline tests passing, and all coverage/performance thresholds passed. The final historical scope audit returned FAIL because it compares against `2c06742` and its allowed paths omit six files already committed by the FABDEM extension.

- `data/elevation/FABDEM_license.txt`
- `data/elevation/FABDEM_readme.txt`
- `data/elevation/binh_thanh_fabdem.meta.json`
- `data/elevation/binh_thanh_fabdem.tif`
- `docs/reports/AI_Declaration.md`
- `requirements-elevation-download.txt`

The complete output is `03_development_report/evidence/baseline_gate.txt`. The gate and thresholds are preserved. The failing gate branch of work is recorded here. Remaining viewer and packaging work proceeds with this explicit acceptance blocker. R2 cannot be declared PASS while the strict gate returns nonzero. An authorized follow-up must reconcile the gate's historical scope policy with the already committed feature scope. Optional bridge/tunnel work is gated off while any R-row fails.
