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
