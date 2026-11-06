# Git log provenance

Generated at `2026-11-06T20:58:23+07:00` on branch `docs/lab04-25125051`.
Exported HEAD is `fb5259d4a575e7edecbf2d695d1c991131e42640`. The subsequent `docs(lab04): export git commit logs`
commit is intentionally absent from its own log files. The final checked commit
is recorded in `../VERIFICATION_REPORT.md` and the final delivery ZIP.

All path arguments come from `../01_source_code/feature_files.txt`, in its exact
line order. The reproducible Python entry point passes each as a separate argument,
using the commands below with `PATHS` expanded to that list.

```text
git log --oneline HEAD -- PATHS
git log --stat --date=iso HEAD -- PATHS
git log --graph --oneline --decorate --all
git log --reverse --stat --date=iso feat/osm-routing..HEAD
git shortlog -sne HEAD -- PATHS
git log --format=%H HEAD -- PATHS
git show -s --format=%H%x00%an%x00%aI%x00%s COMMIT
git show --format= --numstat COMMIT -- PATHS
```

The last three commands generate the CSV in the same order as the oneline file.
Statistics cover the feature paths changed by each commit. Binary changes count
as changed files with zero textual insertions/deletions. Private email addresses
are replaced with `[email redacted]` if encountered. GitHub noreply addresses,
names, commit hashes, dates and messages are retained.

Regenerate using the following command from the repository root.

```bash
.cache/lab04/venv/bin/python lab04/25125051_Lab04/03_development_report/evidence/build_package.py logs
```

The history export contains 47 feature commits. Source-archive provenance
and SHA-256 are recorded in `../01_source_code/FEATURE_SCOPE.md`. Package verification
reruns viewer tests, checks all commit hashes and checks the current pushed branch.
