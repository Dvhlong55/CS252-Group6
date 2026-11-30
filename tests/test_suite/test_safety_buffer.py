"""Tests for water rising rate (dH/dt), Safety Buffer, Point of No Return, and rain surge."""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter

import networkx as nx
import pytest

from src.flood_predictor import (
    EdgeSafetyBuffer,
    FutureFloodForecaster,
    RouteSafetyAssessment,
    SafetyBufferStatus,
    WaterRisingRate,
    WaterTrend,
    resolve_h_safe_m,
)
from src.flood_predictor.area_config import atomic_json, fingerprint, load_area_config
from src.flood_predictor.phu_an import export_csv
from src.flood_predictor.road_provider import FixtureRoadProvider

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from smartroute.routing.api import default_graph, plan_route  # noqa: E402
from smartroute.routing.types import RouteResult, RouteStatus, Vehicle  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
AS_OF = "2026-02-20T20:00:00+00:00"


class _InMemoryRoadProvider:
    def __init__(self, payload: dict):
        self.payload = payload

    def load_edges(self, area_id: str) -> dict:
        return deepcopy(self.payload)


@pytest.fixture
def linear_tide_fixtures(tmp_path):
    """Build deterministic linear tide + configurable rain fixtures on synthetic roads.

    Tide rises linearly from 0.80 m at 20:00 UTC to 2.00 m at 00:00 UTC (+0.30 m/h),
    then falls linearly from 2.00 m at 00:00 UTC to 0.20 m at 06:00 UTC (-0.30 m/h).
    Road ``demo-a`` has elevation 1.20 m and tide_to_road_offset_m = 0.0 m (assumed_common_datum):
    - Dry until 21:20 UTC (when tide hits 1.20 m).
    - Rising at exact +0.30 m/h (= 0.50 cm/min = 8.3333e-5 m/s) during [21:20, 00:00].
    - Crosses H_safe = 0.20 m (tide = 1.40 m) at exact 22:00:00 UTC!
    - Crosses H_safe = 0.30 m (tide = 1.50 m) at exact 22:20:00 UTC!
    """
    rain_response = {
        "utc_offset_seconds": 0,
        "hourly_units": {"precipitation": "mm"},
        "hourly": {
            "time": [
                "2026-02-20T19:00",
                "2026-02-20T20:00",
                "2026-02-20T21:00",
                "2026-02-20T22:00",
                "2026-02-20T23:00",
                "2026-02-21T00:00",
                "2026-02-21T01:00",
                "2026-02-21T02:00",
                "2026-02-21T03:00",
            ],
            "precipitation": [0.0] * 9,
        },
    }
    rain_path = tmp_path / "dry_rain.json"
    atomic_json(
        rain_path,
        {
            "provider": "open-meteo",
            "product": "forecast",
            "model": "best_match",
            "requested_latitude": 10.8297,
            "requested_longitude": 106.7226,
            "available_at": AS_OF,
            "response_sha256": fingerprint(rain_response),
            "response": rain_response,
        },
    )
    tide_path = tmp_path / "linear_tide.csv"
    export_csv(
        tide_path,
        [
            {
                "kind": "forecast",
                "station": "Phu An",
                "reported_date_local": "2026-02-21",
                "time_utc": ts,
                "water_level_m": level,
                "value_status": "available",
                "event_type": kind,
                "issued_at": AS_OF,
                "source_sha256": "linear-tide-v1",
                "source_url": "fixture:linear-tide",
                "vertical_datum": "assumed_common_datum",
            }
            for kind, ts, level in (
                ("low", "2026-02-20T20:00:00+00:00", 0.80),
                ("high", "2026-02-21T00:00:00+00:00", 2.00),
                ("low", "2026-02-21T06:00:00+00:00", 0.20),
            )
        ],
    )
    config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
    provider = FixtureRoadProvider(ROOT / "tests/fixtures/area_roads.json")
    forecaster = FutureFloodForecaster(
        config=config,
        road_provider=provider,
        as_of=AS_OF,
        rain_source="open-meteo",
        rain_forecasts=[rain_path],
        phu_an_csv=tide_path,
        output=tmp_path,
    )
    return {
        "forecaster": forecaster,
        "config": config,
        "provider": provider,
        "rain_path": rain_path,
        "tide_path": tide_path,
        "tmp_path": tmp_path,
    }


