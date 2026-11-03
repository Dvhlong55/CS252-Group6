# FABDEM elevation checks — 3 November 2026 ICT

- Official tile: `N10E106_FABDEM_V1-2.tif`, CRC32 `6cdd5deb`,
  SHA-256 `4e950b275dcc2cffcfa13d816919c0de5de938e89fbe7a375e46543671a4207a`.
- Native-cell crop: 256 × 198 pixels; exact array equality with the corresponding
  window of the original tile passed. No resampling.
- G-B: 21,809 estimated edges, 119 unavailable bridge/tunnel edges, total 21,928.
- G-A: 6,893 estimated edges, 86 unavailable bridge/tunnel edges, total 6,979.
- All base node/edge IDs, geometries and non-elevation edge attributes are
  preserved by the committed derivatives. Base-cache bytes remain unchanged.
- RoadInput v1.0 passed the actual teammate validator at commit
  `931e8ac2fba347e288d3bce2f10dbb6e1ca16f50`; see
  [machine-readable result](elevation_contract_check.json). This verifies the
  payload contract, not a completed M2RoadProvider or calibrated flood estimate.
- Targeted tests: **56 passed, 1 network test deselected**. Command:
  `.venv/bin/pytest tests/routing/test_elevation.py tests/routing/test_graph_builder.py tests/routing/test_regression.py tests/routing/test_api.py tests/routing/test_documentation.py -q`.
  Coverage includes interior low points, bent lines, reversal, immutable inputs,
  negative heights, partial/complete nodata, out-of-bounds geometry, checksum/datum
  rejection, structures, GraphML/JSON roundtrips and both committed full graphs.
- Ruff lint + format check passed for source, tests and routing benchmarks;
  mypy passed for all 16 routing source files. `git diff --check` passed.
- This targeted run did not rerun historical performance/safety benchmarks.
  No speed, safety, vertical-accuracy or rubric-score improvement is claimed.

Human review pending. Local vertical accuracy, bridge/deck surveying, gauge
datum conversion and hydraulic basin connectivity remain unvalidated.
