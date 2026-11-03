import math
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from smartroute.routing.adapters import load_integrations
from smartroute.routing.costs import ReferenceCost, flood_cost, speed_mps
from smartroute.routing.search import check_fifo
from smartroute.routing.stubs import DictOverlay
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
        (0.5, Vehicle.SUV, 288),
        (0.501, Vehicle.SUV, math.inf),
        (0.2, Vehicle.SCOOTER_AUTO, 288),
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