def _make_corridor_forecaster(
    tmp_path: Path,
    *,
    area_id: str = "binh_thanh_demo",
    tide_path: Path,
    rain_series: dict[datetime, float],
) -> tuple[FutureFloodForecaster, nx.MultiDiGraph]:
    """Create a synthetic 4-edge corridor + escape turnoffs with exact OSM node topology.

    Corridor: 10 --(10:20:0, elev=2.5m)--> 20 --(20:30:0, elev=2.5m)--> 30 --(30:40:0, elev=1.2m)--> 40 --(40:50:0, elev=1.2m)--> 50
    At node 20:
      - escape dry side street: 20:99:0 (elev=2.6m, SAFE)
      - flooded side street:    20:98:0 (elev=1.0m, UNSAFE_NOW)
    At node 30 (immediately before flooded dip 30:40:0):
      - NO side street (only onward 30:40:0) -> Point of No Return is upstream at node 20!
    """
    config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
    config["area_id"] = area_id
    config["edge_overrides"] = {}

    edges_spec = [
        ("10:20:0", 10, 20, 2.5, [[106.7000, 10.7905], [106.7015, 10.7905]]),
        ("20:30:0", 20, 30, 2.5, [[106.7015, 10.7905], [106.7030, 10.7905]]),
        ("30:40:0", 30, 40, 1.2, [[106.7030, 10.7905], [106.7045, 10.7905]]),
        ("40:50:0", 40, 50, 1.2, [[106.7045, 10.7905], [106.7060, 10.7905]]),
        ("20:99:0", 20, 99, 2.6, [[106.7015, 10.7905], [106.7015, 10.7920]]),
        ("20:98:0", 20, 98, 1.0, [[106.7015, 10.7905], [106.7015, 10.7896]]),
    ]
    payload = {
        "schema_version": "1.0",
        "graph_version": f"{area_id}-corridor-v1",
        "crs": "EPSG:4326",
        "area_id": area_id,
        "edges": [
            {
                "edge_id": eid,
                "name": f"Road {eid}",
                "geometry": {"type": "LineString", "coordinates": coords},
                "road_elevation_m": elev,
                "elevation_source": "assumed",
                "vertical_datum": "assumed_common_datum",
                "road_structure_class": "ground",
            }
            for eid, _, _, elev, coords in edges_spec
        ],
    }
    g = nx.MultiDiGraph()
    for eid, u, v, _, _ in edges_spec:
        g.add_edge(u, v, key=0, length=165.0, edge_id=eid)

    forecaster = FutureFloodForecaster(
        config=config,
        road_provider=_InMemoryRoadProvider(payload),
        as_of=AS_OF,
        rain_series=rain_series,
        phu_an_csv=tide_path,
        output=tmp_path / area_id,
    )
    return forecaster, g


