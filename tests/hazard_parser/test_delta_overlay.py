"""Unit tests for In-Memory Ephemeral Delta Overlay (M6 / Data Layer 3).

Author: Lê Quang Nguyên Phúc (feat/llm-hazard-parser)
"""

import math
import threading
import time
import pytest
from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
from smartroute.hazard_parser.models import HazardType, ParsedHazardReport, SeverityLevel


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
    # 0.45 * exp(-0.005 * 500) = 0.45 * exp(-2.5) ~= 0.036m (< 0.05m cutoff returns None)
    assert state_decayed is None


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
