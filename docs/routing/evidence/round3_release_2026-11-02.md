# Round3 delivery evidence — 2 November 2026 ICT

Payload commit: `f09036e81303471d9f80eb0c4b0d9dd9652dc8e0`
(`fix(routing): refresh Thanh Da roads with retained OSM evidence`).
Repository: `https://github.com/Dvhlong55/CS252-Group6.git`.
Branch: `feat/osm-routing`; no force push or changes to main.

After resuming the paused delivery, `git ls-remote --heads origin
refs/heads/demo refs/heads/feat/osm-routing` returned the payload SHA for the
feature branch and no demo ref. The local working tree was clean and no graph
builder or benchmark process was running. Verification was recorded at
2026-11-02 14:49 ICT (07:49 UTC).

The payload push succeeded. Because `origin/demo` is absent, PR creation is
skipped as authorized. No substitute base branch was created or targeted.
The prepared [PR body](../PR_BODY.md) remains ready for feature→demo when that
base exists. Human review pending; no Bảo review is claimed.

## Validation retained from this delivery

- [Final audit](round3_audit.json): raw acquisition and graph hashes, archived
  baseline, 2,700 scenario rows, KPI calculations and 11 report tables verified.
- [Full gate](round3_fresh_gate.txt): PASS, 121 offline tests, one network test
  deselected, 93.425239% coverage; Ruff, format, mypy and safety sweeps pass.
- [Delivery checks](round3_delivery_checks.txt): 10 documentation/demo/KPI
  tests pass. Subsequent LF normalization preserves all 7,354 CSV rows;
  writer byte reproduction and Ruff checks pass. Full gate predates this
  serialization-only change; it was not needlessly rerun.
- Truth, GADM boundary and 60 golden records remain unchanged. No acquisition,
  graph rebuild or benchmark rerun occurred during final verification.
- [Limited re-grade](SELF_GRADE_round3.md): 13/13.5 across only four lines,
  unchanged. Duan et al. is literature only, not implemented or benchmarked.
- MAPE 11.303344% and savings 8.078304% remain NOT MET. See the
  [scorecard](kpi_scorecard.csv) and [remaining gaps](REMAINING_GAPS.md).

## Frozen SHA-256 values rechecked before the release-record commit

| File | SHA-256 |
|---|---|
| `benchmarks/routing/truth_params.yaml` | `321fbdeae776adb7ac6fa93bf14e1b0a28a0d8012c4b568b0e1b4fd3dee67044` |
| `data/graphs/binh_thanh_boundary.geojson` | `dbaa4c9c741ae307315bea0575c57c8f103929c824a62214c34015be25b09783` |
| `tests/routing/golden/routes.json` | `7be1cf55edd96a6c857e8a69c0df26b270391f38dcae01f943f225367a4e3923` |

This record and the progress append follow the payload commit. Their own commit
SHA and final remote equality are verified after pushing, avoiding a
self-referential commit hash in this file.