def test_rising_rate_forward_central_backward_and_components(linear_tide_fixtures):
    fc = linear_tide_fixtures["forecaster"]

    # 1) Active tidal rising period: 21:30 UTC (tide = 1.25 m, road = 1.20 m -> rising at +0.30 m/h)
    rate_fwd = fc.rising_rate("demo-a", "2026-02-20T21:30:00+00:00", window_minutes=15, method="forward")
    assert isinstance(rate_fwd, WaterRisingRate)
    assert rate_fwd.data_status == "AVAILABLE"
    assert rate_fwd.trend == WaterTrend.RISING
    assert rate_fwd.method_used == "forward"
    assert rate_fwd.dh_dt_m_per_h == pytest.approx(0.30, rel=1e-6)
    assert rate_fwd.dh_dt_cm_per_min == pytest.approx(0.50, rel=1e-6)
    assert rate_fwd.dh_dt_mps == pytest.approx(0.30 / 3600.0, rel=1e-6)
    assert rate_fwd.tidal_dh_dt_mps == pytest.approx(0.30 / 3600.0, rel=1e-6)
    assert rate_fwd.rain_dh_dt_mps == pytest.approx(0.0, abs=1e-12)

    # Central and backward match exact linear slope too.
    rate_cen = fc.rising_rate("demo-a", "2026-02-20T21:45:00+00:00", window_minutes=20, method="central")
    rate_bwd = fc.rising_rate("demo-a", "2026-02-20T21:45:00+00:00", window_minutes=15, method="backward")
    assert rate_cen.method_used == "central"
    assert rate_bwd.method_used == "backward"
    assert rate_cen.dh_dt_m_per_h == pytest.approx(0.30, rel=1e-6)
    assert rate_bwd.dh_dt_m_per_h == pytest.approx(0.30, rel=1e-6)

    # 2) Dry steady period (20:00 UTC: tide 0.80 m << road 1.20 m)
    rate_dry = fc.rising_rate("demo-a", AS_OF, window_minutes=15, method="central")
    assert rate_dry.method_used == "forward"  # gracefully switches at as_of boundary
    assert rate_dry.trend == WaterTrend.STEADY
    assert rate_dry.dh_dt_mps == pytest.approx(0.0, abs=1e-12)

    # 3) Falling tide period (01:00 UTC: tide dropping -0.30 m/h)
    rate_fall = fc.rising_rate("demo-a", "2026-02-21T01:00:00+00:00", window_minutes=15)
    assert rate_fall.trend == WaterTrend.FALLING
    assert rate_fall.dh_dt_m_per_h == pytest.approx(-0.30, rel=1e-6)

    # 4) Exact horizon boundary (as_of + 6h = 02:00 UTC) falls back cleanly to backward
    rate_edge = fc.rising_rate("demo-a", "2026-02-21T02:00:00+00:00", window_minutes=15, method="forward")
    assert rate_edge.data_status == "AVAILABLE"
    assert rate_edge.method_used == "backward"
    assert rate_edge.dh_dt_m_per_h == pytest.approx(-0.30, rel=1e-6)

    # 5) Beyond horizon (as_of + 6h30m) returns honest NO_DATA
    rate_oob = fc.rising_rate("demo-a", "2026-02-21T02:30:00+00:00")
    assert rate_oob.data_status == "NO_DATA"
    assert rate_oob.trend == WaterTrend.NO_DATA
    assert rate_oob.dh_dt_mps is None
    assert "FORECAST_HORIZON_EXCEEDED" in rate_oob.reason_codes

    # 6) Missing-elevation edge returns honest NO_DATA
    rate_missing = fc.rising_rate("demo-missing", "2026-02-20T21:30:00+00:00")
    assert rate_missing.data_status == "NO_DATA"
    assert rate_missing.dh_dt_mps is None
    assert "MISSING_ROAD_ELEVATION_M" in rate_missing.reason_codes

    # Strict JSON serializable
    encoded = json.dumps(rate_fwd.to_dict(), allow_nan=False)
    assert '"trend": "RISING"' in encoded


