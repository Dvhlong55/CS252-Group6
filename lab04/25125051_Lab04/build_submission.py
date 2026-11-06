"""Export the Lab04 package in the CSC10014 Policies-25A01 folder format.

Stdlib only. Run from anywhere:

    python3 lab04/25125051_Lab04/build_submission.py

Produces (the repository keeps lab04/25125051_Lab04/ as the source of truth):

    dist/<ID>_<WEEK>/README.md            AI declaration + environment + run info
    dist/<ID>_<WEEK>/Git Commit Log.md    git log --graph --all --stat (week window)
    dist/<ID>_<WEEK>/Exercise01/          copy of lab04/25125051_Lab04/
    dist/<ID>_<WEEK>_<YY>.zip             folder at the zip root

Options: --personal-repo PATH adds that repo's log section; --no-zip skips zipping.
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

# ---- Parameters -----------------------------------------------------------
STUDENT_ID = "25125051"
WEEK = "W05"  # Fridays 23:59 deadlines; Fri 6 Nov 2026 = W05. .lab04_inputs/WEEK.txt overrides.
EXERCISES = 1  # Lab04 has one task ("vibe code one feature") -> YY = 01
LOG_SINCE = "2026-10-31 00:00:00"
LOG_UNTIL = "2026-11-06 23:59:59"
ZIP_TARGET_BYTES = 19_500_000  # decimal bytes, conservative reading of Moodle "20 MB"
UPLOAD_FILE_LIMIT = 20 * 1024 * 1024
# ---------------------------------------------------------------------------

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parents[1]
VENV_PY = ROOT / ".cache/lab04/venv/bin/python"
DECLARATION_REL = "05_ai_declaration/AI_Usage_Declaration_Lab04_25125051.md"
EXCLUDE_DIRS = {"__pycache__", ".pytest_cache", ".cache", ".venv", "venv", "node_modules", "dist"}
EXCLUDE_FILES = {".DS_Store"}
EXCLUDE_SUFFIXES = {".pyc"}
LOG_COMMAND = f'git log --graph --all --stat --since="{LOG_SINCE}" --until="{LOG_UNTIL}"'

# Historical evidence copies / large figures removed from the exported
# source_snapshot.zip (not needed to build, run or test). The repository copy
# keeps the full 341-path archive.
SNAPSHOT_SLIM = [
    "docs/routing/evidence/round0/*",
    "docs/routing/evidence/round1/*",
    "docs/routing/evidence/round2_before_refresh/*",
    "docs/routing/evidence/before_access_fix/*",
    "docs/routing/evidence/F2/*",
    "docs/routing/evidence/*.png",
    "docs/routing/evidence/*.svg",
    # Raw OSM API responses (2026-11-02) used only to regenerate graphs and by the
    # offline replay test tests/routing/test_road_coverage.py::test_fresh_district_road_coverage.
    # The routing engine, CLI and viewer load the cached graphs, not these tiles.
    "data/graphs/osm_20261102/*.osm.gz",
]


def week():
    override = ROOT / ".lab04_inputs/WEEK.txt"
    if override.is_file() and override.read_text().strip():
        return override.read_text().strip(), "from .lab04_inputs/WEEK.txt"
    return WEEK, "default parameter (Friday 6 Nov 2026 = W05)"


def run(args, cwd=ROOT, check=True):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(f"{args} failed: {result.stderr.strip()}")
    return result.stdout.rstrip()


def excluded(rel: Path) -> bool:
    return (
        any(part in EXCLUDE_DIRS for part in rel.parts)
        or rel.name in EXCLUDE_FILES
        or rel.suffix in EXCLUDE_SUFFIXES
    )


def copy_package(target: Path):
    for path in sorted(PACKAGE.rglob("*")):
        rel = path.relative_to(PACKAGE)
        if path.is_dir() or excluded(rel):
            continue
        dest = target / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)


def slim_snapshot(exercise: Path, head: str):
    snapshot = exercise / "01_source_code/source_snapshot.zip"
    removed = []
    buffer = io.BytesIO()
    with zipfile.ZipFile(snapshot) as src, zipfile.ZipFile(
        buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9
    ) as dst:
        for info in src.infolist():
            data = src.read(info)
            if any(fnmatch.fnmatch(info.filename, pattern) for pattern in SNAPSHOT_SLIM):
                removed.append((info.filename, len(data), hashlib.sha256(data).hexdigest()))
                continue
            dst.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    snapshot.write_bytes(buffer.getvalue())
    lines = [
        "",
        "## Export note: files omitted from this exported snapshot",
        "",
        f"To keep the Moodle upload under 20 MB, `build_submission.py` removed {len(removed)} historical",
        "evidence copies, figures and raw OSM API tiles (not needed to build or run the feature) from this exported",
        "`source_snapshot.zip`. The repository copy of the archive is complete, and every file below is",
        f"available in the group repo https://github.com/Dvhlong55/CS252-Group6 at commit `{head}`.",
        "Without the raw `data/graphs/osm_20261102/*.osm.gz` tiles, the offline replay test",
        "`tests/routing/test_road_coverage.py::test_fresh_district_road_coverage` must be run from the group repo;",
        "every other test, the CLI and the viewer run from this snapshot.",
        "",
        "| Path | Bytes | SHA-256 |",
        "|---|---|---|",
    ]
    lines += [f"| `{name}` | {size} | `{digest}` |" for name, size, digest in removed]
    scope = exercise / "01_source_code/FEATURE_SCOPE.md"
    scope.write_text(scope.read_text().rstrip("\n") + "\n" + "\n".join(lines) + "\n")
    return removed


def environment():
    os_lines = run(["sw_vers"], check=False) or platform.platform()
    uname = run(["uname", "-a"], check=False)
    python = run([str(VENV_PY), "--version"], check=False) if VENV_PY.exists() else platform.python_version()
    packages = []
    if VENV_PY.exists():
        freeze = run([str(VENV_PY), "-m", "pip", "freeze"], check=False)
        wanted = {"osmnx", "networkx", "streamlit", "rasterio", "matplotlib", "pytest", "folium", "streamlit-folium", "pillow", "playwright", "pymupdf", "markdown"}
        for line in freeze.splitlines():
            name = re.split(r"[=@ ]", line, 1)[0].lower()
            if name in wanted:
                packages.append(line)
    node = run(["node", "--version"], check=False)
    return os_lines, uname, platform.machine(), python, packages, node


def state_value(pattern, default="see STATE.md"):
    match = re.search(pattern, (PACKAGE / "STATE.md").read_text())
    return match[1] if match else default


def readme(wk, personal):
    declaration = (PACKAGE / DECLARATION_REL).read_text()
    os_lines, uname, arch, python, packages, node = environment()
    branch = run(["git", "branch", "--show-current"])
    head = run(["git", "rev-parse", "HEAD"])
    rrow = []
    vr = (PACKAGE / "VERIFICATION_REPORT.md").read_text()
    for number, status in re.findall(r"^\| (R\d+) [^|]+\| (PASS|FAIL) \|", vr, re.M):
        rrow.append(f"{number} {status}")
    today = dt.datetime.now().astimezone().strftime("%d %B %Y")
    personal_line = (
        f"`{personal['remote']}` (private), folder `{STUDENT_ID}_{wk}/`, commit `{personal['commit']}`"
        if personal and personal.get("commit")
        else "https://github.com/ntbaoheyhey/CS252-Personal (private) — see STATE.md for the push status / manual commands"
    )
    contents = f"""# {STUDENT_ID} — Nguyễn Thái Bảo — Lab04 ({wk}): From Spec to Code

