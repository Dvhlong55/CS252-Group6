import math
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from smartroute.routing.adapters import load_integrations
from smartroute.routing.costs import (
    ReferenceCost,
    flood_cost,
    speed_mps,
    traffic_speed_factor,
)
from smartroute.routing.search import check_fifo
from smartroute.routing.stubs import DictOverlay
from smartroute.routing.temporal import ForecastOverlay
from smartroute.routing.types import HazardState, Vehicle

EDGE = (0, 1, 0)
DATA = {"length": 960.0, "speed_base_mps": 10.0, "car_ok": True}


@pytest.mark.parametrize(
    "depth,vehicle,expected",
    [
        (0.3, Vehicle.SUV, 202.6666666667),
        (0.3, Vehicle.SCOOTER_AUTO, math.inf),
        (0.049, Vehicle.SUV, 96),
        (0.05, Vehicle.SUV, 96),
        # QĐ2 / F-0001: depth equal to H_safe is already impassable.
        (0.499, Vehicle.SUV, 96 * (1 + 2 * 0.449 / 0.45)),
        (0.5, Vehicle.SUV, math.inf),
        (0.501, Vehicle.SUV, math.inf),
        (0.199, Vehicle.SCOOTER_AUTO, 96 * (1 + 2 * 0.149 / 0.15)),
        (0.2, Vehicle.SCOOTER_AUTO, math.inf),
        (0.201, Vehicle.SCOOTER_AUTO, math.inf),
    ],
)
def test_flood_tiers(depth, vehicle, expected):
    assert flood_cost(96, depth, vehicle.h_safe) == pytest.approx(expected, abs=0.01)


def test_models_and_signals():
    data = {**DATA, "signal": True, "red_s": 90, "green_s": 30, "signal_cf": 1.2}
    assert ReferenceCost("V1")(EDGE, data, 0, Vehicle.SUV)[0] == 96
    assert ReferenceCost("V1").objective_unit == "m"
    assert ReferenceCost("V2")(EDGE, data, 0, Vehicle.SUV)[0] == 136.5
    w, b = ReferenceCost("V3", congestion_factor=0.5)(EDGE, data, 0, Vehicle.SUV)
    assert w == 232.5 and b.total == w
    assert ReferenceCost("V3")(EDGE, DATA, 0, Vehicle.SUV)[0] >= 96
    for model in ("V1", "V2", "V3"):
        assert (
            ReferenceCost(model)(EDGE, {**DATA, "car_ok": False}, 0, Vehicle.SUV)[0]
            == math.inf
        )
    assert (
        ReferenceCost("V2")(EDGE, {**DATA, "car_ok": False}, 0, Vehicle.SCOOTER_AUTO)[0]
        == 96
    )


def test_hazards():
    for state in [
        HazardState(0.3),
        HazardState(0, frozenset({"CLOSED"})),
        HazardState(float("nan")),
    ]:
        overlay = DictOverlay({EDGE: state}, decay_per_min=0)
        w, b = ReferenceCost("V3", overlay=overlay, congestion_factor=1)(
            EDGE, DATA, 0, Vehicle.SCOOTER_AUTO
        )
        assert w == b.hazard_s == math.inf
    overlay = DictOverlay({EDGE: HazardState(0.3)}, decay_per_min=0)
    w, b = ReferenceCost("V3", overlay=overlay, congestion_factor=1)(
        EDGE, DATA, 0, Vehicle.SUV
    )
    assert w == pytest.approx(202.6666667) and b.total == w


def test_gaussian_traffic_at_local_peaks():
    # Epoch 0 is 07:00 ICT. Peaks are 08:00 and 17:45 with sigma = one hour.
    for peak in (3600, 10.75 * 3600):
        assert traffic_speed_factor(peak) == pytest.approx(0.4)
        shoulder = 1 - 0.6 * math.exp(-0.5)
        assert traffic_speed_factor(peak - 3600) == pytest.approx(shoulder)
        assert traffic_speed_factor(peak + 3600) == pytest.approx(shoulder)
        assert traffic_speed_factor(peak + 86400) == pytest.approx(0.4)