def test_safety_buffer_statuses_exact_bisection_and_crossing_trap(linear_tide_fixtures):
    fc = linear_tide_fixtures["forecaster"]

    # Recall: demo-a crosses H_safe = 0.20 m at EXACTLY 2026-02-20T22:00:00+00:00!
    # Case A: CRITICAL (mid-segment trap!)
    # At 21:58:00 UTC: H = 0.19 m (<= 0.20 m, passable right now!), time_to_unsafe = 120 s.
    # Crossing takes 180 s -> safety_buffer = 120 - 180 = -60 s <= 0 -> CRITICAL!
    buf_crit = fc.safety_buffer(
        "demo-a",
        "2026-02-20T21:58:00+00:00",
        Vehicle.SCOOTER_AUTO,  # h_safe = 0.20 m
        crossing_time_s=180.0,
        horizon_minutes=120,
        step_minutes=5,
        warning_buffer_s=300.0,
    )
    assert isinstance(buf_crit, EdgeSafetyBuffer)
    assert buf_crit.status == SafetyBufferStatus.CRITICAL
    assert buf_crit.can_enter_safely is False
    assert buf_crit.current_depth_m == pytest.approx(0.19, abs=1e-6)
    assert buf_crit.depth_at_exit_m == pytest.approx(0.205, abs=1e-6)
    assert buf_crit.time_to_unsafe_s == pytest.approx(120.0, abs=1.5)
    assert buf_crit.linear_time_to_unsafe_s == pytest.approx(120.0, abs=1e-3)
    assert buf_crit.safety_buffer_s == pytest.approx(-60.0, abs=1.5)
    assert buf_crit.trend == WaterTrend.RISING

    # Case B: WARNING (passable through exit, but safety_buffer <= 300 s)
    # At 21:55:00 UTC: time_to_unsafe = 300 s, crossing = 60 s -> buffer = 240 s (<= 300 s).
    buf_warn = fc.safety_buffer(
        "demo-a",
        "2026-02-20T21:55:00+00:00",
        0.20,
        crossing_time_s=60.0,
        warning_buffer_s=300.0,
    )
    assert buf_warn.status == SafetyBufferStatus.WARNING
    assert buf_warn.can_enter_safely is True
    assert buf_warn.time_to_unsafe_s == pytest.approx(300.0, abs=1.5)
    assert buf_warn.safety_buffer_s == pytest.approx(240.0, abs=1.5)

    # Case C: SAFE with future breach (at 21:00 UTC road is DRY right now -> dH/dt = 0,
    # linear_time_to_unsafe = None, YET horizon bisection STILL finds exact 22:00 crossing!)
    buf_safe_rising = fc.safety_buffer(
        "demo-a",
        "2026-02-20T21:00:00+00:00",
        0.20,
        speed_mps=5.0,
        horizon_minutes=120,
        warning_buffer_s=300.0,
    )
    assert buf_safe_rising.status == SafetyBufferStatus.SAFE
    assert buf_safe_rising.can_enter_safely is True
    assert buf_safe_rising.current_depth_m == pytest.approx(0.0)
    assert buf_safe_rising.linear_time_to_unsafe_s is None  # dry right now!
    assert buf_safe_rising.time_to_unsafe_s == pytest.approx(3600.0, abs=1.5)  # exact 22:00!
    assert buf_safe_rising.crossing_time_s == pytest.approx(fc.edge_length_m("demo-a") / 5.0)
    assert buf_safe_rising.safety_buffer_s == pytest.approx(
        3600.0 - buf_safe_rising.crossing_time_s, abs=1.5
    )

    # Case D: UNSAFE_NOW (at 22:10 UTC: depth = 0.25 m > 0.20 m)
    buf_unsafe = fc.safety_buffer(
        "demo-a",
        "2026-02-20T22:10:00+00:00",
        Vehicle.SCOOTER_AUTO,
        crossing_time_s=45.0,
    )
    assert buf_unsafe.status == SafetyBufferStatus.UNSAFE_NOW
    assert buf_unsafe.can_enter_safely is False
    assert buf_unsafe.time_to_unsafe_s == 0.0
    assert buf_unsafe.safety_buffer_s == pytest.approx(-45.0)
    assert buf_unsafe.clearance_margin_m == pytest.approx(-0.05, abs=1e-6)
    assert buf_unsafe.peak_depth_m == pytest.approx(0.80, abs=1e-3)  # peak at 00:00 UTC

    # Case E: SAFE & never breaches within horizon (high road demo-c=1.6m with SUV=0.50m)
    buf_suv = fc.safety_buffer(
        "demo-c",
        "2026-02-20T22:00:00+00:00",
        Vehicle.SUV,  # h_safe = 0.50 m -> max depth at peak 2.0m is 0.40m <= 0.50m
        crossing_time_s=30.0,
        horizon_minutes=120,
    )
    assert buf_suv.status == SafetyBufferStatus.SAFE
    assert buf_suv.exceeds_horizon is True
    assert buf_suv.time_to_unsafe_s is None
    assert buf_suv.safety_buffer_s is None
    assert buf_suv.can_enter_safely is True

    # Case F: NO_DATA on missing-elevation road and beyond horizon
    buf_nodata = fc.safety_buffer("demo-missing", "2026-02-20T21:55:00+00:00", 0.20)
    assert buf_nodata.status == SafetyBufferStatus.NO_DATA
    assert buf_nodata.can_enter_safely is None
    assert buf_nodata.safety_buffer_s is None
    assert "MISSING_ROAD_ELEVATION_M" in buf_nodata.reason_codes

    buf_past_horizon = fc.safety_buffer(
        "demo-c",
        "2026-02-21T01:59:00+00:00",
        0.50,
        crossing_time_s=180.0,  # crosses past 02:00 UTC max lead limit!
    )
    assert buf_past_horizon.status == SafetyBufferStatus.NO_DATA
    assert buf_past_horizon.can_enter_safely is None
    assert "FORECAST_HORIZON_EXCEEDED" in buf_past_horizon.reason_codes

    # Strict JSON serializable
    json.dumps(buf_crit.to_dict(), allow_nan=False)