CSC10014 Computational Thinking, class 25A01, group CS252-06. Generated {today}.

## Submission contents

Completed exercises: {EXERCISES} (Lab04 has one task: vibe-code one feature).

| Lab04 item | Path inside this folder |
|---|---|
| 1. Source code | `Exercise01/01_source_code/` (`FEATURE_SCOPE.md`, `feature_files.txt`, `source_snapshot.zip`, `route_demo_viewer/`) |
| 2. Screenshots | `Exercise01/02_screenshots/` (S00–S08 PNGs, captions in `SCREENSHOTS.md`) |
| 3. Development report | `Exercise01/03_development_report/Lab04_Report_25125051.md` and `.pdf` |
| 4. Git commit logs | `Exercise01/04_git_logs/` (detailed feature logs) and `Git Commit Log.md` (this week) |
| 5. AI usage declaration | below, and `Exercise01/05_ai_declaration/` (`.md` and `.pdf`) |

## AI Usage Declaration

The same declaration is also provided as Markdown and PDF in `Exercise01/05_ai_declaration/`.

<!-- DECLARATION_START -->
{declaration}<!-- DECLARATION_END -->

## Environment

Captured on the student's machine when this folder was generated.

```text
{os_lines}
{uname}
CPU architecture: {arch}
{python}
Node.js {node or "not installed"} (used only to render Mermaid diagrams)
```

Key Python packages (`pip freeze`, filtered):

```text
{chr(10).join(packages) or "virtualenv not found"}
```

## Install and run

Run from the root of a clone of the group repository (branch `{branch}`), or of the extracted `Exercise01/01_source_code/source_snapshot.zip`. The virtualenv is intentionally not included in this submission.