def test_water_drag_only_slows_rolling_motion():
    overlay = DictOverlay({EDGE: HazardState(0.30)}, decay_per_min=0, ttl_s=7200)
    # C_queue pinned at its peak floor 0.4: T_signal = 33.75 / 0.4 (QĐ8).
    cost = ReferenceCost("V3", overlay=overlay, queue_factor=0.4)
    w, parts = cost(EDGE, {**DATA, "signal": True}, 3600, Vehicle.SUV)
    drag = 1 + 2 * (0.30 - 0.05) / (0.50 - 0.05)
    transit = 960 / (10 * 0.4 / drag)
    assert parts.drive_s == pytest.approx(240)
    assert parts.hazard_s == pytest.approx(transit - 240)
    assert parts.signal_s == pytest.approx(84.375)
    assert w == pytest.approx(transit + 84.375)
    assert parts.total == pytest.approx(w)


@pytest.mark.parametrize(
    "diameter,length,speed,delay",
    [
        (0.2, 100, 10, 0.6),
        (0.5, 100, 10, 1.5),
        (0.8, 100, 10, 2.4),
        (0.8, 5, 10, 0.75),
        (0.5, 100, 3, 0),
        (0, 100, 10, 0),
    ],
)
def test_pothole_delay(diameter, length, speed, delay):
    state = HazardState(
        flags=frozenset({"POTHOLE"}), pothole_diameter_m=diameter, severity="HIGH"
    )
    cost = ReferenceCost(
        "V3", overlay=DictOverlay({EDGE: state}), congestion_factor=1, queue_factor=1
    )
    data = dict(length=length, speed_base_mps=speed, signal=True)
    value, parts = cost(EDGE, data, 0, Vehicle.SUV)
    assert parts.drive_s == pytest.approx(length / speed)
    assert parts.signal_s == pytest.approx(33.75)
    assert parts.hazard_s == pytest.approx(delay)
    assert value == pytest.approx(length / speed + 33.75 + delay)


@pytest.mark.parametrize("severity,delay", [(None, 1.5), ("LOW", 0.6), ("HIGH", 2.4)])
def test_legacy_unsized_pothole(severity, delay):
    # External overlay states can predate the new diameter field.
    state = SimpleNamespace(depth_m=0, flags={"POTHOLE"}, severity=severity)
    cost = ReferenceCost(
        "V3", overlay=ForecastOverlay({EDGE: [(0, state)]}), congestion_factor=1
    )
    assert cost(EDGE, DATA, 0, Vehicle.SUV)[1].hazard_s == pytest.approx(delay)


def test_pothole_uses_wet_speed_and_obeys_closures_and_expiry():
    flags = frozenset({"POTHOLE"})
    state = HazardState(0.2, flags, pothole_diameter_m=0.5)
    overlay = DictOverlay({EDGE: state}, decay_per_min=0, ttl_s=60)
    cost = ReferenceCost("V3", overlay=overlay, congestion_factor=1)
    # Scooter at exactly its clearance is forbidden (QĐ2: H >= H_safe, F-0001).
    assert math.isinf(cost(EDGE, DATA, 0, Vehicle.SCOOTER_AUTO)[0])
    # SUV at the same depth moves at 6 m/s, so only 10*(1/4 - 1/6) is added.
    assert cost(EDGE, DATA, 0, Vehicle.SUV)[0] == pytest.approx(
        160 + 10 * (1 / 4 - 1 / 6)
    )
    assert cost(EDGE, DATA, 60, Vehicle.SUV)[1].hazard_s == 0
    for blocked in [HazardState(0.21, flags), HazardState(0, flags | {"CLOSED"})]:
        cost = ReferenceCost(
            "V3", overlay=DictOverlay({EDGE: blocked}), congestion_factor=1
        )
        assert math.isinf(cost(EDGE, DATA, 0, Vehicle.SCOOTER_AUTO)[0])


