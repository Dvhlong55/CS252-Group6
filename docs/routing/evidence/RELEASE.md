# Release verification — 2026-11-01 ICT

- Repository: https://github.com/Dvhlong55/CS252-Group6
- Branch: feat/osm-routing
- Implementation, evidence and PR body pushed successfully at
  `0bc5a7855cff282bcaaacd0c2f8feabf552ebe53`.
- `git ls-remote --heads origin feat/osm-routing demo` returned that exact feature
  SHA and no demo ref. The later release-record commit changes documentation only.
- `gh pr create --base demo --head feat/osm-routing --draft ... --reviewer Dvhlong55`
  was attempted. GitHub rejected it: `Base ref must be a branch` (with missing base
  SHA/no-comparison GraphQL errors). No PR or reviewer request was created.
- The user's explicit T12 fallback is fulfilled by `docs/routing/PR_BODY.md`,
  containing the complete description, commands, API, teammate boundaries,
  measured tables, limitations and acceptance checklist.
- No main push, main commit, shared demo branch creation or merge was performed.
- The release is before the requested Thursday 2026-11-05 23:59 ICT deadline.

To open the PR later, the team must provide/create the intended demo base. Then:

```bash
gh pr create --repo Dvhlong55/CS252-Group6 --base demo --head feat/osm-routing --draft --title 'feat: Binh Thanh OSM graph and deterministic routing (M2/M8)' --body-file docs/routing/PR_BODY.md --reviewer Dvhlong55
```

Bảo's code/comprehension review and peer approval remain human responsibilities;
no automated attestation substitutes for them. Deployment remains explicitly
snapshot-based, with an approximate pilot bbox and simulated evaluation truth.

## Evidence de-duplication — 2026-11-30 (audit clean-up)

Archived snapshot folders (round0 → before_access_fix → round1 →
round2_before_refresh, in commit order 2c06742, d26e4e3, d320686, f09036e)
contained byte-identical copies of files kept elsewhere. Each removed path below
had exactly the SHA-256 of the kept path; recover any of them with
`git show 7dd1a47:docs/routing/evidence/<removed path>`. Files that reports or
benchmarks/routing/reporting.py link to were kept even when duplicated.

| Removed (identical copy) | Kept | SHA-256 |
|---|---|---|
| `before_access_fix/boundary_before_after.csv` | `boundary_before_after.csv` | `22c09856eb752fd0…` |
| `before_access_fix/infinity_vs_penalty.csv` | `infinity_vs_penalty.csv` | `60616b8d86ef48ce…` |
| `before_access_fix/monte_carlo.csv` | `monte_carlo.csv` | `f3915fc71f407303…` |
| `before_access_fix/monte_carlo_summary.csv` | `monte_carlo_summary.csv` | `8d6232e273719e86…` |
| `before_access_fix/performance_initial.json` | `performance_initial.json` | `ae49f0483822a783…` |
| `before_access_fix/quality_metrics.csv` | `round0/quality_metrics.csv` | `4f3016a7e8a988d0…` |
| `round0/infinity_vs_penalty.csv` | `infinity_vs_penalty.csv` | `60616b8d86ef48ce…` |
| `round1/boundary_before_after.csv` | `boundary_before_after.csv` | `22c09856eb752fd0…` |
| `round1/coverage_points.csv` | `before_access_fix/coverage_points.csv` | `ff2d11947a69a047…` |
| `round1/demo_manifest.csv` | `demo_manifest.csv` | `ea016a716ed80921…` |
| `round1/graph_summary.csv` | `before_access_fix/graph_summary.csv` | `f3318f9e85d2b02a…` |
| `round1/graph_tracks.csv` | `before_access_fix/graph_tracks.csv` | `c33ad55e951df56c…` |
| `round1/infinity_vs_penalty.csv` | `infinity_vs_penalty.csv` | `60616b8d86ef48ce…` |
| `round1/monte_carlo.csv` | `monte_carlo.csv` | `f3915fc71f407303…` |
| `round1/monte_carlo_summary.csv` | `monte_carlo_summary.csv` | `8d6232e273719e86…` |
| `round1/reference_examples.csv` | `reference_examples.csv` | `300816da0c6b7983…` |
| `round2_before_refresh/rank_stability.csv` | `round1/rank_stability.csv` | `d1d4017bd674bec0…` |

`scripts/` also now keeps a single generator for `data/precomputed_routes.json`:
`scripts/generate_all_routes.py` (last writer, e7e2104). The superseded
`build_clean_routes.py`, `build_flawless_routes.py` and
`rebuild_high_density_matrix.py` moved unchanged to `scripts/archive/`.
