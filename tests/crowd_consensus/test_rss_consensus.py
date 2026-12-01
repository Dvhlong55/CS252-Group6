"""Unit tests for Week 9 RSS & Crowdsourcing Consensus Gate -> DeltaOverlay."""

from __future__ import annotations

import importlib.util
import sys
import time
import unittest
from pathlib import Path

_SRC = str(Path(__file__).resolve().parent.parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from smartroute.crowd_consensus.filter import CrowdConsensusFilter, HazardReport
from smartroute.hazard_parser.consensus_adapter import ConsensusBridge


class TestRssCrowdConsensus(unittest.TestCase):
    def test_duplicate_source_id_cannot_self_quorum(self):
        flt = CrowdConsensusFilter()
        now = time.time()
        rss1 = {
            "street": "Nguyễn Gia Trí",
            "depth_m": 0.30,
            "latitude": 10.8021,
            "longitude": 106.7145,
            "timestamp": now,
            "source_type": "rss_news",
            "source_id": "https://vnexpress.net/ngap-d2-123",
        }
        rss_dup = {**rss1, "timestamp": now + 10}
        verified, prob, _ = flt.evaluate(rss_dup, [rss1])
        self.assertFalse(verified)
        self.assertLess(prob, 0.5)

    def test_rss_and_citizen_corroboration_commits_to_overlay(self):
        bridge = ConsensusBridge()
        now = time.time()
        rss_rep = {
            "street_name": "Ung Văn Khiêm",
            "depth_m": 0.32,
            "latitude": 10.8080,
            "longitude": 106.7180,
            "timestamp": now,
            "source_type": "rss_news",
            "source_id": "https://tuoitre.vn/ngap-uvk",
            "edge_ids": [(1, 2, 0)],
        }
        ok1, _ = bridge.ingest_report(rss_rep)
        self.assertFalse(ok1)
        self.assertEqual(len(bridge.pending_reports), 1)
        self.assertIsNone(bridge.overlay.get((1, 2, 0), now))

        citizen_rep = {
            "street_name": "Ung Văn Khiêm",
            "depth_m": 0.36,
            "latitude": 10.8081,
            "longitude": 106.7181,
            "timestamp": now + 60,
            "source_type": "citizen",
            "source_id": "user_25125010",
            "edge_ids": [(1, 2, 0)],
        }
        ok2, committed = bridge.ingest_report(citizen_rep)
        self.assertTrue(ok2)
        self.assertTrue(committed.verified)
        self.assertGreaterEqual(committed.confidence, 0.90)
        state = bridge.overlay.get((1, 2, 0), now + 60)
        self.assertIsNotNone(state)
        self.assertGreaterEqual(state.depth_m, 0.36)

    def test_rss_default_confidence(self):
        rep = HazardReport.from_source({"street": "Đinh Bộ Lĩnh", "source_type": "rss_news"})
        self.assertEqual(rep.confidence, 0.85)


def test_bridge_uses_mock_when_filter_import_fails(monkeypatch):
    # A fresh module namespace also exercises startup when the real filter has
    # already been imported by another test in this process.
    spec = importlib.util.find_spec("smartroute.hazard_parser.consensus_adapter")
    adapter = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "smartroute.crowd_consensus.filter", None)
    spec.loader.exec_module(adapter)

    bridge = adapter.ConsensusBridge()
    assert isinstance(bridge.duy_filter.__self__, adapter.MockDuyConsensusFilter)
    report = {"street_name": "D5", "depth_m": 0.25, "timestamp": 100, "edge_ids": [(1, 2, 0)]}
    assert not bridge.ingest_report(report)[0]
    verified, committed = bridge.ingest_report({**report, "timestamp": 110})
    assert verified and committed.depth_m == 0.25
    assert bridge.overlay.get((1, 2, 0), 110) is not None


if __name__ == "__main__":
    unittest.main()