@pytest.mark.parametrize("diameter", [-1, math.inf, math.nan])
def test_invalid_pothole_diameter(diameter):
    state = HazardState(flags=frozenset({"POTHOLE"}), pothole_diameter_m=diameter)
    cost = ReferenceCost("V3", overlay=DictOverlay({EDGE: state}))
    with pytest.raises(ValueError, match="diameter"):
        cost(EDGE, DATA, 0, Vehicle.SUV)


def test_invalid():
    for cf in [0, -1, 1.01, math.nan]:
        with pytest.raises(ValueError):
            ReferenceCost("V3", congestion_factor=cf)
    with pytest.raises(ValueError):
        ReferenceCost("V0")
    for data in [
        {**DATA, "length": -1},
        {**DATA, "speed_base_mps": 0},
        {**DATA, "length": math.nan},
    ]:
        with pytest.raises(ValueError):
            ReferenceCost("V2")(EDGE, data, 0, Vehicle.SUV)
    assert speed_mps("primary", Vehicle.SUV) == pytest.approx(40 / 3.6)
    assert speed_mps(["service", "primary"], Vehicle.SUV) == pytest.approx(15 / 3.6)
    assert speed_mps("unknown", Vehicle.SUV, "10 mph") == pytest.approx(4.4704)
    assert speed_mps("primary_link", Vehicle.SUV, ["30", "50"]) == pytest.approx(
        30 / 3.6
    )
    assert speed_mps("primary", Vehicle.SUV, "signals") == pytest.approx(40 / 3.6)


@given(length=st.floats(0.01, 10000), speed=st.floats(0.1, 20), cf=st.floats(0.01, 1))
def test_lower_bound(length, speed, cf):
    w, b = ReferenceCost("V3", congestion_factor=cf)(
        EDGE, {"length": length, "speed_base_mps": speed}, 0, Vehicle.SUV
    )
    assert w >= length / 20 - 1e-8 and b.total == w


def test_fifo_snapshot(toy_graph):
    overlay = DictOverlay({EDGE: HazardState(0.3)}, ttl_s=10000)
    for model in ("V1", "V2", "V3"):
        fn = ReferenceCost(model, overlay=overlay, snapshot_at=0)
        assert check_fifo(fn, toy_graph, Vehicle.SUV, range(0, 8000, 60)) == []
    # An inf->finite transition is non-FIFO, irrespective of the finite slope.
    raw = ReferenceCost("V3", overlay=overlay)
    assert check_fifo(raw, toy_graph, Vehicle.SCOOTER_AUTO, [0, 8000])


def test_adapters_missing_and_present(monkeypatch):
    import smartroute.routing.adapters as adapters

    def missing(name):
        raise ModuleNotFoundError(name=name)

    monkeypatch.setattr(adapters, "import_module", missing)
    fallback = load_integrations()
    assert fallback.label == "reference"
    reference = ReferenceCost("V3", congestion_factor=1)
    modules = {
        "weff": SimpleNamespace(W_eff=reference),
        "signal": SimpleNamespace(
            signal_delay=lambda R, G, CF: R * R / (2 * (R + G)) * CF
        ),
        "overlay": SimpleNamespace(overlay=DictOverlay()),
        "clearance": SimpleNamespace(H_SAFE={v.value: v.h_safe for v in Vehicle}),
    }
    monkeypatch.setattr(adapters, "import_module", lambda name: modules[name])
    bindings = load_integrations({key: key for key in modules})
    fn = ReferenceCost("V3", integrations=bindings, congestion_factor=1)
    assert fn(EDGE, DATA, 0, Vehicle.SUV) == reference(EDGE, DATA, 0, Vehicle.SUV)
    assert "weff=dung" in fn.label
    assert bindings.signal(90, 30, 1.2) == 40.5
