Date: 2026-11-02
Phase: Thanh Đa acquisition and Round 3
Outcome commits: f09036e 3f9ea12

You are working in the CS252-Group6 repo on branch `feat/osm-routing` (HEAD 31035f1). Same integrity rules as the previous run: never weaken tests/gates/thresholds, never tune frozen truth (`benchmarks/routing/truth_params.yaml`), never claim a KPI is met unless its CSV says so, never touch `main` or teammates' files, never claim Bảo reviewed the code.

Goal: close the F1 gap (the cached OSM graph omits far-east Thanh Đa inside the GADM Bình Thạnh polygon) and add one literature note. Nothing else.

1. Check network: fetch `https://overpass-api.de/api/status` and try one alternative Overpass endpoint. If none works, STOP and print exactly: "Run `python -m smartroute.routing.graph_builder --build` in a normal terminal outside the sandbox, commit nothing, then re-run this prompt." Do not fake data.
2. Rebuild both graph tracks (G-B default and G-A drive) from fresh OSM data clipped to the existing GADM polygon + 400 m buffer. Keep the largest SCC and all existing preprocessing.
3. Add a test proving coverage: at least one graph node lies inside the Thanh Đa peninsula (approx. 10.815–10.830 N, 106.720–106.735 E, verify against the polygon), and the share of GADM-polygon road length covered by the graph is ≥ 95% (compute against the freshly downloaded raw OSM ways). Update `meta.json` (`coverage_limitation` removed if satisfied).
4. Golden records: re-run them. If any change, regenerate only with `--update-golden` and list every changed record and the reason (new roads) in the commit message.
5. Re-run the full quality gate and `python benchmarks/routing/run_benchmarks.py --seed 42` (truth params unchanged). Update the report tables, KPI scorecard, `graph_extent.png`, `REMAINING_GAPS.md` (remove the Thanh Đa gap only if step 3 passes) and add a before/after row to `fix_before_after.csv`. Report KPI values honestly whatever they become.
6. In `REPORT_graph_routing.md` §4 (Algorithm design, "candidates considered and rejected") and in `DEFENSE_QA_vi.md`, add a short entry on Duan et al. 2025, "Breaking the Sorting Barrier for Directed Single-Source Shortest Paths" (arXiv:2504.17033): deterministic O(m log^(2/3) n) SSSP, theoretical only (no implementation or benchmarks), static weights only, single-source without point-to-point early exit; at n ≈ 16k the asymptotic gain is about log^(1/3) n ≈ 2.4× before large constants, while our p95 is already far under target, and it does not affect ETA accuracy or savings. Decision: cite, do not implement.
7. Re-grade only the lines affected (1.2, 3.5, 4.2, 4.7) in a new `SELF_GRADE_round3.md`, examiner mode, evidence-cited, ties go down.
8. Conventional commits, `git push origin feat/osm-routing`. Do not open a PR to `main`; if `demo` exists on origin, open the PR into `demo` with `docs/routing/PR_BODY.md`. Finish with a 10-line summary.
