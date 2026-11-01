"""Unit tests for In-Memory Ephemeral Delta Overlay (M6 / Data Layer 3).

Author: Lê Quang Nguyên Phúc (feat/llm-hazard-parser)
"""

import math
import threading
import time
import pytest
from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
from smartroute.hazard_parser.models import (
    HazardType,
    ParsedHazardReport,
    SeverityLevel,
)


def test_delta_overlay_registration_and_lookup():
    overlay = InMemoryDeltaOverlay(default_ttl_s=3600.0)
    rep = ParsedHazardReport(
        street_name="Nguyễn Hữu Cảnh",
        hazard_type=HazardType.FLOOD,
        depth_m=0.40,
        severity=SeverityLevel.CRITICAL,
        edge_ids=[(1001, 1002, 0), (1002, 1003, 0)],
        timestamp=1000.0,
    )
    count = overlay.register_hazard(rep)
    assert count == 2

    # Lookup at t = 1000.0 (t_report)
    state = overlay.get((1001, 1002, 0), t=1000.0)
    assert state is not None
    assert state.depth_m == 0.40
    assert state.street_name == "Nguyễn Hữu Cảnh"
    assert "FLOOD" in state.flags

    # Causal temporal check: query before incident occurred returns None
    assert overlay.get((1001, 1002, 0), t=999.0) is None
    assert overlay.get((1001, 1002, 0), t=-1.0) is None


def test_exponential_decay():
    overlay = InMemoryDeltaOverlay(default_decay_lambda_per_s=0.001)
    rep = ParsedHazardReport(
        street_name="Ung Văn Khiêm",
        hazard_type=HazardType.FLOOD,
        depth_m=0.50,
        timestamp=0.0,
        edge_ids=[(2001, 2002, 0)],
    )
    overlay.register_hazard(rep)

    # At t = 693s (~ ln(2)/0.001), depth should be halved to ~ 0.25m
    state_half = overlay.get((2001, 2002, 0), t=693.15)
    assert state_half is not None
    assert pytest.approx(state_half.depth_m, 0.02) == 0.25


def test_dynamic_closure_unlocking_under_decay():
    """Water >= 0.50m is CLOSED initially, but drops CLOSED when decayed < 0.50m."""
    overlay = InMemoryDeltaOverlay(default_decay_lambda_per_s=0.002)
    rep = ParsedHazardReport(
        street_name="Nguyễn Hữu Cảnh",
        hazard_type=HazardType.FLOOD,
        depth_m=0.60,
        timestamp=0.0,
        edge_ids=[(1001, 1002, 0)],
    )
    overlay.register_hazard(rep)

    # At t = 0s: depth 0.60m -> CLOSED
    s0 = overlay.get((1001, 1002, 0), t=0.0)
    assert s0 is not None
    assert "CLOSED" in s0.flags

    # At t = 200s: 0.60 * exp(-0.002 * 200) = 0.60 * exp(-0.4) ~= 0.402m (< 0.50m)
    s200 = overlay.get((1001, 1002, 0), t=200.0)
    assert s200 is not None
    assert s200.depth_m < 0.50
    assert "CLOSED" not in s200.flags
    assert "FLOOD" in s200.flags


def test_construction_retains_closure():
    """Construction barricades stay CLOSED regardless of query timestamp."""
    overlay = InMemoryDeltaOverlay(default_ttl_s=3600.0)
    rep = ParsedHazardReport(
        street_name="Xô Viết Nghệ Tĩnh",
        hazard_type=HazardType.CONSTRUCTION,
        timestamp=0.0,
        edge_ids=[(4001, 4002, 0)],
    )
    overlay.register_hazard(rep)

    st = overlay.get((4001, 4002, 0), t=1800.0)
    assert st is not None
    assert "CLOSED" in st.flags
    assert "CONSTRUCTION" in st.flags


