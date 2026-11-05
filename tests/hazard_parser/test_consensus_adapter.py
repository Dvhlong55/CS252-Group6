"""Unit tests for Consensus Adapter & Teammate Integration Bridge (Phuc <-> Duy).

Author: Lê Quang Nguyên Phúc (feat/llm-hazard-parser)
"""

import time
import pytest
from smartroute.hazard_parser.consensus_adapter import (
    ConsensusBridge,
    MockDuyConsensusFilter,
    haversine_distance_m,
)
from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
from smartroute.hazard_parser.models import HazardType, ParsedHazardReport


def test_haversine_distance():
    # Two points in Binh Thanh close to each other (~35m)
    d = haversine_distance_m(10.79520, 106.72180, 10.79540, 106.72195)
    assert 20.0 < d < 50.0


def test_consensus_single_citizen_report_pending():
    filter_engine = MockDuyConsensusFilter(
        quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0
    )
    rep1 = ParsedHazardReport(
        street_name="Ung Văn Khiêm",
        hazard_type=HazardType.POTHOLE,
        confidence=0.8,
        timestamp=100.0,
    )
    is_verified, prob = filter_engine.evaluate(rep1, [])
    assert is_verified is False


def test_consensus_quorum_achieved_within_distance():
    filter_engine = MockDuyConsensusFilter(
        quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0
    )
    rep1 = ParsedHazardReport(
        street_name="Ung Văn Khiêm",
        hazard_type=HazardType.POTHOLE,
        confidence=0.8,
        timestamp=100.0,
        latitude=10.80620,
        longitude=106.71650,
    )
    rep2 = ParsedHazardReport(
        street_name="Ung Văn Khiêm",
        hazard_type=HazardType.POTHOLE,
        confidence=0.85,
        timestamp=200.0,  # 100s later (within 300s window)
        latitude=10.80630,  # ~25m away (within 50m radius)
        longitude=106.71660,
    )
    is_verified, prob = filter_engine.evaluate(rep2, [rep1])
    assert is_verified is True
    assert prob > 0.85


def test_consensus_rejected_if_distance_exceeds_threshold():
    """Two reports on same long street but > 50m apart should NOT achieve quorum."""
    filter_engine = MockDuyConsensusFilter(
        quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0
    )
    rep_start = ParsedHazardReport(
        street_name="Nguyễn Hữu Cảnh",
        hazard_type=HazardType.FLOOD,
        depth_m=0.30,
        timestamp=100.0,
        latitude=10.79520,  # South end (The Manor)
        longitude=106.72180,
    )
    rep_far = ParsedHazardReport(
        street_name="Nguyễn Hữu Cảnh",
        hazard_type=HazardType.FLOOD,
        depth_m=0.30,
        timestamp=150.0,
        latitude=10.78900,  # North end (~1.2 km away)
        longitude=106.70500,
    )
    is_verified, prob = filter_engine.evaluate(rep_far, [rep_start])
    assert is_verified is False


def test_official_bulletin_bypass():
    """Official broadcast bulletins bypass citizen crowd quorum immediately."""
    filter_engine = MockDuyConsensusFilter()
    rep_official = ParsedHazardReport(
        street_name="Nguyễn Hữu Cảnh",
        depth_m=0.50,
        confidence=0.95,
        timestamp=100.0,
        is_official_bulletin=True,
    )
    is_verified, prob = filter_engine.evaluate(rep_official, [])
    assert is_verified is True
    assert prob >= 0.99


def test_consensus_bridge_end_to_end():
    overlay = InMemoryDeltaOverlay()
    bridge = ConsensusBridge(overlay=overlay)

    rep1 = ParsedHazardReport(
        street_name="Võ Oanh",
        hazard_type=HazardType.FLOOD,
        depth_m=0.20,
        confidence=0.80,
        timestamp=100.0,
        edge_ids=[(7001, 7002, 0)],
    )
    committed1, _ = bridge.ingest_report(rep1)
    assert committed1 is False
    assert overlay.get((7001, 7002, 0), t=100.0) is None

    # Second report arrives 60s later
    rep2 = ParsedHazardReport(
        street_name="Võ Oanh",
        hazard_type=HazardType.FLOOD,
        depth_m=0.25,
        confidence=0.85,
        timestamp=160.0,
        edge_ids=[(7001, 7002, 0)],
    )
    committed2, updated2 = bridge.ingest_report(rep2)
    assert committed2 is True
    assert updated2.verified is True
    assert overlay.get((7001, 7002, 0), t=160.0) is not None
