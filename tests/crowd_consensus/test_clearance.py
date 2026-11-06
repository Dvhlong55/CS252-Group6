"""Unit tests for Vehicle Clearance Database, Profile Persistence, and Unlisted Queue.

Author: Pham Trung Duy (25125010) - feat/crowd-probability
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

# Add src and root to sys.path
_ROOT = str(Path(__file__).resolve().parent.parent.parent)
_SRC = str(Path(__file__).resolve().parent.parent.parent / "src")
for p in (_ROOT, _SRC):
    if p not in sys.path:
        sys.path.insert(0, p)

from smartroute.crowd_consensus.clearance import (
    DEFAULT_TIER_H_SAFE,
    VehicleDatabase,
    VehicleProfile,
    get_vehicle_clearance,
    load_user_vehicle_profile,
    record_unlisted_vehicle,
    save_user_vehicle_profile,
    sync_unlisted_queue,
)
import smartroute_integrations.clearance as bridge_clearance


class TestVehicleClearance(unittest.TestCase):
    def test_dataset_size_and_coverage(self):
        db = VehicleDatabase()
        self.assertGreaterEqual(db.count, 100, f"Expected at least 100 vehicles in dataset, got {db.count}")

    def test_exact_lookups(self):
        # Scooter
        v1 = get_vehicle_clearance("Honda Vision")
        self.assertEqual(v1.tier, "SCOOTER_AUTO")
        self.assertAlmostEqual(v1.h_safe_m, 0.20, delta=1e-4)

        # Sedan
        v2 = get_vehicle_clearance("Toyota Vios")
        self.assertEqual(v2.tier, "SEDAN")
        self.assertAlmostEqual(v2.h_safe_m, 0.25, delta=1e-4)

        # Manual motorbike
        v3 = get_vehicle_clearance("Wave Alpha")
        self.assertEqual(v3.tier, "MOTORBIKE_MANUAL")
        self.assertAlmostEqual(v3.h_safe_m, 0.30, delta=1e-4)

        # High-clearance SUV
        v4 = get_vehicle_clearance("Ford Ranger")
        self.assertEqual(v4.tier, "SUV")
        self.assertAlmostEqual(v4.h_safe_m, 0.50, delta=1e-4)

        # Electric 2W
        v5 = get_vehicle_clearance("VinFast Klara S")
        self.assertEqual(v5.tier, "MOTORBIKE_MANUAL")
        self.assertGreaterEqual(v5.h_safe_m, 0.30)

    def test_fuzzy_search(self):
        # "vios" should match Toyota Vios
        v1 = get_vehicle_clearance("vios")
        self.assertIn("vios", v1.model.lower())

        # "sh 150" should match SH 150i
        v2 = get_vehicle_clearance("sh 150")
        self.assertIn("sh", v2.model.lower())

        # "cx5" should match Mazda CX-5
        v3 = get_vehicle_clearance("cx5")
        self.assertIn("cx", v3.model.lower())

    def test_custom_h_safe_override(self):
        custom = get_vehicle_clearance("Xe do gac chan", fallback_tier="SCOOTER_AUTO", custom_h_safe_m=0.35)
        self.assertTrue(custom.is_custom)
        self.assertAlmostEqual(custom.h_safe_m, 0.35, delta=1e-4)

    def test_user_profile_persistence(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            tmp_path = Path(tmp.name)

        try:
            prof = get_vehicle_clearance("Honda Lead 125")
            save_user_vehicle_profile(prof, filepath=tmp_path)

            loaded = load_user_vehicle_profile(filepath=tmp_path)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.model, "Lead 125")
            self.assertAlmostEqual(loaded.h_safe_m, 0.20, delta=1e-4)
            self.assertEqual(loaded.tier, "SCOOTER_AUTO")
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

    def test_unlisted_vehicle_queue_and_sync(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            tmp_queue = Path(tmp.name)
            tmp_queue.write_text("[]", encoding="utf-8")

        try:
            # User enters a strange prototype vehicle not in dataset
            unknown_name = "Thaco Frontier K200"
            prof = get_vehicle_clearance(
                query=unknown_name,
                fallback_tier="SUV",
                log_if_unlisted=True,
                queue_path=tmp_queue,
            )
            self.assertEqual(prof.tier, "SUV")
            self.assertAlmostEqual(prof.h_safe_m, 0.50, delta=1e-4)

            # Verify queued in outbox
            queue_data = json.loads(tmp_queue.read_text(encoding="utf-8"))
            self.assertEqual(len(queue_data), 1)
            self.assertEqual(queue_data[0]["query"], unknown_name)
            self.assertEqual(queue_data[0]["chosen_tier"], "SUV")

            # Test sync unloads the queue
            sync_result = sync_unlisted_queue(queue_path=tmp_queue, mock_server_ack=True)
            self.assertEqual(sync_result["status"], "success")
            self.assertEqual(sync_result["synced_count"], 1)

            # Queue should now be empty after sync
            queue_after = json.loads(tmp_queue.read_text(encoding="utf-8"))
            self.assertEqual(len(queue_after), 0)
        finally:
            if tmp_queue.exists():
                tmp_queue.unlink()

    def test_integration_bridge_contract(self):
        """Verify smartroute_integrations.clearance matches cross-module contract."""
        h_safe = bridge_clearance.H_SAFE
        self.assertIsInstance(h_safe, dict)
        self.assertEqual(h_safe["SCOOTER_AUTO"], 0.20)
        self.assertEqual(h_safe["SEDAN"], 0.25)
        self.assertEqual(h_safe["MOTORBIKE_MANUAL"], 0.30)
        self.assertEqual(h_safe["SUV"], 0.50)


if __name__ == "__main__":
    unittest.main()
