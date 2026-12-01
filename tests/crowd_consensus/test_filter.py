"""Unit tests for P7 Crowd Consensus Noise Filter.

Author: Pham Trung Duy (25125010) - feat/crowd-probability
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

# Add src to sys.path
_SRC = str(Path(__file__).resolve().parent.parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from smartroute.crowd_consensus.filter import (
    CrowdConsensusFilter,
    HazardReport,
    MockDuyConsensusFilter,
    haversine_distance_m,
)


class TestCrowdConsensusFilter(unittest.TestCase):
    def test_haversine_distance(self):
        # Two points in Binh Thanh close to each other (~35m)
        d = haversine_distance_m(10.79520, 106.72180, 10.79540, 106.72195)
        self.assertTrue(20.0 < d < 50.0, f"Distance {d} outside expected (20m, 50m)")

    def test_single_report_pending(self):
        """A single uncorroborated citizen report should remain pending (unverified)."""
        filter_engine = CrowdConsensusFilter(quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0)
        rep1 = {
            "street": "Ung Văn Khiêm",
            "depth_cm": 25.0,  # 25 cm -> 0.25 m
            "severity": "medium",
            "timestamp": 1000.0,
            "coordinates": [10.80620, 106.71650],
            "confidence": 0.80,
        }
        is_verified, prob, depth = filter_engine.evaluate(rep1, [])
        self.assertFalse(is_verified, "Single report should not achieve consensus")
        self.assertLess(prob, 0.50, "Uncorroborated report should have attenuated confidence")
        self.assertAlmostEqual(depth, 0.25, delta=1e-4)

    def test_quorum_achieved_within_distance_and_time(self):
        """Two reports within 50m and 300s window must achieve quorum and verify."""
        filter_engine = CrowdConsensusFilter(quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0)
        rep1 = {
            "street": "Ung Văn Khiêm",
            "depth_m": 0.20,
            "timestamp": 1000.0,
            "coordinates": [10.80620, 106.71650],
            "confidence": 0.80,
        }
        rep2 = {
            "street": "Ung Văn Khiêm",
            "depth_m": 0.30,
            "timestamp": 1150.0,  # 150s later (within 300s)
            "coordinates": [10.80630, 106.71660],  # ~25m away (within 50m)
            "confidence": 0.85,
        }
        is_verified, prob, agg_depth = filter_engine.evaluate(rep2, [rep1])
        self.assertTrue(is_verified, "Two corroborating reports should achieve quorum")
        self.assertGreaterEqual(prob, 0.85)
        self.assertGreaterEqual(agg_depth, 0.25)

    def test_quorum_rejected_if_distance_exceeds_threshold(self):
        """Reports on the same street but > 50m apart should NOT verify."""
        filter_engine = CrowdConsensusFilter(quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0)
        rep_south = {
            "street": "Nguyễn Hữu Cảnh",
            "depth_m": 0.30,
            "timestamp": 1000.0,
            "coordinates": [10.79520, 106.72180],  # South end
        }
        rep_north = {
            "street": "Nguyễn Hữu Cảnh",
            "depth_m": 0.30,
            "timestamp": 1060.0,
            "coordinates": [10.78900, 106.70500],  # > 1 km away
        }
        is_verified, prob, _ = filter_engine.evaluate(rep_north, [rep_south])
        self.assertFalse(is_verified, "Reports > 50m apart must not achieve spatial quorum")

    def test_quorum_rejected_if_time_exceeds_threshold(self):
        """Reports at the same spot but > 300s (5 mins) apart should NOT verify."""
        filter_engine = CrowdConsensusFilter(quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0)
        rep_old = {
            "street": "Điện Biên Phủ",
            "depth_m": 0.25,
            "timestamp": 1000.0,
            "coordinates": [10.80100, 106.71500],
        }
        rep_new = {
            "street": "Điện Biên Phủ",
            "depth_m": 0.25,
            "timestamp": 1400.0,  # 400s later (> 300s window)
            "coordinates": [10.80105, 106.71505],
        }
        is_verified, prob, _ = filter_engine.evaluate(rep_new, [rep_old])
        self.assertFalse(is_verified, "Reports outside temporal window must not achieve quorum")

    def test_official_bulletin_bypass(self):
        """Official alerts from traffic police or municipal authorities bypass citizen quorum."""
        filter_engine = CrowdConsensusFilter()
        rep_official = {
            "street": "Nguyễn Hữu Cảnh",
            "depth_m": 0.45,
            "is_official_bulletin": True,
            "timestamp": 1000.0,
        }
        is_verified, prob, depth = filter_engine.evaluate(rep_official, [])
        self.assertTrue(is_verified, "Official bulletin must immediately verify")
        self.assertGreaterEqual(prob, 0.99)
        self.assertEqual(depth, 0.45)

    def test_mock_duy_adapter_interface(self):
        """MockDuyConsensusFilter compatibility adapter matches Phuc's consensus_adapter signature."""
        adapter = MockDuyConsensusFilter(quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0)
        rep1 = {"street": "Xô Viết Nghệ Tĩnh", "timestamp": 100.0, "coordinates": [10.8000, 106.7100], "confidence": 0.8}
        rep2 = {"street": "Xô Viết Nghệ Tĩnh", "timestamp": 150.0, "coordinates": [10.8002, 106.7101], "confidence": 0.8}

        ok1, _ = adapter.evaluate(rep1, [])
        self.assertFalse(ok1)

        ok2, prob2 = adapter.evaluate(rep2, [rep1])
        self.assertTrue(ok2)
        self.assertGreater(prob2, 0.85)

    def test_verify_crowd_consensus_top_level_function(self):
        """Top-level verify_crowd_consensus function matches task.md contract."""
        from smartroute.crowd_consensus import verify_crowd_consensus

        rep1 = {"street": "D2", "timestamp": 100.0, "coordinates": [10.8035, 106.7152], "confidence": 0.8}
        rep2 = {"street": "D2", "timestamp": 120.0, "coordinates": [10.8036, 106.7153], "confidence": 0.8}

        verified1, _ = verify_crowd_consensus(rep1, [])
        self.assertFalse(verified1)

        verified2, prob2 = verify_crowd_consensus(rep2, [rep1])
        self.assertTrue(verified2)
        self.assertGreater(prob2, 0.85)


if __name__ == "__main__":
    unittest.main()