def test_safety_hold_freezes_decay():
    overlay = InMemoryDeltaOverlay(default_decay_lambda_per_s=0.005)
    rep = ParsedHazardReport(
        street_name="Đinh Bộ Lĩnh",
        hazard_type=HazardType.FLOOD,
        depth_m=0.45,
        timestamp=0.0,
        edge_ids=[(3001, 3002, 0)],
    )
    overlay.register_hazard(rep)

    # Enable Safety Hold
    overlay.set_safety_hold(True)
    assert overlay.safety_hold_active is True

    # Check at t = 500s: depth remains peak 0.45m
    state_held = overlay.get((3001, 3002, 0), t=500.0)
    assert state_held is not None
    assert state_held.depth_m == 0.45

    # Disable Safety Hold
    overlay.set_safety_hold(False)
    state_decayed = overlay.get((3001, 3002, 0), t=500.0)
    assert state_decayed is None


def test_automated_environmental_triggers():
    overlay = InMemoryDeltaOverlay()

    # Normal conditions
    active = overlay.evaluate_environmental_triggers(
        river_stage_m=1.20, rainfall_rate_mm_h=5.0
    )
    assert active is False
    assert overlay.safety_hold_active is False

    # Warning Level 3 tide (>= 1.60m)
    active = overlay.evaluate_environmental_triggers(river_stage_m=1.65)
    assert active is True
    assert overlay.safety_hold_active is True

    # Torrential rainfall (>= 15.0 mm/h)
    active = overlay.evaluate_environmental_triggers(
        river_stage_m=1.10, rainfall_rate_mm_h=25.0
    )
    assert active is True

    # Submergence abates
    active = overlay.evaluate_environmental_triggers(
        river_stage_m=1.30, rainfall_rate_mm_h=2.0
    )
    assert active is False


def test_purge_stale_cleans_memory():
    overlay = InMemoryDeltaOverlay(
        default_ttl_s=100.0, default_decay_lambda_per_s=0.01
    )
    rep1 = ParsedHazardReport(
        street_name="Street1",
        hazard_type=HazardType.FLOOD,
        depth_m=0.20,
        timestamp=0.0,
        edge_ids=[(1, 2, 0)],
    )
    rep2 = ParsedHazardReport(
        street_name="Street2",
        hazard_type=HazardType.CONSTRUCTION,
        timestamp=0.0,
        edge_ids=[(3, 4, 0)],
    )
    overlay.register_hazard(rep1)
    overlay.register_hazard(rep2)
    assert len(overlay) == 2

    # At t = 200s, rep1 is both decayed < 0.05m and past TTL; rep2 is past TTL (100s)
    purged = overlay.purge_stale(current_time=200.0)
    assert purged == 2
    assert len(overlay) == 0


def test_thread_safety():
    overlay = InMemoryDeltaOverlay()
    errors = []

    def writer():
        try:
            for i in range(100):
                rep = ParsedHazardReport(
                    street_name=f"Street_{i%5}",
                    depth_m=0.1 + (i % 5) * 0.05,
                    edge_ids=[(i, i + 1, 0)],
                    timestamp=time.time(),
                )
                overlay.register_hazard(rep)
                time.sleep(0.0001)
        except Exception as e:
            errors.append(e)

    def reader():
        try:
            for i in range(200):
                overlay.get((i % 100, (i % 100) + 1, 0), time.time())
                overlay.all_active_hazards()
                time.sleep(0.0001)
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=writer) for _ in range(3)] + [
        threading.Thread(target=reader) for _ in range(3)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(errors) == 0


def test_malformed_report_preserved_for_safety_failure():
    """Adversarial/malformed non-finite depth must be preserved so downstream fails closed."""
    overlay = InMemoryDeltaOverlay(updated_at=0.0)
    rep = ParsedHazardReport(
        street_name="Nguyễn Hữu Cảnh",
        hazard_type=HazardType.FLOOD,
        depth_m=math.nan,
        timestamp=0.0,
        edge_ids=[(1001, 1002, 0)],
    )
    overlay.register_hazard(rep)
    state = overlay.get((1001, 1002, 0), t=10.0)
    assert state is not None
    assert math.isnan(state.depth_m)


def test_staleness_detection_configurable():
    """Overlay accurately flags stale feeds beyond stale_threshold_s."""
    overlay = InMemoryDeltaOverlay(stale_threshold_s=900.0, updated_at=1000.0)
    assert overlay.is_stale(1800.0) is False  # 800s <= 900s
    assert overlay.is_stale(1950.0) is True  # 950s > 900s