def test_route_safety_point_of_no_return_and_last_escape_junction(linear_tide_fixtures):
    tmp_path = linear_tide_fixtures["tmp_path"]
    tide_path = linear_tide_fixtures["tide_path"]

    base_rain = {
        datetime(2026, 2, 20, 17, 0, tzinfo=timezone.utc) + timedelta(hours=i): 0.0
        for i in range(12)
    }
    fc, graph = _make_corridor_forecaster(tmp_path, tide_path=tide_path, rain_series=base_rain)

    route_edges = ["10:20:0", "20:30:0", "30:40:0", "40:50:0"]
    # At 21:56:00 UTC, travelling at 5 m/s over ~165 m edges (~33s each):
    # - 10:20:0 (elev 2.5m): SAFE
    # - 20:30:0 (elev 2.5m): SAFE
    # - 30:40:0 (elev 1.2m): entered at ~21:57:06, crossed at ~21:57:39, tide crosses 0.20m at 22:00:00
    #   -> safety_buffer ~ 141s (WARNING). Let's test at 21:59:00 UTC so 30:40:0 is UNSAFE_NOW / CRITICAL!
    # At 21:59:00 UTC with 45s per edge:
    # - 10:20:0: [21:59:00, 21:59:45] -> SAFE
    # - 20:30:0: [21:59:45, 22:00:30] -> SAFE
    # - 30:40:0: [22:00:30, 22:01:15] -> UNSAFE_NOW (tide > 1.40m after 22:00:00)!
    t0 = datetime(2026, 2, 20, 21, 59, 0, tzinfo=timezone.utc)
    arrivals = [t0 + timedelta(seconds=45 * i) for i in range(5)]

    # 1) Without graph: fallback decision node is entry of 30:40:0 (node 30).
    assess_no_graph = fc.evaluate_route_safety(
        route_edges,
        t0,
        Vehicle.SCOOTER_AUTO,
        arrival_times=arrivals,
    )
    assert isinstance(assess_no_graph, RouteSafetyAssessment)
    assert assess_no_graph.alert_level == "CRITICAL"
    assert assess_no_graph.point_of_no_return is True
    assert assess_no_graph.reroute_suggested is True
    assert assess_no_graph.first_threat_edge_index == 2
    assert assess_no_graph.first_threat_edge_id == "30:40:0"
    assert assess_no_graph.decision_node_id == 30
    assert assess_no_graph.last_safe_edge_id == "20:30:0"
    assert assess_no_graph.escape_edge_ids == ()
    assert "POINT OF NO RETURN" in assess_no_graph.message_vi

    # 2) With graph: node 30 has NO escape turnoff -> walks upstream to node 20,
    # finds dry escape 20:99:0 while rejecting flooded 20:98:0!
    assess_graph = fc.evaluate_route_safety(
        route_edges,
        t0,
        Vehicle.SCOOTER_AUTO,
        arrival_times=arrivals,
        graph=graph,
    )
    assert assess_graph.alert_level == "CRITICAL"
    assert assess_graph.point_of_no_return is True
    assert assess_graph.first_threat_edge_id == "30:40:0"
    assert assess_graph.decision_node_id == 20
    assert assess_graph.last_safe_edge_id == "10:20:0"
    assert assess_graph.escape_edge_ids == ("20:99:0",)
    assert assess_graph.decision_window_s == pytest.approx(45.0, abs=1e-6)
    assert assess_graph.distance_to_decision_node_m == pytest.approx(
        fc.edge_length_m("10:20:0"), rel=1e-6
    )
    assert "hướng rẽ khô ráo" in assess_graph.message_vi

    # 3) RouteResult adapter with current_edge_index=1 (already passed node 20, heading to 30)
    mock_route = RouteResult(
        status=RouteStatus.OK,
        nodes=[10, 20, 30, 40, 50],
        edges=[(10, 20, 0), (20, 30, 0), (30, 40, 0), (40, 50, 0)],
        arrival_times=[ts.timestamp() for ts in arrivals],
    )
    assess_mid = fc.evaluate_route_result_safety(
        mock_route,
        Vehicle.SCOOTER_AUTO,
        current_edge_index=1,
        graph=graph,
    )
    assert assess_mid.first_threat_edge_id == "30:40:0"
    assert assess_mid.decision_node_id == 20
    assert assess_mid.decision_window_s == pytest.approx(0.0, abs=1e-6)
    assert assess_mid.escape_edge_ids == ("20:99:0",)

    # 4) Lookahead cutoff before reaching the flooded edge -> SAFE within short lookahead
    assess_short = fc.evaluate_route_safety(
        route_edges,
        t0,
        Vehicle.SCOOTER_AUTO,
        arrival_times=arrivals,
        lookahead_distance_m=100.0,
    )
    assert assess_short.alert_level == "NONE"
    assert assess_short.point_of_no_return is False
    assert len(assess_short.edge_assessments) == 1

    # Strict JSON serializable
    encoded = json.dumps(assess_graph.to_dict(), allow_nan=False)
    assert '"point_of_no_return": true' in encoded


