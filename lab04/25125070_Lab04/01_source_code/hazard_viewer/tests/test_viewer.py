"""Comprehensive unit tests for Hazard Viewer demonstration component."""

from __future__ import annotations

import pytest
from app import HazardViewerPipeline
from render import format_overlay_status, format_report_summary


def test_format_report_summary():
    pipeline = HazardViewerPipeline()
    res = pipeline.process_raw_report("Nguyễn Hữu Cảnh ngập 40cm")
    summary = format_report_summary(res["parsed"])
    assert "Nguyễn Hữu Cảnh" in summary
    assert "0.40 m" in summary
    assert "FLOOD" in summary


def test_format_overlay_status_empty():
    status = format_overlay_status([])
    assert "No active hazards" in status


def test_format_overlay_status_populated():
    pipeline = HazardViewerPipeline()
    pipeline.process_raw_report("Nguyễn Hữu Cảnh ngập 40cm", t_report=1000.0)
    pipeline.process_raw_report("Nguyễn Hữu Cảnh ngập 50cm", t_report=1050.0)
    # Query at query time 1060s before TTL expiry
    hazards = pipeline.overlay.all_active_hazards(now=1060.0)
    status = format_overlay_status(hazards)
    assert "Nguyễn Hữu Cảnh" in status
    assert "FLOOD" in status


def test_pipeline_consensus_flow():
    pipeline = HazardViewerPipeline()
    # Report 1: Single citizen report -> Pending
    r1 = pipeline.process_raw_report("Nguyễn Hữu Cảnh ngập lút bánh xe", t_report=1000.0)
    assert not r1["verified"]
    assert r1["overlay_count"] == 0

    # Report 2: Second citizen report in close proximity -> Quorum reached -> Committed
    r2 = pipeline.process_raw_report("Đoạn NHC ngập 50 phân", t_report=1050.0)
    assert r2["verified"]
    assert r2["overlay_count"] > 0


def test_unrelated_reports_do_not_reach_quorum():
    pipeline = HazardViewerPipeline()
    r1 = pipeline.process_raw_report("Nguyễn Hữu Cảnh ngập 30cm", t_report=1000.0)
    r2 = pipeline.process_raw_report("Bạch Đằng kẹt xe", t_report=1020.0)
    assert not r1["verified"]
    assert not r2["verified"]
    assert pipeline.overlay.all_active_hazards(now=1030.0) == []
