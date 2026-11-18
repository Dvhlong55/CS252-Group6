"""Invariants on S1 results. Run tests/benchmark/run_benchmark.py first."""

import csv
from pathlib import Path

import pytest

RESULTS = Path(__file__).resolve().parents[1] / "evaluation_results" / "S1_results.csv"


@pytest.fixture(scope="module")
def rows():
    if not RESULTS.exists():
        pytest.skip("run tests/benchmark/run_benchmark.py first")
    with RESULTS.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_after_never_enters_unsafe_edge(rows):
    for r in rows:
        assert r["after_unsafe_edges"] in ("", "0"), r


def test_after_reports_no_safe_route_instead_of_unsafe_route(rows):
    for r in rows:
        if r["after_status"] == "NO_SAFE_ROUTE":
            assert r["after_unsafe_edges"] == ""


def test_control_pair_unchanged(rows):
    for r in rows:
        if r["od"] == "OD3":
            assert r["before_time_true_s"] == r["after_time_true_s"], r


def test_no_flood_above_clearance_means_ok(rows):
    for r in rows:
        if float(r["depth_m"]) <= float(r["h_safe_m"]):
            assert r["after_status"] == "OK", r