def test_with_rain_surge_instant_scenario_and_pnr_trigger(linear_tide_fixtures):
    tmp_path = linear_tide_fixtures["tmp_path"]
    tide_path = linear_tide_fixtures["tide_path"]

    # At 20:00 UTC tide is only 0.80 m (well below 1.20 m road) -> calm route is 100% SAFE.
    calm_rain = {
        datetime(2026, 2, 20, 17, 0, tzinfo=timezone.utc) + timedelta(hours=i): 0.0
        for i in range(12)
    }
    fc_calm, graph = _make_corridor_forecaster(
        tmp_path, area_id="hcmc_surge_test", tide_path=tide_path, rain_series=calm_rain
    )

    t_start = datetime(2026, 2, 20, 20, 0, 0, tzinfo=timezone.utc)
    # Check calm state on high road 10:20:0 (elev 2.5m, never tidal-flooded)
    calm_buf = fc_calm.safety_buffer("10:20:0", t_start, Vehicle.SCOOTER_AUTO, crossing_time_s=60.0)
    assert calm_buf.status == SafetyBufferStatus.SAFE
    assert calm_buf.exceeds_horizon is True

    # Inject sudden 240 mm/h cloudburst starting at 20:00 UTC!
    # In configs/areas/binh_thanh.json: runoff_accumulation_ratio = 1.0, drainage = 0, rain_window_hours = 1.0
    # -> H_rain rises at exact 240 mm/h = 0.24 m/h = 0.40 cm/min = 6.6667e-5 m/s
    # -> crosses H_safe = 0.20 m at exact 20:50:00 UTC (3000 s after onset)!
    t_spawn = perf_counter()
    fc_surge = fc_calm.with_rain_surge(
        intensity_mm_h=240.0,
        start=t_start,
        duration_minutes=120.0,
        baseline_mm_h=0.0,
    )
    spawn_ms = (perf_counter() - t_spawn) * 1000.0
    assert spawn_ms < 50.0  # shares compiled store & tide model!
    assert fc_surge._store is fc_calm._store
    assert fc_surge.model_status == "SCENARIO"

    # Original forecaster remains unmutated and dry!
    assert fc_calm.h_water("10:20:0", "2026-02-20T20:45:00+00:00") == pytest.approx(0.0)

    # Exact onset at t_start = 0.0 m, then exact analytical rising rate right after.
    assert fc_surge.h_water("10:20:0", t_start) == pytest.approx(0.0)
    rate = fc_surge.rising_rate("10:20:0", t_start, window_minutes=15)
    assert rate.trend == WaterTrend.RISING
    assert rate.dh_dt_m_per_h == pytest.approx(0.24, rel=1e-6)
    assert rate.rain_dh_dt_mps == pytest.approx(0.24 / 3600.0, rel=1e-6)
    assert rate.tidal_dh_dt_mps == pytest.approx(0.0, abs=1e-12)

    # At 20:48:00 UTC: H = 0.192 m (<= 0.20 m), crosses 0.20 m in 120 s (at 20:50:00 UTC).
    # Crossing takes 180 s -> CRITICAL trap!
    surge_buf = fc_surge.safety_buffer(
        "10:20:0",
        "2026-02-20T20:48:00+00:00",
        Vehicle.SCOOTER_AUTO,
        crossing_time_s=180.0,
    )
    assert surge_buf.status == SafetyBufferStatus.CRITICAL
    assert surge_buf.time_to_unsafe_s == pytest.approx(120.0, abs=1.5)
    assert surge_buf.safety_buffer_s == pytest.approx(-60.0, abs=1.5)

    # Multi-area provenance preserved (no Binh Thanh hardcoding!)
    route_assess = fc_surge.evaluate_route_safety(
        ["10:20:0", "20:30:0"],
        "2026-02-20T20:48:00+00:00",
        Vehicle.SCOOTER_AUTO,
        edge_crossing_times_s=[180.0, 180.0],
        graph=graph,
    )
    assert route_assess.area_id == "hcmc_surge_test"
    assert route_assess.point_of_no_return is True
    assert route_assess.model_status == "SCENARIO"


