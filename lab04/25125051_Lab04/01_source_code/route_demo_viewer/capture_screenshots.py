"""Capture actual CLI output and offline Streamlit pages with provenance."""

import argparse
import hashlib
import json
import re
import shlex
import subprocess
import sys
import textwrap
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

VIEWER = Path(__file__).resolve().parent
ROOT = VIEWER.parents[3]
PACKAGE = VIEWER.parents[1]
SHOTS = PACKAGE / "02_screenshots"
EVIDENCE = PACKAGE / "03_development_report/evidence"


def terminal_png(title, command, output, path):
    font_path = font_manager.findfont("DejaVu Sans Mono")
    font = ImageFont.truetype(font_path, 23)
    heading = ImageFont.truetype(font_path, 30)
    lines = []
    for line in ("$ " + command + "\n\n" + output).splitlines():
        lines.extend(textwrap.wrap(line, width=116, replace_whitespace=False) or [""])
    canvas = Image.new("RGB", (1800, max(1000, 180 + 34 * len(lines))), "#101b2b")
    draw = ImageDraw.Draw(canvas)
    draw.text((55, 45), title, font=heading, fill="#83d9b5")
    y = 110
    for line in lines:
        colour = "#f4b183" if "FAIL" in line or "blocker" in line.lower() else "#e6edf3"
        draw.text((55, y), line, font=font, fill=colour)
        y += 34
    canvas.save(path)


