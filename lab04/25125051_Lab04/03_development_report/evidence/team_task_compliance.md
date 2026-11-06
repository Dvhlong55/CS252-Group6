# Team task compliance - 6 November 2026

The team lead assigned this sprint task in commit `878a5c6` on 3 November 2026. This audit distinguishes implemented routing capabilities, integration readiness and delivery history. The table records the completed addendum, with the initial PR query retained in the history evidence. [Assigned task](https://github.com/Dvhlong55/CS252-Group6/blob/878a5c6deac16275b5e193a322a35d1037e2122d/docs/logbooks/task_assignment_code_demo.md)

| Requirement | Status | Evidence path/hash |
|---|---|---|
| OSMnx graph loader restricted to the Bình Thạnh pilot | MET | `graph_builder.py` loads the GADM district polygon and explicit 400 m acquisition mask, downloads that polygon and truncates before simplification. Metadata records a 20.6974 km² district, G-B with 9,654 nodes / 21,928 edges and G-A with 3,160 / 6,979. These artifacts establish bounded pilot acquisition. [Builder](../../../../src/smartroute/routing/graph_builder.py) [Boundary](../../../../src/smartroute/routing/boundary.py) [G-B metadata](../../../../data/graphs/binh_thanh.meta.json) [G-A metadata](../../../../data/graphs/binh_thanh_drive.meta.json) |
| Deterministic A* and Dijkstra | MET | `search.py` implements both algorithms with sorted neighbor/key traversal and deterministic priority tuples. `test_determinism_and_ties` and the oracle tests exercise these contracts. [Search](../../../../src/smartroute/routing/search.py) [Tests](../../../../tests/routing/test_search.py) |
| Route selection responds to increased costs and excludes forbidden edges | MET | Finite penalties enter total-cost minimization. Infinite costs are skipped during relaxation. Flood/closure tests exercise both cases. Each retained 500-case safety sweep records zero model-input violations. [Costs](../../../../src/smartroute/routing/costs.py) [Search](../../../../src/smartroute/routing/search.py) [Snapshot sweep](../../../../docs/routing/evidence/safety_sweep.json) [Temporal sweep](../../../../docs/routing/evidence/safety_sweep_td.json) |
| Router supports dynamic edge weights | MET | Search evaluates the cost callable at estimated arrival time. Snapshot and FIFO temporal modes have explicit assumptions and tests for arrival-time routing, flooding and recession. [Search](../../../../src/smartroute/routing/search.py) [Temporal mode](../../../../src/smartroute/routing/temporal.py) [Temporal tests](../../../../tests/routing/test_temporal.py) |
| Team W(e,t), Webster and validated Delta Overlay interfaces | PARTIAL | `adapters.py` exposes W_eff, signal_delay, overlay and H_SAFE bindings, with tests using reference/mock modules. The task requires Dũng to import Đức Toàn's webster_delay and Phúc's hazards to pass Duy's P7 filter. End-to-end execution with those actual teammate modules still needs integration evidence. [Adapters](../../../../src/smartroute/routing/adapters.py) [Contract](../../../../docs/routing/INTEGRATION.md) [Adapter tests](../../../../tests/routing/test_costs.py) |
| Team implementation on the assigned feat/osm-routing branch | MET | The pre-addendum remote branch ended at `dcabf06` and contains the 39 feature commits listed in the retained history. The authorized three-file gate fix is pushed as `0cc9ec8`. Personal Lab04 documentation uses its separately requested coursework branch. [Branch/history evidence](team_task_history.json) |
| Conventional feat/test/fix/docs/perf/chore commit prefixes | MET | All 39 pre-addendum feature commits and the subsequent `0cc9ec8` fix match the accepted conventional prefix pattern, giving 40/40 or 100%. Both audit ranges are recorded. [Initial audit](team_task_history.json) [Post-transfer audit](team_pr_status.json) |
| Complete and push by Thursday 5 November, 23:59 ICT | PARTIAL | Feature commit times run from `f28450c` on 1 November at 12:51:06 ICT to `dcabf06` on 3 November at 15:54:11 ICT. GitHub PushEvent `26036975919` independently confirms `08338a9` reached the feature branch on 3 November at 15:53:13 ICT. The retrieved events provide that functional-delivery receipt, while the exact push time of the final normalization commit needs separate evidence. The strict gate-policy repair and missing PR are completed in the 6 November follow-up. [Commit times and server push events](team_task_history.json) |
| Preserve main and avoid direct work there | MET | `origin/main` resolves to `878a5c6`. Its history after 21 October contains one commit by `Dvhlong55` and zero commits by `ntbaoheyhey`. The before-run remote refs and full queried rows are retained. [Main history and refs](team_task_history.json) |
| Feature PR targets demo for team review | MET | The initial authenticated query returned an empty list. Draft PR #4 was then opened on 6 November 2026 from `feat/osm-routing` into `demo`, after the feature-branch gate passed. It awaits team review. [Team PR](https://github.com/Dvhlong55/CS252-Group6/pull/4) [PR metadata](team_pr_status.json) [Feature gate](team_feature_gate.txt) |

Final totals are **8 MET, 2 PARTIAL and 0 NOT MET**. The initial audit recorded 7 MET, 2 PARTIAL and 1 NOT MET before draft PR #4 was opened. MET records the specific evidence in each row. Personal code review, contribution confirmation and signature await Bảo.

## Reproduction

```bash
git show 878a5c6:docs/logbooks/task_assignment_code_demo.md
git log --reverse --format='%H %an %aI %cI %s' origin/main..dcabf06
git log origin/main --since='2026-10-21T23:59:59+07:00' --format='%H %an %aI %cI %s'
git ls-remote --heads origin main demo feat/osm-routing docs/lab04-25125051
gh api 'repos/Dvhlong55/CS252-Group6/events?per_page=100'
gh pr list --repo Dvhlong55/CS252-Group6 --state all --head feat/osm-routing
```
