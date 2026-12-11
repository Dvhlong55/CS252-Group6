"""Tests for ClaimFinal D5 (Credit-Score User Trust) and D13 (Static 4 cm LUT)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

_SRC = str(Path(__file__).resolve().parents[2] / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from flood_predictor.safety_buffer import _water_drag_multiplier
from smartroute.crowd_consensus.filter import CrowdConsensusFilter, UserTrustStore
from smartroute.routing.costs import water_drag_factor


def test_d5_two_new_accounts_cannot_sybil_block_road():
    store = UserTrustStore()
    flt = CrowdConsensusFilter(trust_store=store)
    r1 = {
        "street": "Ung Văn Khiêm",
        "depth_m": 0.30,
        "timestamp": 1000.0,
        "coordinates": [10.80620, 106.71650],
        "reporter_id": "new_user_1",
    }
    r2 = {
        "street": "Ung Văn Khiêm",
        "depth_m": 0.30,
        "timestamp": 1060.0,
        "coordinates": [10.80625, 106.71655],
        "reporter_id": "new_user_2",
    }
    verified, prob, _ = flt.evaluate(r2, [r1])
    assert not verified
    assert prob < 0.60


def test_d5_two_trusted_users_confirm_and_asymmetric_penalty_applies():
    store = UserTrustStore()
    store.set_score("vip_1", 760.0, now=1000.0)
    store.set_score("vip_2", 760.0, now=1000.0)
    flt = CrowdConsensusFilter(trust_store=store)

    r1 = {
        "street": "Ung Văn Khiêm",
        "depth_m": 0.28,
        "timestamp": 1000.0,
        "coordinates": [10.80620, 106.71650],
        "reporter_id": "vip_1",
    }
    r2 = {
        "street": "Ung Văn Khiêm",
        "depth_m": 0.30,
        "timestamp": 1060.0,
        "coordinates": [10.80625, 106.71655],
        "reporter_id": "vip_2",
    }
    verified, prob, _ = flt.evaluate(r2, [r1])
    assert verified
    assert prob >= 0.80

    # Asymmetric update: 1 false report drops 3x reward (45 vs 15)
    before = store.get_score("vip_1")
    after = store.record_outcome("vip_1", False, now=1100.0)
    assert math.isclose(before - after, 45.0, abs_tol=1.0)

    # Below 200 falls into shadow-ban (zero weight)
    store.set_score("spammer", 150.0, now=1100.0)
    assert store.get_trust_probability("spammer", now=1100.0) == 0.0


def test_d13_static_4cm_lookup_table_deadzone_and_steps():
    # 0-4 cm dead-zone has no slowdown
    assert water_drag_factor(0.02, 0.24) == 1.00
    assert water_drag_factor(0.04, 0.24) == 1.00
    assert _water_drag_multiplier(0.03, 0.24) == 1.00

    # 12 cm for 24 cm scooter -> 12-16 cm bucket = 2.10; for 50 cm SUV -> 1.15
    assert water_drag_factor(0.12, 0.24) == 2.10
    assert water_drag_factor(0.12, 0.50) == 1.15
    assert _water_drag_multiplier(0.12, 0.24) == 2.10
    assert _water_drag_multiplier(0.12, 0.50) == 1.15

    # Hard safety gate at or above H_safe
    assert math.isinf(water_drag_factor(0.24, 0.24))
