"""Reproduce the Lab04 source archive, Git exports and complete delivery ZIP."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import subprocess
import zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
PACKAGE = ROOT / "lab04/25125051_Lab04"
SOURCE = PACKAGE / "01_source_code"
LOGS = PACKAGE / "04_git_logs"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


def manifest():
    return (SOURCE / "feature_files.txt").read_text().splitlines()


def redact_contacts(text):
    """Retain permitted noreply addresses and label every redacted contact."""
    return re.sub(
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        lambda match: (
            match[0]
            if match[0].endswith("@users.noreply.github.com")
            else "[email redacted]"
        ),
        text,
    )


def source_archive():
    paths = manifest()
    for name in paths:
        committed = subprocess.check_output(["git", "show", "HEAD:" + name], cwd=ROOT)
        if committed != (ROOT / name).read_bytes():
            raise RuntimeError(f"Commit source changes before archiving {name}")
    target = SOURCE / "source_snapshot.zip"
    subprocess.run(
        ["git", "archive", "--format=zip", f"--output={target}", "HEAD", "--", *paths],
        cwd=ROOT,
        check=True,
    )
    with zipfile.ZipFile(target) as archive:
        included = {name for name in archive.namelist() if not name.endswith("/")}
        if included != set(paths) or archive.testzip() is not None:
            raise RuntimeError("Source archive contents differ from the manifest")
    head = git("rev-parse", "HEAD").strip()
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    scope = SOURCE / "FEATURE_SCOPE.md"
    text = scope.read_text().split("\n## Source archive provenance\n", 1)[0]
    text += (
        "\n## Source archive provenance\n\n"
        f"The source snapshot was produced with `git archive` at `{head}`. "
        "The final verifier compares every listed file with the delivery HEAD. "
        "Later package and log commits may add artifacts while source bytes remain identical.\n\n"
        f"Archive SHA-256 `{digest}`. Size `{target.stat().st_size}` bytes. "
        f"The archive includes all `{len(paths)}` manifest paths.\n"
    )
    scope.write_text(text)
    print(f"Source archive {target.stat().st_size} bytes, {len(paths)} paths")


def export_logs():
    LOGS.mkdir(parents=True, exist_ok=True)
    paths = manifest()
    commands = {
        "git_log_feature_oneline.txt": ["log", "--oneline", "HEAD", "--", *paths],
        "git_log_feature_full.txt": [
            "log",
            "--stat",
            "--date=iso",
            "HEAD",
            "--",
            *paths,
        ],
        "git_log_graph_all.txt": ["log", "--graph", "--oneline", "--decorate", "--all"],
        "git_log_lab04_increment.txt": [
            "log",
            "--reverse",
            "--stat",
            "--date=iso",
            "feat/osm-routing..HEAD",
        ],
        "git_shortlog.txt": ["shortlog", "-sne", "HEAD", "--", *paths],
    }
    for filename, arguments in commands.items():
        (LOGS / filename).write_text(redact_contacts(git(*arguments)))
    commits = git("log", "--format=%H", "HEAD", "--", *paths).splitlines()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "hash",
            "author",
            "date",
            "subject",
            "files_changed",
            "insertions",
            "deletions",
        ]
    )
    for commit in commits:
        details = (
            git("show", "-s", "--format=%H%x00%an%x00%aI%x00%s", commit)
            .strip()
            .split("\0")
        )
        statistics = git(
            "show", "--format=", "--numstat", commit, "--", *paths
        ).splitlines()
        added = deleted = changed = 0
        for line in statistics:
            insertions, deletions, _ = line.split("\t", 2)
            changed += 1
            added += int(insertions) if insertions.isdigit() else 0
            deleted += int(deletions) if deletions.isdigit() else 0
        writer.writerow([*details, changed, added, deleted])
    (LOGS / "git_log_feature.csv").write_text(buffer.getvalue())
    now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(timespec="seconds")
    head = git("rev-parse", "HEAD").strip()
    info = f"""# Git log provenance

Generated at `{now}` on branch `{git("branch", "--show-current").strip()}`.
Exported HEAD is `{head}`. The subsequent `docs(lab04): export git commit logs`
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

The history export contains {len(commits)} feature commits. Source-archive provenance
and SHA-256 are recorded in `../01_source_code/FEATURE_SCOPE.md`. Package verification
reruns viewer tests, checks all commit hashes and checks the current pushed branch.
"""
    (LOGS / "LOG_INFO.md").write_text(info)
    print(
        f"Exported six logs and provenance for {len(commits)} feature commits at {head}"
    )


def delivery_zip():
    target = ROOT / "dist/25125051_Lab04.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    files = [
        path
        for path in sorted(PACKAGE.rglob("*"))
        if path.is_file()
        and "__pycache__" not in path.parts
        and ".pytest_cache" not in path.parts
    ]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            if path.stat().st_size > 50 * 1024 * 1024:
                raise RuntimeError(f"Oversized package file {path}")
            # Store metadata so fixed-width hashes preserve the ZIP checkpoint size.
            compression = (
                zipfile.ZIP_STORED
                if path.name in {"STATE.md", "VERIFICATION_REPORT.md"}
                else zipfile.ZIP_DEFLATED
            )
            archive.write(
                path, path.relative_to(PACKAGE.parent), compress_type=compression
            )
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("Delivery archive integrity failure")
    print(f"Delivery ZIP {target.stat().st_size} bytes, {len(files)} files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["source", "logs", "zip"])
    action = parser.parse_args().action
    {"source": source_archive, "logs": export_logs, "zip": delivery_zip}[action]()
