> Reconstructed retrospectively on 2026-11-06 from the archived build/fix/Thanh Đa prompts, git history, docs/routing/PROGRESS.md, docs/routing/DECISIONS.md and docs/routing/ELEVATION.md.

# Reconstructed completed task breakdown

Each checked item is evidenced by an existing commit. The list reconstructs chronology and carries no claim of advance task authorship.

- [x] T001 `src/smartroute/routing/types.py` contracts (`32bce7c`).
- [x] T002 `src/smartroute/routing/search.py` Dijkstra/A* (`03eed1b`, depends T001).
- [x] T003 [P] `src/smartroute/routing/costs.py` cost models (`af9a132`, depends T001).
- [x] T004 [P] `src/smartroute/routing/graph_builder.py` cache (`76336ad`, depends T001).
- [x] T005 `src/smartroute/routing/verify.py` independent traversal (`5c8784e`, depends T002-T004).
- [x] T006 `src/smartroute/routing/api.py` public facade (`438cf45`, depends T005).
- [x] T007 `tests/routing/test_regression.py` regression (`ac48ad1`, depends T006).
- [x] T008 `benchmarks/routing/run_benchmarks.py` evidence (`d06d7f3`, depends T007).
- [x] T009 `src/smartroute/routing/boundary.py` GADM correction (`245615f`, depends T004).
- [x] T010 `benchmarks/routing/truth_params.yaml` frozen independent regimes (`5d0651d`, depends T008).
- [x] T011 `src/smartroute/routing/temporal.py` FIFO forecast (`1d55b36`, depends T005).
- [x] T012 `data/graphs/binh_thanh.graphml.gz` Thanh Đa refresh (`f09036e`, depends T009).
- [x] T013 `src/smartroute/routing/elevation.py` FABDEM export (`08338a9`, depends T004).
- [x] T014 `data/elevation/FABDEM_license.txt` normalized vendored text (`dcabf06`, depends T013).
