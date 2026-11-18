import json
import math

import pytest

from smartroute.routing.config import CONFIG
from smartroute.routing.stubs import DictOverlay, ReferenceSignalDelay
from smartroute.routing.types import (
    CostBreakdown,
    HazardState,
    RouteResult,
    RouteStatus,
    Vehicle,
    edge_from_string,
    edge_to_string,
)


def test_edge_json():
    edge = (123, 456, 2)
    assert edge_from_string(json.loads(json.dumps(edge_to_string(edge)))) == edge
    with pytest.raises(ValueError):
        edge_from_string("1:2")
    with pytest.raises(ValueError):
        edge_from_string("1:x:3")


def test_result_json():
    result = RouteResult(status=RouteStatus.OK, nodes=[1], arrival_times=[0.0])
    payload = result.to_dict()
    assert json.loads(json.dumps(payload, allow_nan=False)) == payload
    assert RouteResult.from_dict(payload).to_dict() == payload
    assert "latency_ms" not in payload
    assert "latency_ms" in result.to_dict(include_telemetry=True)
    unavailable = RouteResult(status=RouteStatus.NO_SAFE_ROUTE, total_time_s=math.inf)
    assert unavailable.to_dict()["total_time_s"] is None
    assert RouteResult.from_dict(unavailable.to_dict()).total_time_s == math.inf


def test_vehicle_and_config():
    assert [v.h_safe for v in Vehicle] == [0.20, 0.25, 0.30, 0.50]
    assert Vehicle.SUV.car_like and not Vehicle.SCOOTER_AUTO.car_like
    assert (
        0.4
        <= min(CONFIG["congestion_by_hour"])
        <= max(CONFIG["congestion_by_hour"])
        <= 1
    )
    assert CostBreakdown(1, 2, 3).total == 6


def test_signal():
    assert ReferenceSignalDelay()(90, 30, 1.2) == pytest.approx(40.5, abs=1e-9)
    for args in [(-1, 30, 1), (0, 0, 1), (90, 30, -1)]:
        with pytest.raises(ValueError):
            ReferenceSignalDelay()(*args)


def test_overlay_decay_ttl_closed():
    edge = (1, 2, 0)
    overlay = DictOverlay({edge: HazardState(0.30, t_report=0)}, ttl_s=10000)
    assert overlay.get(edge, 60).depth_m == pytest.approx(0.30 * math.exp(-0.018))
    assert overlay.get(edge, 6000) is None
    # Reads do not mutate history: earlier queries remain reproducible.
    assert overlay.get(edge, 0).depth_m == 0.30
    assert overlay.get(edge, -1) is None
    assert overlay.get((2, 3, 0), 0) is None
    assert DictOverlay({edge: HazardState(0.3)}, ttl_s=60).get(edge, 60) is None
    closed = DictOverlay({edge: HazardState(0.3, frozenset({"CLOSED"}))}, ttl_s=1)
    assert "CLOSED" in closed.get(edge, 100000).flags
    assert closed.is_stale(100000)
    assert not closed.is_stale(0)
    with pytest.raises(ValueError):
        DictOverlay({}, ttl_s=-1)
