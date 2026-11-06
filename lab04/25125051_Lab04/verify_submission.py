"""Check every Lab04 acceptance row and exit nonzero for any failure.

Run from the repository root using the environment documented in README.md.
The checker preserves failing gates and never changes tests or acceptance limits.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pymupdf
from PIL import Image

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parents[1]
REPORT_DIR = PACKAGE / "03_development_report"
EVIDENCE = REPORT_DIR / "evidence"
REPORT = REPORT_DIR / "Lab04_Report_25125051.md"
DECLARATION = PACKAGE / "05_ai_declaration/AI_Usage_Declaration_Lab04_25125051.md"
VIEWER = PACKAGE / "01_source_code/route_demo_viewer"
LOGS = PACKAGE / "04_git_logs"
DIST = ROOT / "dist/25125051_Lab04.zip"
R2_FIX_COMMIT = "d686502"
RESULTS = []


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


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
    paths = (PACKAGE / "01_source_code/feature_files.txt").read_text().splitlines()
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
                any(author in {"ntbaoheyhey", "Nguyen Thai Bao"} for author in authors),
                f"Missing ownership history {name}",
            )
            committed = subprocess.check_output(
                ["git", "show", "HEAD:" + name], cwd=ROOT
            )
            require(committed == archive.read(name), f"Source differs from HEAD {name}")
    require(
        (VIEWER / "app.py").is_file() and (VIEWER / "render.py").is_file(),
        "Viewer source missing",
    )
    return f"{len(paths)} listed files exist, have attributed history and match HEAD/archive bytes"


def runs():
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(VIEWER / "tests"), "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    temp = ROOT / ".cache/lab04"
    temp.mkdir(parents=True, exist_ok=True)
    (temp / "verifier_viewer_tests.txt").write_text(result.stdout + result.stderr)
    require(
        result.returncode == 0,
        "Viewer test rerun failed, see .cache/lab04/verifier_viewer_tests.txt",
    )
    gate = (EVIDENCE / "final_routing_gate.txt").read_text()
    require(not re.search(r"EXIT=[1-9]", gate), "Routing gate command returned nonzero")
    require(
        re.search(r"^PASS; elapsed_s=", gate, flags=re.M),
        "Strict routing gate lacks a final PASS, see final_routing_gate.txt",
    )
    provenance = json.loads((EVIDENCE / "r2_gate_provenance.json").read_text())
    require(provenance["gate_exit"] == 0, "Routing gate process returned nonzero")
    require(
        hashlib.sha256(gate.encode()).hexdigest() == provenance["gate_log_sha256"],
        "Routing gate log differs from the recorded execution",
    )
    for name in [
        "benchmarks/routing/quality_gate.py",
        "tests/routing/test_quality_gate_scope.py",
    ]:
        require(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            == provenance["overlay_sha256"][name],
            "Gate execution predates the current checked file " + name,
        )
    return (
        "A stale scope list omitted six committed FABDEM/declaration paths. "
        "The fix adds exactly those paths with original thresholds preserved. "
        "Full gate exit 0 and rerun viewer tests pass. "
        "[Fix d686502](https://github.com/Dvhlong55/CS252-Group6/commit/"
        "d6865027517ed8e10030ff17643da1b7879e37bf)"
    )


def unchanged():
    require(
        not git("diff", "feat/osm-routing", "--", "src/smartroute/routing"),
        "Routing source changed",
    )
    require(
        not git(
            "diff",
            "feat/osm-routing",
            "--",
            "benchmarks/routing/truth_params.yaml",
            "tests/routing/golden",
        ),
        "Frozen truth/goldens changed",
    )
    gate_path = "benchmarks/routing/quality_gate.py"
    authorized_gate = subprocess.check_output(
        ["git", "show", R2_FIX_COMMIT + ":" + gate_path], cwd=ROOT
    )
    require(
        (ROOT / gate_path).read_bytes() == authorized_gate,
        "Gate differs from the exact authorized six-path R2 reconciliation",
    )
    return "Routing source, truth and goldens match baseline. Gate matches exact authorized R2 fix d686502"


def screenshots():
    captures = json.loads((EVIDENCE / "screenshots.json").read_text())
    pngs = list((PACKAGE / "02_screenshots").glob("S*.png"))
    require(
        len(pngs) >= 8 and len(captures) == len(pngs),
        "Need eight captured and captioned PNGs",
    )
    captions = (PACKAGE / "02_screenshots/SCREENSHOTS.md").read_text()
    report = REPORT.read_text()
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
    return (
        f"{len(pngs)} valid, wide, perceptually distinct PNGs with complete provenance"
    )


def scenarios():
    scooter = json.loads((EVIDENCE / "viewer_flood_scooter.json").read_text())
    suv = json.loads((EVIDENCE / "viewer_flood_suv.json").read_text())
    closed = json.loads((EVIDENCE / "viewer_closure.json").read_text())
    edge = "366419346:12437015526:0"
    for key in ["origin", "destination", "depth_m", "depart_at", "model", "algorithm"]:
        require(
            scooter["input"][key] == suv["input"][key], f"Vehicle pair changes {key}"
        )
    require(
        edge not in scooter["result"]["edges"] and edge in suv["result"]["edges"],
        "Flood pair fails edge assertion",
    )
    require(
        suv["result"]["objective_cost"] <= scooter["result"]["objective_cost"],
        "SUV cost exceeds scooter preset",
    )
    require(edge not in closed["result"]["edges"], "Closed edge returned")
    captions = (PACKAGE / "02_screenshots/SCREENSHOTS.md").read_text()
    require(
        captions.count("Input:") >= 8 and captions.count("Output:") >= 8,
        "Missing input/output labels",
    )
    for p in EVIDENCE.glob("viewer_*.json"):
        payload = json.loads(p.read_text())
        require(
            payload.get("blocked_external_requests") == [],
            f"External network request in {p.name}",
        )
        require(payload["warm_render_s"] < 5, f"Warm render exceeds limit in {p.name}")
    return "Same-input flood pair, closure exclusion, offline browser captures and warm timing assertions pass"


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
    text = REPORT.read_text()
    require(
        re.findall(r"^## (.+)$", text, re.M) == HEADINGS,
        "Report headings differ or are out of order",
    )
    prose = re.sub(r"```.*?```", "", text, flags=re.S)
    prose = "\n".join(
        line for line in prose.splitlines() if not line.lstrip().startswith("|")
    )
    words = len(re.findall(r"\b[\w’-]+\b", prose))
    require(3000 <= words <= 6000, f"Prose word count {words} outside limits")
    with pymupdf.open(REPORT.with_suffix(".pdf")) as pdf:
        require(len(pdf) >= 8, "Report PDF has fewer than eight pages")
        images = sum(len(page.get_images()) for page in pdf)
        expected = len(re.findall(r"!\[[^\]]*\]\(", text))
        require(images >= expected, "Report PDF omits referenced images")
        require(
            "Nguyễn Thái Bảo" in "".join(page.get_text() for page in pdf),
            "Student name missing from PDF text",
        )
        pages = len(pdf)
    return f"All headings in order, {words} prose words, {pages} PDF pages and all referenced images"


def phased():
    text = REPORT.read_text()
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
    for name in ["spec", "plan", "tasks"]:
        require(
            (REPORT_DIR / f"speckit/viewer/{name}.md").is_file(),
            f"Missing viewer {name}",
        )
    for p in (REPORT_DIR / "speckit/m2m8").glob("*.md"):
        require(
            p.read_text().startswith(
                "> Reconstructed retrospectively on 2026-11-06 from"
            ),
            f"Retrospective label missing {p.name}",
        )
    spec = (REPORT_DIR / "speckit/viewer/spec.md").read_text()
    require(
        spec.count("### User Story") >= 3
        and len(set(re.findall(r"FR-\d+", spec))) >= 8
        and len(set(re.findall(r"SC-\d+", spec))) >= 4,
        "Specification minimums unmet",
    )
    tasks = (REPORT_DIR / "speckit/viewer/tasks.md").read_text()
    items = re.findall(r"^- \[x\] T\d+.*$", tasks, re.M)
    require(
        len(items) >= 10 and not re.search(r"^- \[ \] T", tasks, re.M),
        "Incomplete viewer task list",
    )
    for item in items:
        require(
            "lab04/" in item and re.search(r"`[0-9a-f]{7,40}`", item),
            "Task lacks path or commit",
        )
    return "Timeline hashes resolve, retrospective labels retained, forward spec and completed task provenance present"


def phase_history():
    history = git("log", "--reverse", "--format=%s", "--", "lab04/").splitlines()
    needles = ["constitution and spec", "implementation plan", "task breakdown"]
    positions = [next(i for i, s in enumerate(history) if n in s) for n in needles]
    implementation = next(
        i
        for i, s in enumerate(history)
        if s.startswith(("test(lab04):", "feat(lab04):"))
    )
    require(
        positions == sorted(positions) and positions[-1] < implementation,
        "Phase history order violated",
    )
    commits = git("rev-list", "feat/osm-routing..HEAD").splitlines()
    for commit in commits:
        message = git("show", "-s", "--format=%B", commit)
        require("Lab04: 25125051" in message, f"Missing trailer {commit}")
    return "Constitution/spec → plan → tasks → tests/implementation, with required commit trailers"


def diagrams():
    paths = list((REPORT_DIR / "diagrams").glob("*.mmd"))
    require(len(paths) >= 6, "Insufficient Mermaid diagrams")
    for p in paths:
        require(
            p.with_suffix(".svg").is_file()
            and "<svg" in p.with_suffix(".svg").read_text(),
            f"Missing SVG {p.name}",
        )
        with Image.open(p.with_suffix(".png")) as image:
            image.verify()
        require(
            p.with_suffix(".png").name in REPORT.read_text(),
            f"Diagram absent from report {p.name}",
        )
    needed = {
        "c4_context",
        "c4_container",
        "use_case",
        "activity_plan_route",
        "sequence_viewer",
        "state_route_status",
        "package",
    }
    require(needed <= {p.stem for p in paths}, "Missing required design types")
    return "Seven rendered Mermaid diagrams cover architecture, use case, activity, sequence, state machine and package types"


def contribution():
    text = (
        REPORT.read_text().split("## 10. My Contribution", 1)[1].split("## 11.", 1)[0]
    )
    # Accept either the original pending bullets or the student's own completed
    # statement (added by the student on 2026-11-06); the unticked checklist and
    # the completion marker must still be present in both cases.
    student_statement = "Student statement (Nguyễn Thái Bảo" in text
    require(
        "TO BE COMPLETED BY NGUYỄN THÁI BẢO" in text
        and "- [ ]" in text
        and ("[TO CONFIRM BY BẢO]" in text or student_statement),
        "Missing contribution confirmation/checklist",
    )
    require(
        not re.search(
            r"reviewed by Bảo|Bảo (?:has )?reviewed (?:the )?code", text, re.I
        ),
        "Unqualified human review claim",
    )
    if student_statement:
        return "Contribution separates attributed direction, generated work and the student's own completed statement"
    return "Contribution separates attributed direction, generated work and pending personal attestation"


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
    rows = list(csv.DictReader((LOGS / "git_log_feature.csv").open()))
    require(
        len(rows)
        == len((LOGS / "git_log_feature_oneline.txt").read_text().splitlines()),
        "CSV/oneline row count mismatch",
    )
    for row in rows:
        git("cat-file", "-e", row["hash"] + "^{commit}")
    return f"All seven log files present and {len(rows)} CSV/oneline commits resolve"


def ai_check():
    text = DECLARATION.read_text()
    require(
        "Codex" in text and "Claude" in text and "| Phase |" in text,
        "Missing AI tools/phase table",
    )
    # Accept either the original blank attestation or a student-completed one
    # (review line, every checklist box ticked, name, signature and date filled).
    blank = "Signature __________________" in text and "Human review pending" in text
    section3 = text.split("## 3. Statement of responsibility", 1)[-1]
    signed = (
        re.search(r"\*\*Reviewed by .+ on \d{2}/\d{2}/\d{4}\.\*\*", text) is not None
        and "- [ ]" not in section3
        and section3.count("- [X]") + section3.count("- [x]") >= 7
        and re.search(r"^Student name [^_\s].*$", section3, re.M) is not None
        and re.search(r"^Signature [^_\s].*$", section3, re.M) is not None
        and re.search(r"^Date \d{2}/\d{2}/\d{4}\s*$", section3, re.M) is not None
    )
    require(blank or signed, "Missing blank signature or completed student attestation")
    with pymupdf.open(DECLARATION.with_suffix(".pdf")) as pdf:
        require(len(pdf) > 0, "Empty AI PDF")
    metadata = json.loads((EVIDENCE / "run_metadata.json").read_text())
    original = subprocess.check_output(
        ["git", "show", metadata["baseline"] + ":docs/reports/AI_Declaration.md"],
        cwd=ROOT,
    )
    current = (ROOT / "docs/reports/AI_Declaration.md").read_bytes()
    require(current.startswith(original), "Earlier group declaration text changed")
    require(
        b"Lab04 package" in current[len(original) :], "Group declaration append missing"
    )
    status = "student-signed attestation" if signed else "blank signature"
    return f"Per-phase Codex/Claude declaration, PDF, {status} and append-only group entry verified"


def metric_sources():
    section = (
        REPORT.read_text()
        .split("## 8. Verification and Results", 1)[1]
        .split("## 10. My Contribution", 1)[0]
    )
    previous = []
    checked = []
    errors = []
    for block in section.split("\n\n"):
        links = re.findall(r"(?<!!)\[[^\]]*\]\(([^)]+)\)", block)
        sources = [(REPORT_DIR / p).resolve() for p in links if "://" not in p]
        if sources:
            previous = sources
        values = re.findall(
            r"(?<![\w.])([0-9][\d,]*(?:\.\d+)?)\s*(?:offline\s+|performance\s+)?(%|ms|tests|nodes|edges)(?!\w)",
            block,
        )
        if not values:
            continue
        evidence = []
        for p in sources or previous:
            if p.is_file():
                evidence.append(p.read_text(errors="replace"))
        corpus = "\n".join(evidence)
        numbers = [
            float(n.replace(",", ""))
            for n in re.findall(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?![\w.])", corpus)
        ]
        for value, unit in values:
            number = float(value.replace(",", ""))
            decimals = len(value.split(".")[-1]) if "." in value else 0
            tolerance = 0.51 * 10 ** (-decimals) if decimals else 0
            if not any(abs(number - n) <= tolerance for n in numbers):
                errors.append(f"{value} {unit}")
            checked.append(f"{value} {unit}")
    require(
        not errors, "Unsourced metrics in report sections 8-9: " + ", ".join(errors)
    )
    require(
        len(checked) >= 20,
        "Metric scan failed to extract expected reported measurements",
    )
    return f"{len(checked)} displayed metric values match cited evidence within displayed rounding"


def honesty():
    text = REPORT.read_text()
    require(
        "NOT MET" in text
        and "MAPE, simulation" in text
        and "saving, simulation" in text,
        "Missing simulated NOT MET KPI labels",
    )
    for line in text.splitlines():
        if line.startswith("|") and any(
            word in line
            for word in ["ETA MAPE", "Travel-time saving", "Critical trips"]
        ):
            require("simulation" in line.lower(), "Simulated KPI lacks row-local label")
    return "Simulation labels and original unmet MAPE/saving targets retained"


def secret_hits(name, data):
    try:
        text = data.decode("utf8")
    except UnicodeError:
        return []
    issues = []
    for pattern in [
        r"\bsk-[A-Za-z0-9_-]{20,}",
        r"\bghp_[A-Za-z0-9]{20,}",
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        r"(?i)(?:password|token)\s*[=:]\s*['\"][A-Za-z0-9_/-]{24,}['\"]",
    ]:
        if re.search(pattern, text):
            issues.append(name + " credential pattern")
    for address in re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text):
        if address.endswith("@users.noreply.github.com") or address.endswith(
            (".png", ".svg", ".jpg")
        ):
            continue
        issues.append(name + " personal/contact email")
    return issues


def integrity():
    readme = (PACKAGE / "README.md").read_text()
    for name in [
        "01_source_code",
        "02_screenshots",
        "03_development_report",
        "04_git_logs",
        "05_ai_declaration",
    ]:
        require(name in readme, "README index omits " + name)
    require(DIST.exists(), "Delivery ZIP absent")
    expected = []
    issues = []
    for p in PACKAGE.rglob("*"):
        if not p.is_file() or "__pycache__" in p.parts or ".pytest_cache" in p.parts:
            continue
        require(p.stat().st_size <= 50 * 1024 * 1024, "Oversized file " + str(p))
        name = str(p.relative_to(PACKAGE.parent))
        expected.append(name)
        issues.extend(secret_hits(name, p.read_bytes()))
        if p.suffix == ".zip":
            with zipfile.ZipFile(p) as nested:
                for member in nested.namelist():
                    issues.extend(secret_hits(member, nested.read(member)))
    with zipfile.ZipFile(DIST) as archive:
        require(archive.testzip() is None, "Corrupt delivery archive")
        require(
            set(expected) == set(archive.namelist()),
            "Delivery ZIP file set differs from complete package",
        )
        for name in expected:
            path = PACKAGE.parent / name
            require(
                archive.read(name) == path.read_bytes(),
                "Stale delivery ZIP entry " + name,
            )
    require(not issues, "Privacy/secret scan: " + ", ".join(issues[:8]))
    return "Five-item index, complete byte-matching ZIP, size limits and recursive privacy/credential checks pass"


def branch():
    require(
        git("branch", "--show-current") == "docs/lab04-25125051", "Wrong current branch"
    )
    before = dict(
        (line.split()[1], line.split()[0])
        for line in (EVIDENCE / "refs_before.txt").read_text().splitlines()
    )
    for ref in ["refs/heads/main", "refs/heads/demo"]:
        if ref in before:
            require(
                git("rev-parse", ref) == before[ref],
                "Local protected branch changed " + ref,
            )
    remote = git(
        "ls-remote", "--heads", "origin", "main", "demo", "docs/lab04-25125051"
    )
    refs = {line.split()[1]: line.split()[0] for line in remote.splitlines()}
    for line in (EVIDENCE / "remote_refs_before.txt").read_text().splitlines():
        commit, ref = line.split()
        require(refs.get(ref) == commit, "Remote protected branch changed " + ref)
    require(
        refs.get("refs/heads/docs/lab04-25125051") == git("rev-parse", "HEAD"),
        "Current Lab04 HEAD has not been pushed",
    )
    return "Required branch pushed at HEAD, local and remote main/demo refs preserved"


# ---- Course Policies-25A01 export checks (P-a .. P-i) ----------------------
import build_submission as policy  # noqa: E402  (stdlib-only sibling module)

POLICY_WEEK = policy.week()[0]
POLICY_DIR = ROOT / "dist" / f"{policy.STUDENT_ID}_{POLICY_WEEK}"
POLICY_ZIP_RE = r"^\d{8}_W\d{2}_\d{2}\.zip$"
PERSONAL_DEADLINE = "2026-11-06T23:59:00+07:00"


def policy_uploads():
    dist = ROOT / "dist"
    base = f"{policy.STUDENT_ID}_{POLICY_WEEK}_{policy.EXERCISES:02}"
    return sorted(p for p in dist.glob(base + ".*") if re.fullmatch(r"\.(zip|z\d\d)", p.suffix))


def p_layout():
    names = sorted(p.name for p in POLICY_DIR.iterdir())
    require(names == ["Exercise01", "Git Commit Log.md", "README.md"], f"Export root is {names}")
    require((POLICY_DIR / "Exercise01").is_dir(), "Exercise01 is not a folder")
    return f"{POLICY_DIR.name}/ holds exactly README.md, Git Commit Log.md, Exercise01/"


def p_readme():
    text = (POLICY_DIR / "README.md").read_text()
    headings = ["## Submission contents", "## AI Usage Declaration", "## Environment", "## Install and run", "## Repositories", "## Other information"]
    positions = [text.find(h) for h in headings]
    require(all(i >= 0 for i in positions) and positions == sorted(positions), "README headings missing or out of order")
    require(text.startswith(f"# {policy.STUDENT_ID} — Nguyễn Thái Bảo — Lab04 ({POLICY_WEEK})"), "README title")
    embedded = text.split("<!-- DECLARATION_START -->\n", 1)[1].split("<!-- DECLARATION_END -->", 1)[0]
    require(embedded.encode() == DECLARATION.read_bytes(), "Embedded declaration differs from source")
    return "README headings in order; embedded AI declaration byte-equal to the source file"


def p_gitlog():
    text = (POLICY_DIR / "Git Commit Log.md").read_text()
    require(policy.LOG_COMMAND in text, "Exact git log command missing")
    commits = re.findall(r"commit [0-9a-f]{40}", text)
    require(len(commits) >= 1, "No commit in the week window")
    return f"Exact command present, {len(commits)} commits in the week window"


def p_report():
    ex = POLICY_DIR / "Exercise01"
    md = ex / "03_development_report/Lab04_Report_25125051.md"
    pdf_path = md.with_suffix(".pdf")
    require(md.is_file() and pdf_path.is_file(), "Report .md/.pdf missing in export")
    expected = len(re.findall(r"!\[[^\]]*\]\(", md.read_text()))
    with pymupdf.open(pdf_path) as pdf:
        images = sum(len(page.get_images()) for page in pdf)
    require(images >= expected, f"PDF embeds {images} of {expected} images")
    return f"Report .md and .pdf present; PDF embeds {images}/{expected} referenced images"


def p_artefacts():
    bad = [
        str(p.relative_to(POLICY_DIR))
        for p in POLICY_DIR.rglob("*")
        if policy.excluded(p.relative_to(POLICY_DIR))
    ]
    with zipfile.ZipFile(POLICY_DIR / "Exercise01/01_source_code/source_snapshot.zip") as nested:
        bad += [n for n in nested.namelist() if policy.excluded(Path(n))]
    require(not bad, "Excluded artefacts: " + ", ".join(bad[:5]))
    return "No __pycache__/.cache/venv/node_modules/.DS_Store/*.pyc in the export or nested snapshot"


def p_environment():
    text = (POLICY_DIR / "README.md").read_text()
    env = text.split("## Environment", 1)[1].split("## Install and run", 1)[0]
    run_cmds = text.split("## Install and run", 1)[1].split("## Repositories", 1)[0]
    require(re.search(r"Python 3\.\d+\.\d+", env) and re.search(r"ProductVersion:\s+\d+", env), "No real OS/Python version")
    require(re.search(r"streamlit==\d", env, re.I) and re.search(r"networkx==\d", env, re.I), "No package versions")
    require("streamlit run" in run_cmds and "pip install" in run_cmds and "pytest" in run_cmds, "Install/run commands incomplete")
    return "Environment has real OS/Python/package versions; install, run and test commands present"


def p_screens():
    captions = (PACKAGE / "02_screenshots/SCREENSHOTS.md").read_text()
    records = {r["file"]: r for r in json.loads((EVIDENCE / "screenshots.json").read_text())}
    found = [n for n in ["S00_run_viewer_command.png", "S01_cli_scooter_flood.png", "S02_cli_suv_flood.png", "S08_tests_green.png"]
             if (PACKAGE / "02_screenshots" / n).is_file() and f"## {n}" in captions and records.get(n, {}).get("command")]
    require("S00_run_viewer_command.png" in found and len(found) >= 2, "Command+output screenshots missing")
    return f"{len(found)} command+output screenshots captioned ({', '.join(f[:3] for f in found)})"


def p_zip():
    uploads = policy_uploads()
    require(uploads, "Submission zip missing")
    main_zip = [p for p in uploads if p.suffix == ".zip"]
    require(len(main_zip) == 1 and re.fullmatch(POLICY_ZIP_RE, main_zip[0].name), "Zip name pattern")
    require(len(uploads) <= 20, "More than 20 upload files")
    require(all(p.stat().st_size <= policy.ZIP_TARGET_BYTES for p in uploads), "Upload file over 19,500,000 bytes")
    if len(uploads) == 1:
        with zipfile.ZipFile(main_zip[0]) as archive:
            require(archive.testzip() is None, "Corrupt zip")
            roots = {n.split("/", 1)[0] for n in archive.namelist()}
            require(roots == {POLICY_DIR.name}, f"Zip root is {roots}")
            for name in archive.namelist():
                if not name.endswith("/"):
                    require(archive.read(name) == (ROOT / "dist" / name).read_bytes(), "Stale zip entry " + name)
    sizes = ", ".join(f"{p.name} {p.stat().st_size:,} bytes" for p in uploads)
    return f"{len(uploads)} upload file(s): {sizes}; folder at zip root matches export"


def p_personal():
    state = (PACKAGE / "STATE.md").read_text()
    match = re.search(r"Personal repo commit `([0-9a-f]{40})` at `([^`]+)`", state)
    if match:
        commit, stamp = match[1], match[2]
        require(dt.datetime.fromisoformat(stamp) < dt.datetime.fromisoformat(PERSONAL_DEADLINE), "Personal commit after deadline")
        remote = subprocess.run(["git", "ls-remote", "https://github.com/ntbaoheyhey/CS252-Personal.git"], capture_output=True, text=True)
        require(remote.returncode == 0 and commit in remote.stdout, "Personal commit not at a remote ref")
        return f"Personal repo commit {commit[:7]} at {stamp} is on the remote"
    require("Personal repo manual commands" in state, "No personal commit or manual commands recorded")
    return "Personal repo unreachable; manual commands recorded in STATE.md"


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
        ("P-a", "Policy folder layout", p_layout),
        ("P-b", "Policy README and declaration", p_readme),
        ("P-c", "Policy git commit log", p_gitlog),
        ("P-d", "Policy report md+pdf", p_report),
        ("P-e", "Policy no artefacts", p_artefacts),
        ("P-f", "Policy environment and run", p_environment),
        ("P-g", "Policy command screenshots", p_screens),
        ("P-h", "Policy zip and upload limits", p_zip),
        ("P-i", "Policy personal repository", p_personal),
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
    metadata = json.loads((EVIDENCE / "run_metadata.json").read_text())
    result = (
        "# Lab04 verification report\n\n"
        + f"Run began `{metadata['started_at']}`. Checked branch `{git('branch', '--show-current')}`. Final export/delivery HEAD `{git('rev-parse', 'HEAD')}`.\n\n"
        + table
        + "\nThe log-export commit is intentionally absent from its own exported log files. This report records the later checked HEAD. Viewer tests are executed on every verification run. The complete ZIP is rebuilt after generated reports change.\n"
    )
    (PACKAGE / "VERIFICATION_REPORT.md").write_text(result)
    print(table)
    return int(any(status == "FAIL" for _, _, status, _ in RESULTS))


if __name__ == "__main__":
    raise SystemExit(main())
