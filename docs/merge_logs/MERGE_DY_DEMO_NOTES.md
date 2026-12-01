# Dy demo merge notes

## Checkout and baseline

The primary checkout passed `git merge --ff-only origin/demo_fix` with “Already up to date.” Its local branch was one commit ahead, at the separate flood-map feature commit `09d3a2a`, with existing edits. This merge uses a second local `demo_fix` checkout at the fetched remote tip `31fa20db57690b8fa54b64f0100085f5692bfe0a`. The source is `ffaeefed92f1766b17a9ba37e8c9578105f38c57`, with merge base `91cc9565b5ed27fbba1b613f22554f9468c7257e`.

Python 3.11 uses an isolated virtual environment and the primary checkout’s installed dependency wheels. The routing module resolves to this checkout’s `src`. Offline requirements installation succeeded, including the existing `pydantic>=2.9` requirement (installed 2.14.4). The repository’s pytest configuration excludes the live-network marker.

## Merge scope

The merge at `7f743e0d93629635081cfc3242b6d3c81320c679` had both requested parents, no conflicts and exactly the 16 expected paths (+963/−6). The baseline suite wrote four timing/safety JSON files under `docs/routing/evidence/`; only these suite-generated changes were restored in the isolated checkout.

## Consensus integration

A fresh adapter import with the real filter unavailable reproduced a `NameError` before D1 and exercised the local mock after the fix. A second check found that the bridge converted the RSS confidence to 0.90 and lost the article and reporter IDs. Replaying one article consequently verified it. Repeated copies in the history could also inflate Noisy-OR from 0.75 to 0.875. `ParsedHazardReport` now carries identity through the bridge and serialization, and the filter counts each matched source once. These are the reasons for the additional change to `models.py` beyond the 16 incoming paths.

## Updated upstream

During Step 5 the user requested the newly published `873e7f4`. A new fetch moved `origin/demo_fix` from `31fa20d` to `873e7f4b4810baac52fdca77c14d8daaae9a70bd`. `git merge --no-edit origin/demo_fix` produced `7cd37a721d09b8b6289377752ff260cc59ce0feb` without conflicts. Both upstream commits (GPS flood-map UX and QĐ11 stale-layer handling) are now ancestors. All six upstream paths, including the builder, generated HTML and new GPS test, match the upstream blobs. PRE remains the original baseline; P6 additionally compares to the updated upstream to distinguish the published UI changes.

## Evidence regeneration

All four benchmark commands ran offline with hash seed 42. The MAPE script uses hand-collected CSV data and local graphs. It recorded two exclusions for missing endpoint coordinates, so there is no numerical MAPE estimate. No ground-truth values were added. The departure script’s docstring now reflects the existing inclusive safety gate used by its scoring helper.

## Files changed from the original PRE

33 paths compared with `31fa20db57690b8fa54b64f0100085f5692bfe0a`, including the six paths published by the separate upstream GPS/QĐ11 update.

```text
build_ui.py
docs/crowd_probability/SCHEMA_SPEC.md
docs/merge_logs/CODEX_PROMPT_merge-dy-demo.md
docs/merge_logs/INVARIANTS.md
docs/merge_logs/MERGE_DY_DEMO_NOTES.md
docs/merge_logs/MERGE_DY_DEMO_STATE.md
docs/merge_logs/W9_RERUN.md
docs/merge_logs/merge_dy_demo_commands.log
docs/merge_logs/pytest_post.txt
docs/merge_logs/pytest_pre.txt
smartroute_demo.html
src/smartroute/crowd_consensus/filter.py
src/smartroute/hazard_parser/consensus_adapter.py
src/smartroute/hazard_parser/models.py
tests/benchmark/departure_time_benchmark.py
tests/benchmark/hub_benchmark.py
tests/benchmark/make_charts_w9.py
tests/benchmark/mape_gmaps.py
tests/benchmark/place_coords.csv
tests/crowd_consensus/test_rss_consensus.py
tests/evaluation_results/W9_departure_SC1.csv
tests/evaluation_results/W9_departure_SC2.csv
tests/evaluation_results/W9_departure_SC3.csv
tests/evaluation_results/W9_departure_summary.csv
tests/evaluation_results/W9_hub.csv
tests/evaluation_results/W9_mape_rows.csv
tests/evaluation_results/W9_mape_summary.csv
tests/evaluation_results/figures/W9_departure_travel_time.png
tests/test_suite/test_benchmark_w9.py
tests/test_suite/test_gps_flood_ux.py
web/static/js/map_core.js
web/static/js/user_app.js
web/static/user.html
```

## Test results

At the original PRE, pytest reported 1,052 passed. On the integrated tree it reported 1,072 passed. Both runs had zero failures, six skips, one deselection, 44 passed subtests and 102 library warnings. The six RSS tests (including the three incoming tests) passed under Pydantic 2.14.4. The eight invariant checks and full outputs are in INVARIANTS.md. The full-suite logs preserve the repository’s configured test selection. The post-suite timing/safety JSON writes were restored in the isolated checkout as for the baseline.

## Push receipt

After P1–P8 and the full suite passed, a fresh fetch found `origin/demo_fix` at `873e7f4`. The ordinary push advanced it to `477959c3cffef960b637b8974f19546bec0fa56a` (Git reported `873e7f4..477959c  demo_fix -> demo_fix`). A subsequent fetch confirmed that SHA. A documentation-only commit publishes this observed receipt and the completed step table.

After the upstream author published the original checkout’s edits, that checkout had a clean index and tracked files at 873e7f4. Its three bootstrap audit links were moved aside after verifying their inode identities, and the checkout fast-forwarded to the published merge. Pre-existing untracked work was preserved.
