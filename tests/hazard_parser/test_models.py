"""Unit tests for Hazard Domain Models (M4 & M6).

Author: Lê Quang Nguyên Phúc (feat/llm-hazard-parser)
"""

import pytest
from smartroute.hazard_parser.models import (
    GeoPoint,
    HazardType,
    SeverityLevel,
    LLMExtractionResult,
    ParsedHazardReport,
    HazardState,
)


def test_geo_point_value_object():
    pt = GeoPoint(latitude=10.7952, longitude=106.7218)
    assert pt.latitude == 10.7952
    assert pt.longitude == 106.7218
    assert pt.to_tuple() == (10.7952, 106.7218)


def test_hazard_type_from_string():
    assert HazardType.from_string("ngap nuoc") == HazardType.FLOOD
    assert HazardType.from_string("trieu cuong") == HazardType.FLOOD
    assert HazardType.from_string("o ga") == HazardType.POTHOLE
    assert HazardType.from_string("sut lun") == HazardType.POTHOLE
    assert HazardType.from_string("lo cot") == HazardType.CONSTRUCTION
    assert HazardType.from_string("thi cong") == HazardType.CONSTRUCTION
    assert HazardType.from_string("tai nan") == HazardType.ACCIDENT
    assert HazardType.from_string("random stuff") == HazardType.OTHER


def test_severity_level_from_string():
    assert SeverityLevel.from_string("chet may") == SeverityLevel.CRITICAL
    assert SeverityLevel.from_string("nguy hiem") == SeverityLevel.CRITICAL
    assert SeverityLevel.from_string("ngap sau") == SeverityLevel.HIGH
    assert SeverityLevel.from_string("vua") == SeverityLevel.MEDIUM
    assert SeverityLevel.from_string("thap") == SeverityLevel.LOW


def test_llm_extraction_result_pydantic_validator():
    res1 = LLMExtractionResult(street_name="Nguyễn Hữu Cảnh", depth_m="0.45")
    assert res1.depth_m == 0.45

    res2 = LLMExtractionResult(street_name="D2", depth_m=None)
    assert res2.depth_m == 0.0

    res3 = LLMExtractionResult(street_name="Ung Văn Khiêm", depth_m=-0.1)
    assert res3.depth_m == 0.0


def test_parsed_hazard_report_serialization():
    rep = ParsedHazardReport(
        street_name="Nguyễn Hữu Cảnh",
        hazard_type=HazardType.FLOOD,
        depth_m=0.35,
        severity=SeverityLevel.HIGH,
        latitude=10.7952,
        longitude=106.7218,
        is_official_bulletin=True,
        edge_ids=[(1001, 1002, 0)],
    )
    assert rep.geo_point == GeoPoint(10.7952, 106.7218)

    d = rep.to_dict()
    assert d["street_name"] == "Nguyễn Hữu Cảnh"
    assert d["hazard_type"] == "FLOOD"
    assert d["depth_m"] == 0.35
    assert d["severity"] == "HIGH"
    assert d["coordinates"] == [10.7952, 106.7218]
    assert d["is_official_bulletin"] is True
    assert d["edge_ids"] == ["1001:1002:0"]


def test_hazard_state_properties():
    hs = HazardState(
        depth_m=0.30,
        flags=frozenset({"FLOOD"}),
        hazard_type="FLOOD",
        peak_depth_m=0.30,
    )
    assert hs.is_flood is True
    assert hs.is_closed is False

    hs_closed = HazardState(
        depth_m=0.60,
        flags=frozenset({"FLOOD", "CLOSED"}),
        hazard_type="FLOOD",
        peak_depth_m=0.60,
    )
    assert hs_closed.is_closed is True