def test_input_validation(linear_tide_fixtures):
    fc = linear_tide_fixtures["forecaster"]
    assert resolve_h_safe_m(Vehicle.SCOOTER_AUTO) == pytest.approx(0.20)
    assert resolve_h_safe_m(0.25) == pytest.approx(0.25)

    class _DummyProfile:
        h_safe_m = 0.35

    assert resolve_h_safe_m(_DummyProfile()) == pytest.approx(0.35)

    with pytest.raises(ValueError, match="h_safe_m"):
        resolve_h_safe_m(-0.1)
    with pytest.raises(ValueError, match="h_safe_m"):
        resolve_h_safe_m(True)
    with pytest.raises(ValueError, match="h_safe_m"):
        resolve_h_safe_m("invalid")

    with pytest.raises(ValueError, match="backward"):
        fc.rising_rate("demo-a", AS_OF, method="backward")
    with pytest.raises(ValueError, match="method"):
        fc.rising_rate("demo-a", AS_OF, method="invalid")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="crossing_time_s or speed_mps"):
        fc.safety_buffer("demo-a", AS_OF, 0.20, crossing_time_s=30.0, speed_mps=5.0)
    with pytest.raises(ValueError, match="intensity_mm_h"):
        fc.with_rain_surge(intensity_mm_h=-10.0)
    with pytest.raises(ValueError, match="arrival_times length"):
        fc.evaluate_route_safety(["demo-a", "demo-b"], AS_OF, 0.20, arrival_times=[AS_OF])