```bash
python3.11 -m venv .cache/lab04/venv
.cache/lab04/venv/bin/python -m pip install -r requirements.txt -e .
.cache/lab04/venv/bin/python -m pip install -r lab04/25125051_Lab04/01_source_code/route_demo_viewer/requirements-viewer.txt
# Route Demo Viewer (S00, S03-S07), then open http://localhost:8504
.cache/lab04/venv/bin/python -m streamlit run lab04/25125051_Lab04/01_source_code/route_demo_viewer/app.py --server.headless=true --server.port=8504 --browser.gatherUsageStats=false
# CLI demos (S01, S02)
.cache/lab04/venv/bin/python -m smartroute.routing.cli --from 366419346 --to 14086099584 --vehicle SCOOTER_AUTO --depart 2026-11-06T17:30:00+07:00 --model V3 --algorithm astar --flood-edge 366419346:12437015526:0 --depth 0.30
.cache/lab04/venv/bin/python -m smartroute.routing.cli --from 366419346 --to 14086099584 --vehicle SUV --depart 2026-11-06T17:30:00+07:00 --model V3 --algorithm astar --flood-edge 366419346:12437015526:0 --depth 0.30
# Tests (S08) and package checks
.cache/lab04/venv/bin/python -m pytest lab04/25125051_Lab04/01_source_code/route_demo_viewer/tests -q
.cache/lab04/venv/bin/python lab04/25125051_Lab04/03_development_report/evidence/run_r2_gate.py
.cache/lab04/venv/bin/python lab04/25125051_Lab04/verify_submission.py
# Rebuild this policy-format folder and zip
python3 lab04/25125051_Lab04/build_submission.py
```

## Repositories

- Personal private repository for this week: {personal_line}.
- Group repository: https://github.com/Dvhlong55/CS252-Group6, branch `{branch}`, HEAD `{head}` when this folder was generated.
- Assigned team task: `878a5c6` (`docs/logbooks/task_assignment_code_demo.md`, feature `feat/osm-routing` → `demo`).
- Team PR #4 `feat/osm-routing` → `demo`: open draft awaiting team review and integration (https://github.com/Dvhlong55/CS252-Group6/pull/4).
- PR #3 is the personal Lab04 package, titled [DO NOT MERGE]; it is not meant to be merged (https://github.com/Dvhlong55/CS252-Group6/pull/3).

## Other information

- Lab04 acceptance checks (`verify_submission.py`, last recorded run): {", ".join(rrow) or "see VERIFICATION_REPORT.md"}. Details in `Exercise01/VERIFICATION_REPORT.md`.
- Full report: `Exercise01/03_development_report/Lab04_Report_25125051.pdf`.
- SmartRoute ETA, flood and closure results are simulations on real cached OpenStreetMap roads; they are not field measurements.
"""
    return contents


def commit_log(wk, personal):
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    branch = run(["git", "branch", "--show-current"])
    log = run(["git", "log", "--graph", "--all", "--stat", f"--since={LOG_SINCE}", f"--until={LOG_UNTIL}"])
    text = f"""# Git Commit Log — {STUDENT_ID} {wk}

Command: `{LOG_COMMAND}`

Repository: https://github.com/Dvhlong55/CS252-Group6 (group repo), current branch `{branch}`. Generated {now}.

The detailed per-feature logs are in `Exercise01/04_git_logs/`.

```text
{log}
```
"""
    if personal and personal.get("path"):
        plog = run(["git", "log", "--graph", "--all", "--stat", f"--since={LOG_SINCE}", f"--until={LOG_UNTIL}"], cwd=personal["path"])
        if plog:
            text += f"""
## Personal private repository

Command: `{LOG_COMMAND}`

Repository: {personal.get('remote', personal['path'])}.

```text
{plog}
```
"""
    return text


def build_zip(folder: Path, target: Path):
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(folder.parent))
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("Corrupt submission zip")


def personal_info(path):
    if not path:
        return None
    path = Path(path).resolve()
    return {
        "path": path,
        "remote": run(["git", "remote", "get-url", "origin"], cwd=path, check=False),
        "commit": run(["git", "log", "-1", "--format=%H", "--", f"{STUDENT_ID}_{week()[0]}"], cwd=path, check=False),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--personal-repo")
    parser.add_argument("--no-zip", action="store_true")
    args = parser.parse_args()
    wk, why = week()
    personal = personal_info(args.personal_repo)
    dist = ROOT / "dist"
    folder = dist / f"{STUDENT_ID}_{wk}"
    if folder.exists():
        shutil.rmtree(folder)
    exercise = folder / "Exercise01"
    copy_package(exercise)
    head = run(["git", "rev-parse", "HEAD"])
    removed = slim_snapshot(exercise, head)
    (folder / "README.md").write_text(readme(wk, personal))
    (folder / "Git Commit Log.md").write_text(commit_log(wk, personal))
    summary = {"week": wk, "week_source": why, "folder": str(folder.relative_to(ROOT)), "snapshot_removed": len(removed)}
    if not args.no_zip:
        target = dist / f"{STUDENT_ID}_{wk}_{EXERCISES:02}.zip"
        build_zip(folder, target)
        size = target.stat().st_size
        summary.update(zip=str(target.relative_to(ROOT)), zip_bytes=size)
        if size > ZIP_TARGET_BYTES:
            raise SystemExit(f"Zip {size} bytes exceeds the 19.5 MB target; slim further or split with zip -s 19m")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
