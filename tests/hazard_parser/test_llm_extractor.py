"""Unit tests for LLM & Deterministic Vietnamese NLP Hazard Extractor.

Covers original Week 04/06 parser behavior plus Week 08 `parse_hazard_input`
intermediate API, <0.2s offline Regex fallback, 3 live Room I61 demo prompts,
and integration with Trung Duy's P7 CrowdConsensusFilter.

Author: Lê Quang Nguyên Phúc (MSSV: 25125070)
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

_SRC = str(Path(__file__).resolve().parent.parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from input_understanding.hazard_parser import parse_hazard_input as legacy_parse_hazard_input
try:
    from smartroute.crowd_consensus.filter import CrowdConsensusFilter
except ImportError:
    from smartroute.hazard_parser.consensus_adapter import (
        MockDuyConsensusFilter as CrowdConsensusFilter,
    )
from smartroute.hazard_parser import parse_hazard_input
from smartroute.hazard_parser.llm_extractor import (
    LLMHazardParser,
    calculate_severity,
)
from smartroute.hazard_parser.models import HazardType, SeverityLevel


def test_flood_numeric_depth_cm():
    parser = LLMHazardParser()
    rep = parser.parse("Đường D2 ngập 45cm sau cơn mưa lớn", offline_only=True)
    assert rep.street_name == "Nguyễn Gia Trí"
    assert rep.hazard_type == HazardType.FLOOD
    assert rep.depth_m == 0.45
    assert rep.severity == SeverityLevel.CRITICAL


def test_flood_numeric_depth_meter():
    parser = LLMHazardParser()
    rep = parser.parse("Nguyễn Hữu Cảnh ngập sâu 0.3m", offline_only=True)
    assert rep.street_name == "Nguyễn Hữu Cảnh"
    assert rep.hazard_type == HazardType.FLOOD
    assert rep.depth_m == 0.30
    assert rep.severity == SeverityLevel.HIGH


def test_idiomatic_depth_lut_banh():
    parser = LLMHazardParser()
    rep = parser.parse("Ung Văn Khiêm ngập lút bánh xe, chết máy", offline_only=True)
    assert rep.street_name == "Ung Văn Khiêm"
    assert rep.hazard_type == HazardType.FLOOD
    assert rep.depth_m == 0.50
    assert rep.severity == SeverityLevel.CRITICAL


def test_idiomatic_depth_lut_bo():
    parser = LLMHazardParser()
    rep = parser.parse("Đoạn Đinh Bộ Lĩnh nước ngập lút bô xe máy", offline_only=True)
    assert rep.street_name == "Đinh Bộ Lĩnh"
    assert rep.hazard_type == HazardType.FLOOD
    assert rep.depth_m == 0.35


def test_pothole_detection():
    parser = LLMHazardParser()
    rep = parser.parse("Ung Văn Khiêm xuất hiện ổ gà lớn sâu hoắm", offline_only=True)
    assert rep.street_name == "Ung Văn Khiêm"
    assert rep.hazard_type == HazardType.POTHOLE
    assert rep.depth_m == 0.0


def test_construction_detection():
    parser = LLMHazardParser()
    rep = parser.parse("Xô Viết Nghệ Tĩnh dựng lô cốt rào chắn thi công", offline_only=True)
    assert rep.street_name == "Xô Viết Nghệ Tĩnh"
    assert rep.hazard_type == HazardType.CONSTRUCTION


def test_accident_detection():
    parser = LLMHazardParser()
    rep = parser.parse("Đoạn Hàng Xanh xảy ra va chạm tai nạn giao thông", offline_only=True)
    assert rep.street_name == "Xô Viết Nghệ Tĩnh"
    assert rep.hazard_type == HazardType.ACCIDENT


def test_empty_or_whitespace_input():
    parser = LLMHazardParser()
    rep = parser.parse("   ", offline_only=True)
    assert rep.confidence == 0.0
    assert rep.hazard_type == HazardType.OTHER


def test_parse_batch():
    parser = LLMHazardParser()
    items = [
        "Nguyễn Hữu Cảnh ngập 0.4m",
        "Ung Văn Khiêm có ổ gà",
    ]
    results = [parser.parse(item, offline_only=True) for item in items]
    assert len(results) == 2
    assert results[0].hazard_type == HazardType.FLOOD
    assert results[1].hazard_type == HazardType.POTHOLE


def test_calculate_severity_helper():
    assert (
        calculate_severity(HazardType.FLOOD, 0.45, "nguy hiem")
        == SeverityLevel.CRITICAL
    )
    assert calculate_severity(HazardType.FLOOD, 0.28) == SeverityLevel.HIGH
    assert calculate_severity(HazardType.FLOOD, 0.15) == SeverityLevel.MEDIUM
    assert calculate_severity(HazardType.FLOOD, 0.05) == SeverityLevel.LOW


def test_week08_demo_sentence_1_flood():
    res = parse_hazard_input("Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe")
    assert res["street"] == "Nguyễn Gia Trí"
    assert res["depth_cm"] == 30
    assert res["hazard_type"] == "FLOOD"
    assert res["lat"] == pytest.approx(10.8035)
    assert res["lon"] == pytest.approx(106.7152)
    assert res["is_valid"] is True
    assert res["ignored"] is False


def test_week08_demo_sentence_2_pothole():
    res = parse_hazard_input("Ung Văn Khiêm có ổ gà to ở làn xe máy")
    assert res["street"] == "Ung Văn Khiêm"
    assert res["depth_cm"] == 0
    assert res["hazard_type"] == "POTHOLE"
    assert res["lat"] == pytest.approx(10.8062)
    assert res["lon"] == pytest.approx(106.7165)
    assert res["is_valid"] is True
    assert res["ignored"] is False


def test_week08_demo_sentence_3_spam_ignored():
    res = parse_hazard_input("Trời mưa to quá")
    assert res["street"] is None
    assert res["depth_cm"] == 0
    assert res["hazard_type"] == "NONE"
    assert res["lat"] is None
    assert res["lon"] is None
    assert res["is_valid"] is False
    assert res["ignored"] is True


def test_week08_offline_fallback_speed_under_200ms():
    prompts = [
        "Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe",
        "Ung Văn Khiêm có ổ gà to ở làn xe máy",
        "Trời mưa to quá",
    ]
    t0 = time.perf_counter()
    results = [parse_hazard_input(p) for p in prompts]
    elapsed_s = time.perf_counter() - t0

    assert len(results) == 3
    assert elapsed_s < 0.2


def test_week08_llm_failure_graceful_fallback(monkeypatch):
    """When live LLM API times out or fails in I61, falls back to Regex cleanly."""
    parser = LLMHazardParser(api_key="fake-i61-key")

    def boom(_text: str) -> dict:
        raise TimeoutError("Room I61 Wi-Fi timeout")

    monkeypatch.setattr(parser, "_extract_with_llm", boom)

    t0 = time.perf_counter()
    res = parse_hazard_input(
        "Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe",
        parser=parser,
    )
    elapsed_s = time.perf_counter() - t0

    assert res["street"] == "Nguyễn Gia Trí"
    assert res["depth_cm"] == 30
    assert res["hazard_type"] == "FLOOD"
    assert res["is_valid"] is True
    assert elapsed_s < 0.2


def test_week08_integration_with_duy_p7_filter():
    rep1 = parse_hazard_input("Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe")
    rep2 = legacy_parse_hazard_input("Đường D2 đoạn gần Hutech ngập 30cm xe chết máy")

    p7 = CrowdConsensusFilter(quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0)
    res = p7.evaluate(rep2, [rep1])
    verified, prob = res[0], res[1]

    assert verified is True
    assert prob >= 0.75
    if len(res) >= 3:
        assert res[2] == pytest.approx(0.30, abs=0.01)