# Wall-clock assertion (spawn_ms < 25): select out with -m 'not perf' on slow machines.
@pytest.mark.perf
def test_real_binh_thanh_m2_rain_surge_pnr_and_latency():
    m2_path = ROOT / "data/graphs/elevation/binh_thanh.road_input.json.gz"
    tide_model_path = ROOT / "data/flood/phu_an_2022/calibrated/model.json"
    if not m2_path.is_file() or not tide_model_path.is_file():
        pytest.skip("Real Binh Thanh M2 artifacts not present")

    # 2026-11-26 10:00 UTC (17:00 ICT): Phu An tide rises from ~1.34 m to ~1.68 m (> 1.32 m),
    # choking C_drain from ~9 mm/h down to 0 mm/h under the realistic drainage_model!
    as_of = datetime(2026, 11, 26, 10, 0, tzinfo=timezone.utc)
    calm_rain = {as_of + timedelta(hours=h): 0.0 for h in range(-4, 8)}
    fc_calm = FutureFloodForecaster.for_area(
        "binh_thanh",
        as_of=as_of,
        rain_series=calm_rain,
        preload_area=True,
    )

    graph = default_graph()
    # Plan a real Binh Thanh route (Hang Xanh -> Thanh Da / Binh Quoi low-lying corridor)
    route = plan_route(
        (10.8016, 106.7115),
        (10.8297, 106.7360),
        as_of.timestamp(),
        Vehicle.SCOOTER_AUTO,
        graph=graph,
        k_alternatives=0,
    )
    assert route.status == RouteStatus.OK
    assert len(route.edges) > 5

    # Sudden 60 mm/h cloudburst during rising Phu An high tide (> 1.32 m -> C_drain choked to 0-9 mm/h)
    t_spawn = perf_counter()
    fc_surge = fc_calm.with_rain_surge(
        intensity_mm_h=60.0,
        start=as_of,
        duration_minutes=120.0,
        baseline_mm_h=0.0,
    )
    spawn_ms = (perf_counter() - t_spawn) * 1000.0
    assert spawn_ms < 25.0
    assert fc_surge._store is fc_calm._store

    # Stage 1: At t = as_of + 20 min, high road route.edges[0] (Hang Xanh ~4.04 m) stays
    # unobstructed by river tide while low-lying Binh Quoi (< 2.5 m) is tide-choked and rises much faster.
    t_early = as_of + timedelta(minutes=20)
    high_rate = fc_surge.rising_rate(route.edges[0], t_early)
    low_edge = next(
        f"{u}:{v}:{k}" for u, v, k in route.edges
        if (ce := fc_calm._store._compiled_by_id.get(f"{u}:{v}:{k}")) is not None
        and ce.road_elevation_m is not None and ce.road_elevation_m < 2.5
    )
    early_rate = fc_surge.rising_rate(low_edge, t_early)
    assert early_rate.trend == WaterTrend.RISING
    assert early_rate.dh_dt_cm_per_min is not None
    assert early_rate.dh_dt_cm_per_min > 0.15
    assert high_rate.dh_dt_cm_per_min is not None
    assert early_rate.dh_dt_cm_per_min > high_rate.dh_dt_cm_per_min

    # Stage 2: At t = as_of + 42 min (tide > 1.60 m -> C_drain = 0 mm/h on low-lying Binh Quoi),
    # 4 km corridor lookahead triggers CRITICAL Point of No Return rapidly!
    t_crit = as_of + timedelta(minutes=42)
    t_assess = perf_counter()
    assessment = fc_surge.evaluate_route_safety(
        route.edges,
        t_crit,
        Vehicle.SCOOTER_AUTO,
        speed_mps=8.33,
        lookahead_distance_m=4000.0,
        graph=graph,
    )
    assess_ms = (perf_counter() - t_assess) * 1000.0

    assert assessment.area_id == "binh_thanh"
    assert assessment.point_of_no_return is True
    assert assessment.alert_level == "CRITICAL"
    assert assessment.first_threat is not None
    assert assessment.first_threat.dh_dt_cm_per_min is not None
    assert assessment.first_threat.dh_dt_cm_per_min > 0.3
    assert assessment.decision_node_id is not None
    assert assess_ms < 250.0  # fast real-time navigation feedback
    json.dumps(assessment.to_dict(), allow_nan=False)
