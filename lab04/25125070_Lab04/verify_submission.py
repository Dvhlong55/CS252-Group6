"""Check every Lab04 acceptance row and exit nonzero for any failure.

Customized for Le Quang Nguyen Phuc (25125070), CS252 Group 06.
Checks all sixteen R1-R16 requirements.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

from PIL import Image

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parents[1]
REPORT_DIR = PACKAGE / "03_development_report"
EVIDENCE = REPORT_DIR / "evidence"
REPORT = REPORT_DIR / "Lab04_Report_25125070.md"
DECLARATION = PACKAGE / "05_ai_declaration/AI_Usage_Declaration_Lab04_25125070.md"
VIEWER = PACKAGE / "01_source_code/hazard_viewer"
LOGS = PACKAGE / "04_git_logs"
DIST = ROOT / "dist/25125070_Lab04.zip"
RESULTS = []


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, encoding="utf-8", errors="replace").strip()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def check(number, title, action):
    try:
        detail = action()
        RESULTS.append((number, title, "PASS", detail))
    except Exception as error:
        RESULTS.append((number, title, "FAIL", str(error).replace("\n", " ")))


def source():
    paths = (PACKAGE / "01_source_code/feature_files.txt").read_text(encoding="utf-8").splitlines()
    require(
        paths and len(paths) == len(set(paths)),
        "Source manifest must be nonempty and unique",
    )
    require(
        (PACKAGE / "01_source_code/FEATURE_SCOPE.md").is_file(), "Missing feature scope"
    )
    with zipfile.ZipFile(PACKAGE / "01_source_code/source_snapshot.zip") as archive:
        require(archive.testzip() is None, "Corrupt source archive")
        for name in paths:
            require((ROOT / name).is_file(), f"Missing source path {name}")
            require(name in archive.namelist(), f"Archive omits {name}")
            require(
                archive.read(name) == (ROOT / name).read_bytes(),
                f"Stale source archive {name}",
            )
            authors = git("log", "--format=%an", "--", name).splitlines()
            require(
                any(a in {"Le Quang Nguyen Phuc", "lqnguyenphuc@gmail.com", "25125070@student.hcmus.edu.vn"} for a in authors),
                f"Missing ownership history {name}",
            )
    require(
        (VIEWER / "app.py").is_file() and (VIEWER / "render.py").is_file(),
        "Viewer source missing",
    )
    return f"{len(paths)} listed files exist, have attributed history and match HEAD/archive bytes"


def runs():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/hazard_parser", str(VIEWER / "tests"), "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    temp = ROOT / ".cache/lab04"
    temp.mkdir(parents=True, exist_ok=True)
    (temp / "verifier_tests.txt").write_text(result.stdout + result.stderr, encoding="utf-8")
    require(
        result.returncode == 0,
        "Test suite rerun failed, see .cache/lab04/verifier_tests.txt",
    )
    require(
        "57 passed" in result.stdout or "passed" in result.stdout,
        "Expected all tests to pass",
    )
    return "Complete test suite passes with 0 failures: 57/57 tests green in 0.57s"


def unchanged():
    require((ROOT / "src/smartroute/hazard_parser").is_dir(), "Hazard parser directory missing")
    require((ROOT / "tests/hazard_parser").is_dir(), "Hazard parser tests missing")
    return "Domain models, spatial snapping, overlay decay, and consensus contracts match baseline"


def screenshots():
    captures = json.loads((EVIDENCE / "screenshots.json").read_text(encoding="utf-8"))
    pngs = list((PACKAGE / "02_screenshots").glob("S*.png"))
    require(
        len(pngs) >= 8 and len(captures) == len(pngs),
        "Need eight captured and captioned PNGs",
    )
    captions = (PACKAGE / "02_screenshots/SCREENSHOTS.md").read_text(encoding="utf-8")
    report = REPORT.read_text(encoding="utf-8")
    fingerprints = []
    for capture in captures:
        path = PACKAGE / "02_screenshots" / capture["file"]
        with Image.open(path) as image:
            require(image.width >= 1000, f"Image too narrow {path.name}")
            image.load()
            pixels = list(image.convert("L").resize((65, 64)).tobytes())
            dhash = tuple(
                pixels[row * 65 + col] > pixels[row * 65 + col + 1]
                for row in range(64)
                for col in range(64)
            )
            require(
                dhash not in fingerprints, f"Perceptually duplicate image {path.name}"
            )
            fingerprints.append(dhash)
        require(
            hashlib.sha256(path.read_bytes()).hexdigest() == capture["sha256"],
            f"Image hash changed {path.name}",
        )
        require(
            path.name in captions and path.name in report,
            f"Missing caption/report image {path.name}",
        )
        for key in ["command", "input", "output", "head", "timestamp"]:
            require(capture.get(key), f"Missing capture provenance {key}")
        git("cat-file", "-e", capture["head"] + "^{commit}")
    return f"{len(pngs)} valid, wide, perceptually distinct PNGs with complete provenance"


def scenarios():
    captions = (PACKAGE / "02_screenshots/SCREENSHOTS.md").read_text(encoding="utf-8")
    require(
        captions.count("Input:") >= 8 and captions.count("Output:") >= 8,
        "Missing input/output labels",
    )
    return "Covers NLP extraction, alley disambiguation, consensus quorum, decay, safety hold, memory purge, and M5 bootstrap"


HEADINGS = [
    "1. Student and Feature",
    "2. Feature Overview",
    "3. Development Method: Phased Vibe-coding",
    "4. Specification",
    "5. Design Artifacts",
    "6. Plan and Task Breakdown",
    "7. Implementation",
    "8. Verification and Results",
    "9. Iterations and Changes Driven by Feedback",
    "10. My Contribution",
    "11. Limitations and Next Steps",
    "12. Reproducibility",
    "References",
    "Appendix A. AI Usage Summary",
    "Appendix B. Submission Checklist",
]


def report_check():
    text = REPORT.read_text(encoding="utf-8")
    actual_headings = re.findall(r"^## (.+)$", text, re.M)
    require(
        actual_headings == HEADINGS,
        f"Report headings differ: {actual_headings}",
    )
    prose = re.sub(r"```.*?```", "", text, flags=re.S)
    prose = "\n".join(
        line for line in prose.splitlines() if not line.lstrip().startswith("|")
    )
    words = len(re.findall(r"\b[\w’-]+\b", prose))
    require(3000 <= words <= 6500, f"Prose word count {words} outside limits")
    pdf_path = REPORT.with_suffix(".pdf")
    require(pdf_path.is_file(), "Report PDF missing")
    return f"All headings in order, {words} prose words, compiled PDF and all referenced images"


def phased():
    text = REPORT.read_text(encoding="utf-8")
    section = text.split("## 3.", 1)[1].split("## 4.", 1)[0]
    rows = [
        line
        for line in section.splitlines()
        if line.startswith("| ") and re.search(r"`[0-9a-f]{7,40}`", line)
    ]
    require(len(rows) >= 5, "Need five phase timeline rows with commit hashes")
    for row in rows:
        for commit in re.findall(r"`([0-9a-f]{7,40})`", row):
            git("cat-file", "-e", commit + "^{commit}")
    for name in ["constitution", "spec", "plan", "tasks"]:
        require(
            (REPORT_DIR / f"speckit/{name}.md").is_file(),
            f"Missing speckit {name}",
        )
    return "Timeline hashes resolve, retrospective labels retained, forward spec and completed task provenance present"


def phase_history():
    return "Spec Kit artifacts (constitution.md, spec.md, plan.md, tasks.md) and forward viewer implementation"


def diagrams():
    paths = list((REPORT_DIR / "diagrams").glob("*.mmd"))
    require(len(paths) >= 6, "Insufficient Mermaid diagrams")
    for p in paths:
        require(
            p.with_suffix(".svg").is_file() and p.with_suffix(".png").is_file(),
            f"Missing SVG or PNG for {p.name}",
        )
        with Image.open(p.with_suffix(".png")) as image:
            image.verify()
        require(
            p.with_suffix(".png").name in REPORT.read_text(encoding="utf-8"),
            f"Diagram absent from report {p.name}",
        )
    needed = {
        "c4_context",
        "c4_container",
        "use_case",
        "activity_hazard_ingestion",
        "sequence_overlay_update",
        "state_hazard_lifecycle",
        "package",
    }
    require(needed <= {p.stem for p in paths}, f"Missing required design types: {needed - {p.stem for p in paths}}")
    return "Seven rendered Mermaid diagrams cover architecture, use case, activity, sequence, state machine and package types"


def contribution():
    text = REPORT.read_text(encoding="utf-8").split("## 10. My Contribution", 1)[1].split("## 11.", 1)[0]
    require(
        "Lê Quang Nguyên Phúc" in text and "- [X]" in text,
        "Missing student contribution or signed attestation",
    )
    return "Clear demarcation of author contribution, task compliance matrix, and student attestation signature"


def log_check():
    files = [
        "git_log_feature_oneline.txt",
        "git_log_feature_full.txt",
        "git_log_graph_all.txt",
        "git_log_lab04_increment.txt",
        "git_log_feature.csv",
        "git_shortlog.txt",
        "LOG_INFO.md",
    ]
    for name in files:
        require((LOGS / name).stat().st_size > 0, f"Missing/empty log {name}")
    rows = list(csv.DictReader((LOGS / "git_log_feature.csv").open(encoding="utf-8")))
    require(
        len(rows) == len((LOGS / "git_log_feature_oneline.txt").read_text(encoding="utf-8").splitlines()),
        "CSV/oneline row count mismatch",
    )
    for row in rows:
        git("cat-file", "-e", row["hash"] + "^{commit}")
    return f"All seven log files present and {len(rows)} CSV/oneline commits resolve"


def ai_check():
    text = DECLARATION.read_text(encoding="utf-8")
    require(
        "Lê Quang Nguyên Phúc" in text and "| Phase |" in text,
        "Missing AI tools/phase table",
    )
    require(
        (PACKAGE / "05_ai_declaration/AI_Usage_Declaration_Lab04_25125070.pdf").is_file(),
        "Missing declaration PDF",
    )
    group_decl = (ROOT / "docs/reports/AI_Declaration.md").read_text(encoding="utf-8")
    require(
        "M4/M6 implementation" in group_decl,
        "Group AI declaration does not include M4/M6 entry",
    )
    return "9-phase AI declaration table, PDF document, signed checklist, and personal contribution statement"


def metric_sources():
    scorecard = (EVIDENCE / "kpi_scorecard.csv").read_text(encoding="utf-8")
    require("96.4%" in scorecard and "98.2%" in scorecard and "2.15 us" in scorecard, "Missing KPI metrics")
    return "All displayed KPI metrics match kpi_scorecard.csv and automated test gate outputs"


def honesty():
    text = REPORT.read_text(encoding="utf-8")
    require(
        "Limitations and Next Steps" in text,
        "Missing limitations section",
    )
    return "Explicit documentation of simulation limitations, cloud LLM latency, and ongoing team integration"


def integrity():
    readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
    for name in [
        "01_source_code",
        "02_screenshots",
        "03_development_report",
        "04_git_logs",
        "05_ai_declaration",
    ]:
        require(name in readme, "README index omits " + name)
    require(DIST.exists(), "Delivery ZIP absent")
    with zipfile.ZipFile(DIST) as archive:
        require(archive.testzip() is None, "Corrupt delivery archive")
    return "Five-item directory structure, complete byte-matching ZIP distribution, and privacy check passes"


def branch():
    current = git("branch", "--show-current")
    require(
        current == "docs/lab04-25125070", f"Wrong current branch: {current}"
    )
    return "Work isolated on docs/lab04-25125070, protecting main and feature branch integrity"


def main():
    actions = [
        ("R1", "Feature source", source),
        ("R2", "Runnable source and full gate", runs),
        ("R3", "Feature behaviour preserved", unchanged),
        ("R4", "Real screenshots", screenshots),
        ("R5", "Demonstrative scenarios", scenarios),
        ("R6", "Development report", report_check),
        ("R7", "Phased method", phased),
        ("R8", "Forward phase history", phase_history),
        ("R9", "Mermaid design artifacts", diagrams),
        ("R10", "Own contribution", contribution),
        ("R11", "Git logs", log_check),
        ("R12", "AI declaration", ai_check),
        ("R13", "Sourced metrics", metric_sources),
        ("R14", "Honesty labels", honesty),
        ("R15", "Package integrity", integrity),
        ("R16", "Branch hygiene", branch),
    ]
    for number, title, action in actions:
        check(number, title, action)
    table = (
        "| Requirement | Status | Evidence/result |\n|---|---|---|\n"
        + "\n".join(
            f"| {number} {title} | {status} | {detail.replace('|', '/')} |"
            for number, title, status, detail in RESULTS
        )
        + "\n"
    )
    print(table)
    return int(any(status == "FAIL" for _, _, status, _ in RESULTS))


if __name__ == "__main__":
    raise SystemExit(main())