def run_capture(url):
    SHOTS.mkdir(parents=True, exist_ok=True)
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    records = []
    for number, label, vehicle in [(1, "scooter", "SCOOTER_AUTO"), (2, "suv", "SUV")]:
        command = [
            sys.executable,
            "-m",
            "smartroute.routing.cli",
            "--from",
            "366419346",
            "--to",
            "14086099584",
            "--vehicle",
            vehicle,
            "--depart",
            "2026-11-06T17:30:00+07:00",
            "--model",
            "V3",
            "--algorithm",
            "astar",
            "--flood-edge",
            "366419346:12437015526:0",
            "--depth",
            "0.30",
        ]
        result = subprocess.run(
            command, cwd=ROOT, capture_output=True, text=True, check=True
        )
        visible_command = shlex.join(command).replace(str(ROOT) + "/", "")
        (EVIDENCE / f"cli_{label}.txt").write_text(
            "$ " + visible_command + "\n" + result.stdout
        )
        name = f"S{number:02}_cli_{label}_flood.png"
        terminal_png(
            f"M2/M8 CLI · {label.upper()} · SIMULATION",
            visible_command,
            result.stdout,
            SHOTS / name,
        )
        records.append(
            {
                "file": name,
                "scenario": f"CLI {label} flood",
                "command": visible_command,
                "input": f"OD 366419346 → 14086099584, {vehicle}, V3 A*, 2026-11-06 17:30 ICT, Bạch Đằng edge 366419346:12437015526:0, simulated depth 0.30 m",
                "output": result.stdout.strip(),
                "head": head,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
    browser_scenarios = [
        ("S03_viewer_normal.png", "normal"),
        ("S04_viewer_flood_scooter.png", "flood_scooter"),
        ("S05_viewer_flood_suv.png", "flood_suv"),
        ("S06_viewer_closure.png", "closure"),
        ("S07_viewer_dijkstra_vs_astar.png", "compare"),
    ]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for name, scenario in browser_scenarios:
            page = browser.new_page(
                viewport={"width": 1440, "height": 900}, device_scale_factor=2
            )
            blocked = []

            def intercept(route):
                if route.request.url.startswith((url, "data:", "blob:")):
                    route.continue_()
                else:
                    blocked.append(route.request.url)
                    route.abort()

            page.route("**/*", intercept)
            started = perf_counter()
            page.goto(f"{url}/?scenario={scenario}")
            page.get_by_text("Independent verifier accepted", exact=False).wait_for(
                timeout=60000
            )
            frame = page.frame_locator('iframe[title="streamlit_folium.st_folium"]')
            frame.locator(".leaflet-container").wait_for(timeout=30000)
            frame.locator("canvas").first.wait_for(timeout=30000)
            page.locator('[data-testid="stCode"] pre').wait_for(
                state="attached", timeout=10000
            )
            page.get_by_text("Route evidence and API explanation", exact=True).click()
            page.wait_for_function(
                "document.querySelector('[data-testid=stCode] pre')?.textContent.trim().startsWith('{')"
            )
            payload = json.loads(
                page.locator('[data-testid="stCode"] pre').inner_text()
            )
            page.get_by_text("Route evidence and API explanation", exact=True).click()
            readiness = perf_counter() - started
            assert payload["result"]["status"] == "OK"
            assert payload["warm_render_s"] < 5
            edges = payload["result"]["edges"]
            if scenario in {"flood_scooter", "closure"}:
                assert "366419346:12437015526:0" not in edges
            if scenario == "flood_suv":
                assert "366419346:12437015526:0" in edges
            if scenario == "compare":
                a, b = payload["comparison"]
                assert abs(a["Objective"] - b["Objective"]) < 1e-8
            assert not blocked, f"External runtime requests: {blocked}"
            page.get_by_role(
                "heading", name="SmartRoute · Route Demo Viewer"
            ).scroll_into_view_if_needed()
            page.wait_for_timeout(350)
            page.screenshot(path=str(SHOTS / name), full_page=False)
            payload.update(
                head=head,
                timestamp=datetime.now(timezone.utc).isoformat(),
                browser_ready_s=readiness,
                blocked_external_requests=blocked,
            )
            (EVIDENCE / f"viewer_{scenario}.json").write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
            )
            records.append(
                {
                    "file": name,
                    "scenario": scenario,
                    "command": f"{sys.executable} {VIEWER.relative_to(ROOT)}/capture_screenshots.py --url {url} (opens {url}/?scenario={scenario})",
                    "input": json.dumps(payload["input"], ensure_ascii=False),
                    "output": f"{payload['result']['status']}, ETA {payload['result']['total_time_s']:.6f} s, distance {payload['result']['distance_m']:.6f} m, {len(edges)} edges, max depth {payload['result']['max_depth_m']:.2f} m, independent verifier accepted, warm render {payload['warm_render_s']:.6f} s. Detailed API output in viewer_{scenario}.json.",
                    "head": head,
                    "timestamp": payload["timestamp"],
                }
            )
            page.close()
        browser.close()
    records.append(capture_tests())
    write_records(records)


def capture_tests():
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    tests = [
        sys.executable,
        "-m",
        "pytest",
        str(VIEWER.relative_to(ROOT) / "tests"),
        "-q",
    ]
    tested = subprocess.run(tests, cwd=ROOT, capture_output=True, text=True, check=True)
    (EVIDENCE / "viewer_tests.txt").write_text(tested.stdout + tested.stderr)
    gate = (EVIDENCE / "final_routing_gate.txt").read_text()
    gate_lines = [
        line
        for line in gate.splitlines()
        if re.search(
            r"passed|Total coverage:|^search.py:|^costs.py:|^verify.py:|^All checks|^Success:|^Actual run scope|^PASS;|^FAIL ",
            line,
        )
    ]
    output = "Routing gate output from final_routing_gate.txt\n" + "\n".join(gate_lines)
    output += "\n\nViewer tests executed now\n" + tested.stdout
    command = (
        "python benchmarks/routing/quality_gate.py --label lab04_final_r2\n$ "
        + shlex.join(tests).replace(str(ROOT) + "/", "")
    )
    name = "S08_tests_green.png"
    terminal_png(
        "Routing quality gate + viewer tests",
        command,
        output,
        SHOTS / name,
    )
    return {
        "file": name,
        "scenario": "Routing and viewer verification",
        "command": command,
        "input": "Disposable dcabf06 feature checkout with committed R2 reconciliation, frozen graphs/truth/goldens, current viewer tests. Gate overlay and hashes are recorded in r2_gate_provenance.json.",
        "output": output,
        "head": head,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def write_records(records):
    for record in records:
        record["sha256"] = hashlib.sha256(
            (SHOTS / record["file"]).read_bytes()
        ).hexdigest()
    (EVIDENCE / "screenshots.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n"
    )
    captions = [
        "# Screenshots from this run\n",
        "Browser captures use headless Chromium, 1440 × 900 CSS pixels and deviceScaleFactor 2. External browser requests are blocked. CLI images render freshly captured stdout with the actual command. Every hazard/travel-time case is simulation on committed real OSM roads.\n",
    ]
    for record in records:
        captions += [
            f"## {record['file']}\n",
            f"Scenario — {record['scenario']}\n",
            f"Input: {record['input']}\n",
            f"Output: {record['output']}\n",
            f"Command\n```text\n{record['command']}\n```\n",
            f"Commit `{record['head']}`. Timestamp `{record['timestamp']}`. SHA-256 `{record['sha256']}`.\n",
        ]
    (SHOTS / "SCREENSHOTS.md").write_text("\n".join(captions))
    print(f"Wrote provenance for {len(records)} verified screenshots")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8504")
    parser.add_argument("--tests-only", action="store_true")
    args = parser.parse_args()
    if args.tests_only:
        records = json.loads((EVIDENCE / "screenshots.json").read_text())
        records = [
            record for record in records if record["file"] != "S08_tests_green.png"
        ]
        records.append(capture_tests())
        write_records(records)
    else:
        run_capture(args.url.rstrip("/"))
