"""Unit tests for LLM & Deterministic Vietnamese NLP Hazard Extractor.

Author: Lê Quang Nguyên Phúc (feat/llm-hazard-parser)
"""

import pytest
from smartroute.hazard_parser.llm_extractor import (
    LLMHazardParser,
    calculate_severity,
)
from smartroute.hazard_parser.models import HazardType, SeverityLevel


def test_flood_numeric_depth_cm():
    parser = LLMHazardParser()
    rep = parser.parse("Đường D2 ngập 45cm sau cơn mưa lớn")
    assert rep.street_name == "Nguyễn Gia Trí"
    assert rep.hazard_type == HazardType.FLOOD
    assert rep.depth_m == 0.45
    assert rep.severity == SeverityLevel.CRITICAL


def test_flood_numeric_depth_meter():
    parser = LLMHazardParser()
    rep = parser.parse("Nguyễn Hữu Cảnh ngập sâu 0.3m")
    assert rep.street_name == "Nguyễn Hữu Cảnh"
    assert rep.hazard_type == HazardType.FLOOD
    assert rep.depth_m == 0.30
    assert rep.severity == SeverityLevel.HIGH


def test_idiomatic_depth_lut_banh():
    parser = LLMHazardParser()
    rep = parser.parse("Ung Văn Khiêm ngập lút bánh xe, chết máy")
    assert rep.street_name == "Ung Văn Khiêm"
    assert rep.hazard_type == HazardType.FLOOD
    assert rep.depth_m == 0.50
    assert rep.severity == SeverityLevel.CRITICAL


def test_idiomatic_depth_lut_bo():
    parser = LLMHazardParser()
    rep = parser.parse("Đoạn Đinh Bộ Lĩnh nước ngập lút bô xe máy")
    assert rep.street_name == "Đinh Bộ Lĩnh"
    assert rep.hazard_type == HazardType.FLOOD
    assert rep.depth_m == 0.35


def test_pothole_detection():
    parser = LLMHazardParser()
    rep = parser.parse("Ung Văn Khiêm xuất hiện ổ gà lớn sâu hoắm")
    assert rep.street_name == "Ung Văn Khiêm"
    assert rep.hazard_type == HazardType.POTHOLE
    assert rep.depth_m == 0.0


def test_construction_detection():
    parser = LLMHazardParser()
    rep = parser.parse("Xô Viết Nghệ Tĩnh dựng lô cốt rào chắn thi công")
    assert rep.street_name == "Xô Viết Nghệ Tĩnh"
    assert rep.hazard_type == HazardType.CONSTRUCTION


def test_accident_detection():
    parser = LLMHazardParser()
    rep = parser.parse("Đoạn Hàng Xanh xảy ra va chạm tai nạn giao thông")
    assert rep.street_name == "Xô Viết Nghệ Tĩnh"
    assert rep.hazard_type == HazardType.ACCIDENT


def test_empty_or_whitespace_input():
    parser = LLMHazardParser()
    rep = parser.parse("   ")
    assert rep.confidence == 0.0
    assert rep.hazard_type == HazardType.OTHER


def test_parse_batch():
    parser = LLMHazardParser()
    items = [
        "Nguyễn Hữu Cảnh ngập 0.4m",
        "Ung Văn Khiêm có ổ gà",
    ]
    results = parser.parse_batch(items)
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
