# Routing decisions

- 2026-11-01 T0: No demo branch exists. Branch feat/osm-routing starts at remote
  main e7f3aa6 without updating local main. Never merge or push main. At shipping,
  if demo remains absent, supply PR_BODY.md rather than silently target main.
- T0: Add src/smartroute/routing, preserving the repository's src layout and all
  teammate-owned files. Interfaces absent at reconnaissance use reference adapters.
- T0: Use Python 3.11 (system python3 is 3.9, below requirement), setuptools editable
  installation and additive routing-only tooling configuration.
- T0: Metrics and determinism need distinct contracts: wall-clock latency cannot
  be byte-identical. Deterministic to_dict excludes observed latency by default;
  opt-in telemetry includes it. Routing decisions never depend on elapsed time.
- T0: V1 optimizes metres, but ETA and arrival clocks must remain seconds. Keep
  search objective separate from elapsed travel time; report both with units.
- T0: Raw exponential flood decay, TTL expiry and hourly congestion drops can
  violate FIFO. Never claim otherwise. Core supports FIFO TD costs; public V3
  uses an explicitly labelled, immutable request snapshot for reference feeds.
  Recheck live hazards at actual arrival during verification. Document snapshot
  optimality, sample FIFO in tests/debug, reject unsafe results. Arbitrary
  non-FIFO external models must be snapshotted or rejected, never silently used.
- T0: AI cannot attest that Bảo has reviewed or understood generated code. The AI
  declaration will record executed checks and leave human review as pending.

- T4: Three typing iterations exposed the same root cause: NetworkX stubs expose
  generic Hashable keys, while the OSM contract requires integer keys. Changed
  approach to one explicit typed boundary cast of multiedge mappings, retaining
  full package checking instead of suppressing mypy errors.

- T2: Three diagnostic shell probes failed before making HTTP requests because a
  generated Python except clause contained a literal backslash-n. Replaced that
  clause with a one-line handler; these syntax failures are not evidence that
  any OSM endpoint is unavailable.

- T2 real build: method=fallback_bbox; unbuffered area 30.243 km²; centroid [10.809999999999999, 106.71]; query bounds [106.68134201965421, 10.781383865840244, 106.73865788104959, 10.838616122184504]; buffer 400 m. G-B has 15893 nodes/35813 edges. 33732 edges lack maxspeed. Raw GraphML >25 MB; commit gzip (2503144 bytes). Preserve highway-tagged nodes during simplification to retain signals. Fixture centered on nearest mapped signal near Hàng Xanh. See graph_extent.png for visual inspection.

- T6: Penalties change search priority/objective only; physical arrival clocks and
  verified ETAs use unpenalized seconds. This avoids falsely delaying flood
  evaluation while exploring alternatives. Every accepted alternative is re-walked.
