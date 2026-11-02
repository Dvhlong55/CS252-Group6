"""Integration tests for Team Inter-Module Bridges (Bảo Router & Long UI).

Author: Lê Quang Nguyên Phúc (feat/llm-hazard-parser)
"""

import time
import pytest
from smartroute_integrations.overlay import overlay, InMemoryDeltaOverlay, get_global_overlay
from smartroute.hazard_parser.models import HazardState, ParsedHazardReport, HazardType


def test_smartroute_integrations_overlay_singleton():
    assert overlay is not None
    assert isinstance(overlay, InMemoryDeltaOverlay)
    assert overlay is get_global_overlay()


def test_hazard_overlay_protocol_compliance():
    """Verify overlay implements all methods required by Bảo's HazardOverlay protocol."""
    now = time.time()
    assert hasattr(overlay, "get")
    assert callable(overlay.get)

    assert hasattr(overlay, "is_stale")
    assert callable(overlay.is_stale)

    # Calling is_stale returns a boolean
    assert isinstance(overlay.is_stale(now), bool)

    # Calling get on non-existent edge returns None
    assert overlay.get((9999, 8888, 0), now) is None

    # Register an edge and verify get returns HazardState
    rep = ParsedHazardReport(
        street_name="Bạch Đằng",
        hazard_type=HazardType.FLOOD,
        depth_m=0.30,
        timestamp=now,
        edge_ids=[(5001, 5002, 0)],
    )
    overlay.register_hazard(rep)

    state = overlay.get((5001, 5002, 0), now)
    assert state is not None
    assert isinstance(state, HazardState)
    assert state.depth_m == 0.30
    assert hasattr(state, "is_flood")
    assert hasattr(state, "is_closed")
    assert state.is_flood is True


def test_input_understanding_reexport():
    """Verify backwards-compatibility re-export from src/input_understanding."""
    from input_understanding.hazard_parser import (
        LLMHazardParser,
        ParsedHazardReport,
        InMemoryDeltaOverlay,
        ConsensusBridge,
    )

    assert LLMHazardParser is not None
    assert ParsedHazardReport is not None
    assert InMemoryDeltaOverlay is not None
    assert ConsensusBridge is not None


def test_smartroute_integrations_bridges():
    """Verify smartroute_integrations bridges export required symbols for Bao's adapters.py."""
    # 1. Clearance bridge (Duy/Bao contract)
    from smartroute_integrations.clearance import H_SAFE

    assert H_SAFE["SCOOTER_AUTO"] == 0.20
    assert H_SAFE["SEDAN"] == 0.25
    assert H_SAFE["MOTORBIKE_MANUAL"] == 0.30
    assert H_SAFE["SUV"] == 0.50

    # 2. Signal delay bridge (Toàn/Bao Webster contract)
    from smartroute_integrations.signal import signal_delay

    # 90s Red, 30s Green, CF=1.2 -> (90^2 / (2 * 120)) * 1.2 = (8100 / 240) * 1.2 = 33.75 * 1.2 = 40.5s
    assert signal_delay(90, 30, 1.2) == pytest.approx(40.5, abs=1e-6)
