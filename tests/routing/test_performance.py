import json
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.perf
def test_full_graph_performance():
    completed = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("perf_worker.py"))],
        capture_output=True,
        text=True,
        check=True,
        timeout=180,
    )
    metrics = json.loads(completed.stdout)
    Path("docs/routing/evidence/performance.json").write_text(
        json.dumps(metrics, indent=2) + "\n"
    )
    assert metrics["pairs"] == 200
    assert metrics["p50_ms"] <= 50, metrics
    assert metrics["p95_ms"] <= 200, metrics
    assert metrics["load_s"] <= 3, metrics
    assert metrics["peak_rss_mb"] <= 500, metrics


@pytest.mark.perf
def test_td_full_graph_performance():
    completed = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("td_perf_worker.py"))],
        capture_output=True,
        text=True,
        check=True,
        timeout=180,
    )
    metrics = json.loads(completed.stdout)
    Path("docs/routing/evidence/performance_td.json").write_text(
        json.dumps(metrics, indent=2) + "\n"
    )
    assert metrics["pairs"] == 200
    assert metrics["p95_ms"] <= 300, metrics
    assert metrics["load_s"] <= 3, metrics
    assert metrics["peak_rss_mb"] <= 500, metrics
