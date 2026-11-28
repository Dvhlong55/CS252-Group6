"""Tests for FutureFloodForecaster: parity, validation, routing integration, and M2 speed."""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import sys
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter

import networkx as nx
import pytest

from src.flood_predictor import (
    EdgeTelemetryEstimator,
    EdgeWaterForecast,
    FutureFloodForecaster,
    RainForecastCaptureResult,
    ensure_rain_forecast,
    resolve_area_config_path,
    resolve_area_forecast_location,
)
from src.flood_predictor.area import run_area
from src.flood_predictor.area_config import (
    atomic_json,
    fingerprint,
    load_area_config,
)
from src.flood_predictor.phu_an import export_csv
from src.flood_predictor.road_provider import FixtureRoadProvider, M2RoadProvider

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from smartroute.routing.api import plan_route  # noqa: E402
from smartroute.routing.temporal import ForecastOverlay  # noqa: E402
from smartroute.routing.types import RouteStatus, Vehicle  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
AS_OF = "2026-02-20T20:00:00+00:00"
VALID_AT = "2026-02-21T00:00:00+00:00"


@pytest.fixture
def forecast_fixtures(tmp_path):
    """Build multi-hour forecast rain + Phu An tide fixtures for parity tests."""
    rain_response = {
        "utc_offset_seconds": 0,
        "hourly_units": {"precipitation": "mm"},
        "hourly": {
            "time": [
                "2026-02-20T21:00",
                "2026-02-20T22:00",
                "2026-02-20T23:00",
                "2026-02-21T00:00",
                "2026-02-21T01:00",
                "2026-02-21T02:00",
                "2026-02-21T03:00",
            ],
            "precipitation": [0.0, 2.0, 6.0, 12.0, 24.0, 4.0, 0.0],
        },
    }
    rain_path = tmp_path / "open_meteo_forecast.json"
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
    tide_path = tmp_path / "phu_an_forecast.csv"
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
                "source_sha256": "fixture-forecast-v1",
                "source_url": "fixture:tide",
                "vertical_datum": "assumed_common_datum",
            }
            for kind, ts, level in (
                ("low", "2026-02-20T20:00:00+00:00", 0.10),
                ("high", "2026-02-21T00:00:00+00:00", 1.60),
                ("low", "2026-02-21T06:00:00+00:00", -0.20),
            )
        ],
    )
    config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
    provider = FixtureRoadProvider(ROOT / "tests/fixtures/area_roads.json")
    return {
        "config": config,
        "provider": provider,
        "rain_path": rain_path,
        "tide_path": tide_path,
        "tmp_path": tmp_path,
    }


class _InMemoryRoadProvider:
    def __init__(self, payload: dict):
        self.payload = payload

    def load_edges(self, area_id: str) -> dict:
        return deepcopy(self.payload)


def _assert_telemetry_parity(actual: dict, expected: dict) -> None:
    assert set(actual.keys()) == set(expected.keys())
    for key in expected:
        if isinstance(expected[key], float):
            assert actual[key] == pytest.approx(expected[key], rel=1e-12, abs=1e-12), key
        elif key == "forecast_policy":
            assert actual[key].keys() == expected[key].keys()
            for sub_key, sub_val in expected[key].items():
                if isinstance(sub_val, float):
                    assert actual[key][sub_key] == pytest.approx(sub_val), sub_key
                else:
                    assert actual[key][sub_key] == sub_val, sub_key
        else:
            assert actual[key] == expected[key], f"Mismatch on {key}"


def test_exact_parity_with_run_area_across_all_fixture_edges_and_times(forecast_fixtures):
    config = forecast_fixtures["config"]
    provider = forecast_fixtures["provider"]
    rain_path = forecast_fixtures["rain_path"]
    tide_path = forecast_fixtures["tide_path"]
    tmp_path = forecast_fixtures["tmp_path"]

    forecaster = FutureFloodForecaster(
        config=config,
        road_provider=provider,
        as_of=AS_OF,
        rain_source="open-meteo",
        rain_forecasts=[rain_path],
        phu_an_csv=tide_path,
        output=tmp_path,
    )
    estimator = EdgeTelemetryEstimator(
        config=config,
        road_provider=provider,
        mode="forecast",
        run_issued_at=AS_OF,
        rain_source="open-meteo",
        rain_forecasts=[rain_path],
        phu_an_csv=tide_path,
        output=tmp_path,
    )

    timestamps = [
        "2026-02-20T22:00:00+00:00",  # dry/low tide
        "2026-02-21T00:00:00+00:00",  # high tide + rain
        "2026-02-21T00:30:00+00:00",  # partial hour interpolation
        "2026-02-21T02:30:00+00:00",  # beyond 6h forecast horizon
    ]
    roads = provider.load_edges(config["area_id"])
    for edge in roads["edges"]:
        edge_id = edge["edge_id"]
        for ts in timestamps:
            ref = run_area(
                config=config,
                road_provider=provider,
                at=ts,
                output=tmp_path,
                mode="forecast",
                run_issued_at=AS_OF,
                rain_source="open-meteo",
                phu_an_csv=tide_path,
                rain_forecasts=[rain_path],
                edge_id=edge_id,
            )["telemetry"]
            fast_dict = forecaster.estimate_telemetry_dict(edge_id, ts)
            est_dict = estimator.estimate(edge_id, ts)
            _assert_telemetry_parity(fast_dict, ref)
            _assert_telemetry_parity(est_dict, ref)

            typed = forecaster.predict_edge(edge_id, ts)
            assert isinstance(typed, EdgeWaterForecast)
            assert typed.h_water_m == (pytest.approx(ref["h_water_m"]) if ref["h_water_m"] is not None else None)
            assert typed.data_status == ref["data_status"]
            assert list(typed.reason_codes) == ref["reason_codes"]

    # Verify vectorized full-area batch matches per-edge evaluation on every edge & time.
    batch_all = forecaster.predict_edges_at(timestamps)
    batch_subset = forecaster.predict_edges_at(timestamps, edge_ids=forecaster.edge_ids)
    for dt_key in batch_all:
        for edge_id in forecaster.edge_ids:
            v_all = batch_all[dt_key][edge_id]
            v_sub = batch_subset[dt_key][edge_id]
            if v_sub is None:
                assert v_all is None
            else:
                assert v_all == pytest.approx(v_sub, rel=1e-12, abs=1e-12)


def test_parity_with_stale_and_unverified_datum_policies(forecast_fixtures):
    config = forecast_fixtures["config"]
    rain_path = forecast_fixtures["rain_path"]
    tide_path = forecast_fixtures["tide_path"]
    tmp_path = forecast_fixtures["tmp_path"]

    # 1) Stale rain & tide bulletins
    stale_cfg = {**config, "max_rain_capture_age_hours": 0.5, "max_tide_bulletin_age_hours": 0.5}
    late_as_of = "2026-02-20T21:00:00+00:00"
    forecaster = FutureFloodForecaster(
        config=stale_cfg,
        road_provider=forecast_fixtures["provider"],
        as_of=late_as_of,
        rain_source="open-meteo",
        rain_forecasts=[rain_path],
        phu_an_csv=tide_path,
        output=tmp_path,
    )
    ref = run_area(
        config=stale_cfg,
        road_provider=forecast_fixtures["provider"],
        at=VALID_AT,
        output=tmp_path,
        mode="forecast",
        run_issued_at=late_as_of,
        rain_source="open-meteo",
        phu_an_csv=tide_path,
        rain_forecasts=[rain_path],
        edge_id="demo-a",
    )["telemetry"]
    _assert_telemetry_parity(forecaster.estimate_telemetry_dict("demo-a", VALID_AT), ref)
    assert forecaster.is_stale_at(VALID_AT) is True

    # 2) Estimated elevation with unverified datum vs assumed scenario datum
    roads = forecast_fixtures["provider"].load_edges(config["area_id"])
    edge = next(e for e in roads["edges"] if e["edge_id"] == "demo-a")
    phys_id = edge.get("physical_segment_id")
    for candidate in roads["edges"]:
        if candidate["edge_id"] == "demo-a" or (
            phys_id is not None and candidate.get("physical_segment_id") == phys_id
        ):
            candidate.update(
                elevation_source="estimated",
                vertical_datum="EGM2008",
                elevation_dataset="FABDEM V1-2",
            )
    custom_provider = _InMemoryRoadProvider(roads)

    blocked_fc = FutureFloodForecaster(
        config=config,
        road_provider=custom_provider,
        as_of=AS_OF,
        rain_forecasts=[rain_path],
        phu_an_csv=tide_path,
        output=tmp_path,
    )
    blocked_ref = run_area(
        config=config,
        road_provider=custom_provider,
        at=VALID_AT,
        output=tmp_path,
        mode="forecast",
        run_issued_at=AS_OF,
        phu_an_csv=tide_path,
        rain_forecasts=[rain_path],
        edge_id="demo-a",
    )["telemetry"]
    _assert_telemetry_parity(blocked_fc.estimate_telemetry_dict("demo-a", VALID_AT), blocked_ref)
    assert blocked_fc.h_water("demo-a", VALID_AT) is None

    scenario_cfg = {
        **config,
        "allow_assumed_tide_datum": True,
        "defaults": {**config["defaults"], "tide_to_road_offset_m": 0.89},
    }
    assumed_fc = FutureFloodForecaster(
        config=scenario_cfg,
        road_provider=custom_provider,
        as_of=AS_OF,
        rain_forecasts=[rain_path],
        phu_an_csv=tide_path,
        output=tmp_path,
    )
    assumed_ref = run_area(
        config=scenario_cfg,
        road_provider=custom_provider,
        at=VALID_AT,
        output=tmp_path,
        mode="forecast",
        run_issued_at=AS_OF,
        phu_an_csv=tide_path,
        rain_forecasts=[rain_path],
        edge_id="demo-a",
    )["telemetry"]
    _assert_telemetry_parity(assumed_fc.estimate_telemetry_dict("demo-a", VALID_AT), assumed_ref)
    assert assumed_fc.predict_edge("demo-a", VALID_AT).tide_datum_assumed is True


def test_window_epoch_tuple_edge_and_validation(forecast_fixtures):
    roads = forecast_fixtures["provider"].load_edges(forecast_fixtures["config"]["area_id"])
    roads["edges"][0]["edge_id"] = "100:200:0"
    provider = _InMemoryRoadProvider(roads)

    forecaster = FutureFloodForecaster(
        config=forecast_fixtures["config"],
        road_provider=provider,
        as_of=AS_OF,
        rain_forecasts=[forecast_fixtures["rain_path"]],
        phu_an_csv=forecast_fixtures["tide_path"],
        output=forecast_fixtures["tmp_path"],
    )

    dt_valid = datetime(2026, 2, 21, 0, 0, tzinfo=timezone.utc)
    from_str = forecaster.predict_edge("100:200:0", VALID_AT)
    from_tuple = forecaster.predict_edge((100, 200, 0), dt_valid.timestamp())
    from_ict = forecaster.predict_edge((100, 200, 0), "2026-02-21T07:00:00+07:00")
    assert from_str == from_tuple == from_ict

    # 2-hour window with 15-minute step -> 9 departure timestamps
    window = forecaster.predict_window((100, 200, 0), "2026-02-20T23:00:00+00:00")
    assert len(window) == 9
    assert [f.valid_at for f in window] == [
        datetime(2026, 2, 20, 23, 0, tzinfo=timezone.utc) + timedelta(minutes=15 * i)
        for i in range(9)
    ]
    # Depth changes smoothly with rising tide/rain then receding tide
    depths = [f.h_water_m for f in window]
    assert all(d is not None for d in depths)
    assert max(depths) > min(depths)

    # Validation errors
    with pytest.raises(ValueError):
        forecaster.predict_edge((100, 200, 0), "2026-02-20T19:59:59+00:00")  # < as_of
    with pytest.raises(ValueError):
        forecaster.predict_edge((100, 200, 0), datetime(2026, 2, 21, 0, 0))  # naive
    with pytest.raises(ValueError):
        forecaster.predict_edge((100, 200, 0), True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        forecaster.predict_edge((100, 200, 0), math.nan)
    with pytest.raises(KeyError):
        forecaster.predict_edge((999, 999, 0), VALID_AT)
    with pytest.raises(ValueError):
        forecaster.predict_window((100, 200, 0), VALID_AT, horizon_minutes=60, step_minutes=0)


def test_scenario_rain_series_is_explicit_and_unbiased_by_default(forecast_fixtures):
    config = {
        **forecast_fixtures["config"],
        "rain_bias_correction": {
            "enabled": True,
            "method": "convective_burst",
            "burst_threshold_mm": 2.0,
            "burst_factor": 6.0,
            "factors": {"open-meteo": 2.0},
        },
    }
    rain_series = {
        "2026-02-21T00:00:00+00:00": 40.0,
        "2026-02-21T01:00:00+00:00": 0.0,
    }
    fc_default = FutureFloodForecaster(
        config=config,
        road_provider=forecast_fixtures["provider"],
        as_of=AS_OF,
        rain_series=rain_series,
        phu_an_csv=forecast_fixtures["tide_path"],
        output=forecast_fixtures["tmp_path"],
    )
    res = fc_default.predict_edge("demo-d", VALID_AT)
    assert res.model_status == "SCENARIO"
    assert res.rainfall_mm == pytest.approx(40.0)
    assert res.rain_ponding_m == pytest.approx(0.040)
    assert res.h_water_m == pytest.approx(0.040)

    fc_biased = FutureFloodForecaster(
        config=config,
        road_provider=forecast_fixtures["provider"],
        as_of=AS_OF,
        rain_series=rain_series,
        apply_rain_bias=True,
        phu_an_csv=forecast_fixtures["tide_path"],
        output=forecast_fixtures["tmp_path"],
    )
    res_biased = fc_biased.predict_edge("demo-d", VALID_AT)
    assert res_biased.rainfall_mm == pytest.approx(40.0 * 6.0)

    with pytest.raises(ValueError, match="not both"):
        FutureFloodForecaster(
            config=config,
            road_provider=forecast_fixtures["provider"],
            as_of=AS_OF,
            rain_forecasts=[forecast_fixtures["rain_path"]],
            rain_series=rain_series,
            phu_an_csv=forecast_fixtures["tide_path"],
            output=forecast_fixtures["tmp_path"],
        )


def test_routing_integration_v3_and_v3_td_departure_optimization(tmp_path):
    """End-to-end check: M5 forecast -> ForecastOverlay / FloodHazardOverlay -> plan_route."""
    # Construct a 4-node toy routing graph inside the binh_thanh fixture polygon:
    # Fast direct route 0 -> 1 -> 3 passes low-lying edge (1, 3, 0) (elev=1.05 m).
    # Longer dry detour 0 -> 2 -> 3 stays elevated (elev=2.50 m).
    graph = nx.MultiDiGraph(crs="EPSG:4326")
    coords = {
        0: (106.701, 10.792),
        1: (106.704, 10.792),
        2: (106.704, 10.796),
        3: (106.707, 10.792),
    }
    for node_id, (lon, lat) in coords.items():
        graph.add_node(node_id, x=lon, y=lat)

    def add_road(u, v, length_m):
        graph.add_edge(
            u,
            v,
            0,
            length=length_m,
            highway="primary",
            car_ok=True,
            speed_base_mps=10.0,
            speed_SCOOTER_AUTO_mps=10.0,
            speed_SUV_mps=10.0,
            signal=False,
            name=f"road-{u}-{v}",
        )

    add_road(0, 1, 200.0)
    add_road(1, 3, 200.0)   # short path: 400 m
    add_road(0, 2, 700.0)
    add_road(2, 3, 700.0)   # dry detour: 1400 m

    def road_edge(u, v, elev):
        return {
            "edge_id": f"{u}:{v}:0",
            "geometry": {"type": "LineString", "coordinates": [list(coords[u]), list(coords[v])]},
            "road_elevation_m": elev,
            "elevation_source": "measured" if elev is not None else "missing",
            "vertical_datum": "assumed_common_datum",
            "road_structure_class": "ground" if elev is not None else "bridge",
        }

    road_payload = {
        "schema_version": "1.0",
        "area_id": "binh_thanh_demo",
        "graph_version": "toy-routing-v1",
        "crs": "EPSG:4326",
        "edges": [
            road_edge(0, 1, 2.50),
            road_edge(1, 3, 1.05),   # floods to 0.35 m at 00:00, recedes to 0.0 m by 01:30
            road_edge(0, 2, None),   # bridge missing elevation -> NO_DATA
            road_edge(2, 3, 2.50),
        ],
    }

    tide_path = tmp_path / "toy_tide.csv"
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
                "source_sha256": "toy-tide",
                "source_url": "fixture:toy",
                "vertical_datum": "assumed_common_datum",
            }
            for kind, ts, level in (
                ("low", "2026-02-20T20:00:00+00:00", 0.40),
                ("high", "2026-02-21T00:00:00+00:00", 1.40),
                ("low", "2026-02-21T02:00:00+00:00", 0.20),
            )
        ],
    )
    rain_series = {
        "2026-02-20T23:00:00+00:00": 0.0,
        "2026-02-21T00:00:00+00:00": 0.0,
        "2026-02-21T01:00:00+00:00": 0.0,
        "2026-02-21T02:00:00+00:00": 0.0,
    }
    config = {**load_area_config(ROOT / "configs/areas/binh_thanh.json"), "edge_overrides": {}}
    forecaster = FutureFloodForecaster(
        config=config,
        road_provider=_InMemoryRoadProvider(road_payload),
        as_of=AS_OF,
        rain_series=rain_series,
        phu_an_csv=tide_path,
        output=tmp_path,
    )

    t_flood = datetime(2026, 2, 21, 0, 0, tzinfo=timezone.utc)
    t_dry = datetime(2026, 2, 21, 1, 30, tzinfo=timezone.utc)
    bundle = forecaster.build_forecast_overlay(
        start=t_flood, horizon_minutes=120, step_minutes=15, no_data_policy="ignore"
    )
    assert type(bundle.overlay) is ForecastOverlay
    assert bundle.no_data_edge_count == 1
    assert bundle.no_data_edge_ids == ("0:2:0",)
    assert bundle.wet_edge_count == 1
    assert bundle.stale is False

    # Departing during peak tide (00:00): scooter (H_safe=0.20 m) must take dry detour 0->2->3
    route_peak = plan_route(
        0,
        3,
        t_flood.timestamp(),
        Vehicle.SCOOTER_AUTO,
        cost_model="V3-TD",
        overlay=bundle.overlay,
        graph=graph,
        k_alternatives=0,
    )
    assert route_peak.status == RouteStatus.OK
    assert route_peak.edges == [(0, 2, 0), (2, 3, 0)]

    # Departing later after tide recedes (01:30): scooter can take the fast direct route 0->1->3
    route_later = plan_route(
        0,
        3,
        t_dry.timestamp(),
        Vehicle.SCOOTER_AUTO,
        cost_model="V3-TD",
        overlay=bundle.overlay,
        graph=graph,
        k_alternatives=0,
    )
    assert route_later.status == RouteStatus.OK
    assert route_later.edges == [(0, 1, 0), (1, 3, 0)]
    assert route_later.total_time_s < route_peak.total_time_s

    # Conservative no_data_policy="block" blocks the missing-elevation bridge (0, 2, 0)
    blocked_bundle = forecaster.build_forecast_overlay(
        start=t_flood, horizon_minutes=120, step_minutes=15, no_data_policy="block"
    )
    route_blocked = plan_route(
        0,
        3,
        t_flood.timestamp(),
        Vehicle.SCOOTER_AUTO,
        cost_model="V3-TD",
        overlay=blocked_bundle.overlay,
        graph=graph,
        k_alternatives=0,
    )
    assert route_blocked.status == RouteStatus.NO_SAFE_ROUTE

    # Lazy FloodHazardOverlay works with standard V3 snapshot routing
    lazy_overlay = forecaster.as_hazard_overlay(no_data_policy="ignore")
    route_v3_peak = plan_route(
        0,
        3,
        t_flood.timestamp(),
        Vehicle.SCOOTER_AUTO,
        cost_model="V3",
        overlay=lazy_overlay,
        graph=graph,
        k_alternatives=0,
    )
    assert route_v3_peak.status == RouteStatus.OK
    assert route_v3_peak.edges == [(0, 2, 0), (2, 3, 0)]


def test_binh_thanh_m2_full_graph_accuracy_and_performance():
    """Verify Binh Thanh M2 factory (21,928 edges) parity, anti-lookahead, and speed."""
    # 1) Active forecast after model.json available_at (2026-11-04) with real Phu An UTide
    #    harmonic tide + simulated Saigon convective rain burst across 9 departure slots.
    as_of = "2026-11-26T09:00:00+00:00"  # 16:00 ICT
    start = "2026-11-26T09:00:00+00:00"
    rain_series = {
        "2026-11-26T07:00:00+00:00": 0.0,
        "2026-11-26T08:00:00+00:00": 5.0,
        "2026-11-26T09:00:00+00:00": 25.0,
        "2026-11-26T10:00:00+00:00": 45.0,
        "2026-11-26T11:00:00+00:00": 10.0,
        "2026-11-26T12:00:00+00:00": 0.0,
    }
    forecaster = FutureFloodForecaster.for_area(
        "binh_thanh",
        as_of=as_of,
        rain_series=rain_series,
        preload_area=True,
    )
    assert forecaster.area_id == "binh_thanh"
    assert len(forecaster.edge_ids) == 21928

    # Single edge 2-hour window (9 timestamps) — UTide is already warmed up by preload_area=True
    sample_edge = forecaster.edge_ids[0]
    t0 = perf_counter()
    series = forecaster.predict_window(sample_edge, start, horizon_minutes=120, step_minutes=15)
    single_ms = (perf_counter() - t0) * 1000
    assert len(series) == 9
    assert all(point.tide_level_m is not None for point in series)
    assert single_ms < 50.0, f"Single-edge 9-step window took {single_ms:.2f} ms"

    # Full 21,928-edge 9-step ForecastOverlay (worst-case whole-district deluge: ~16.9k wet edges)
    t1 = perf_counter()
    bundle = forecaster.build_forecast_overlay(start, horizon_minutes=120, step_minutes=15)
    overlay_ms = (perf_counter() - t1) * 1000
    assert type(bundle.overlay) is ForecastOverlay
    assert len(bundle.timestamps_utc) == 9
    assert bundle.wet_edge_count > 0
    assert overlay_ms < 350.0, f"Full 21,928-edge 9-step ForecastOverlay took {overlay_ms:.2f} ms"

    # Tide-only (localized low-lying flood, 0 mm rain): reuse compiled store via with_rain_series
    tide_only_fc = forecaster.with_rain_series({k: 0.0 for k in rain_series})
    t2 = perf_counter()
    tide_bundle = tide_only_fc.build_forecast_overlay(start, horizon_minutes=120, step_minutes=15)
    tide_overlay_ms = (perf_counter() - t2) * 1000
    assert tide_bundle.wet_edge_count > 0
    assert tide_overlay_ms < 150.0, f"Tide-only 21,928-edge overlay took {tide_overlay_ms:.2f} ms"

    # Spot-check parity between vectorized batch and single-edge evaluation on diverse edges
    batch = forecaster.predict_edges_at([start, "2026-11-26T10:30:00+00:00"])
    first_dt = next(iter(batch))
    wet_edge = next(eid for eid, val in batch[first_dt].items() if val is not None and val > 0.0)
    low_edge = next(
        eid for eid in forecaster.edge_ids
        if (ce := forecaster._store._compiled_by_id.get(eid)) is not None
        and ce.road_elevation_m is not None and ce.road_elevation_m < 2.5
    )
    mid_edge = next(
        eid for eid in forecaster.edge_ids
        if (ce := forecaster._store._compiled_by_id.get(eid)) is not None
        and ce.road_elevation_m is not None and 3.0 <= ce.road_elevation_m <= 3.6
    )
    high_edge = next(
        eid for eid in forecaster.edge_ids
        if (ce := forecaster._store._compiled_by_id.get(eid)) is not None
        and ce.road_elevation_m is not None and ce.road_elevation_m > 5.0
    )
    checked_edges = list(forecaster.edge_ids[:10]) + [wet_edge, low_edge, mid_edge, high_edge]
    if bundle.no_data_edge_ids:
        checked_edges.append(bundle.no_data_edge_ids[0])
    for ts_dt, edge_map in batch.items():
        for edge_id in checked_edges:
            single_val = forecaster.h_water(edge_id, ts_dt)
            batch_val = edge_map[edge_id]
            if single_val is None:
                assert batch_val is None
            else:
                assert batch_val == pytest.approx(single_val, rel=1e-12, abs=1e-12)

    # 2) Anti-lookahead guard: querying as_of before calibrated model.json available_at
    #    must honestly return NO_DATA with HARMONIC_MODEL_UNAVAILABLE_AS_OF.
    rain_capture = (
        ROOT
        / "data/flood/rain_forecasts/a9cb50256aeed0d552a0f4ae784456edcc333bcba586d867709b674911a6ca96.json"
    )
    early_fc = FutureFloodForecaster.for_area(
        "binh_thanh",
        as_of="2026-11-03T15:00:00+00:00",
        rain_source="tomorrow-io",
        rain_forecasts=[rain_capture],
    )
    early_res = early_fc.predict_edge(sample_edge, "2026-11-03T15:00:00+00:00")
    assert early_res.h_water_m is None
    assert "HARMONIC_MODEL_UNAVAILABLE_AS_OF" in early_res.reason_codes


def _mock_open_meteo_payload(base_hour_utc: datetime, hourly_mm: list[float]) -> dict:
    times = [
        (base_hour_utc + timedelta(hours=i)).strftime("%Y-%m-%dT%H:00")
        for i in range(len(hourly_mm))
    ]
    return {
        "latitude": 10.8297,
        "longitude": 106.7226,
        "utc_offset_seconds": 0,
        "hourly_units": {"precipitation": "mm"},
        "hourly": {"time": times, "precipitation": hourly_mm},
    }


def test_ensure_rain_forecast_ttl_cache_and_offline_fallback(tmp_path):
    base = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(hours=4)
    calls: list[str] = []

    def fetcher(url: str) -> dict:
        calls.append(url)
        return _mock_open_meteo_payload(base, [1.0] * 12)

    # 1) Cold cache -> fetches from Open-Meteo Forecast API once
    first = ensure_rain_forecast(
        provider="open-meteo",
        directory=tmp_path,
        cache_ttl_minutes=30,
        fetcher=fetcher,
    )
    assert isinstance(first, RainForecastCaptureResult)
    assert first.cache_hit is False
    assert first.fallback_used is False
    assert len(calls) == 1
    assert "api.open-meteo.com/v1/forecast" in calls[0]

    # 2) Within 30 min TTL -> pure local cache hit (zero HTTP calls)
    second = ensure_rain_forecast(
        provider="open-meteo",
        directory=tmp_path,
        cache_ttl_minutes=30,
        now=first.available_at + timedelta(minutes=10),
        fetcher=fetcher,
    )
    assert second.cache_hit is True
    assert second.fallback_used is False
    assert second.path == first.path
    assert len(calls) == 1

    # 3) Past 30 min TTL with network outage -> graceful fallback to latest capture on disk
    def failing_fetcher(url: str) -> dict:
        raise OSError("network unreachable")

    fallback = ensure_rain_forecast(
        provider="open-meteo",
        directory=tmp_path,
        cache_ttl_minutes=30,
        allow_stale_fallback=True,
        now=first.available_at + timedelta(minutes=45),
        fetcher=failing_fetcher,
    )
    assert fallback.cache_hit is True
    assert fallback.fallback_used is True
    assert fallback.path == first.path
    assert "network unreachable" in (fallback.error or "")

    # 4) Past TTL with fallback disabled -> propagates error
    with pytest.raises(OSError, match="network unreachable"):
        ensure_rain_forecast(
            provider="open-meteo",
            directory=tmp_path,
            cache_ttl_minutes=30,
            allow_stale_fallback=False,
            now=first.available_at + timedelta(minutes=45),
            fetcher=failing_fetcher,
        )


def test_for_area_live_and_in_place_refresh(tmp_path):
    now_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    base = now_hour - timedelta(hours=4)

    light_calls = 0

    def light_fetcher(url: str) -> dict:
        nonlocal light_calls
        light_calls += 1
        return _mock_open_meteo_payload(base, [0.0] * 12)

    forecaster = FutureFloodForecaster.for_area_live(
        "binh_thanh",
        provider="open-meteo",
        cache_ttl_minutes=30,
        rain_forecast_dir=tmp_path,
        fetcher=light_fetcher,
        preload_area=False,
    )
    assert forecaster.area_id == "binh_thanh"
    assert light_calls == 1
    assert forecaster.last_rain_capture is not None
    assert forecaster.last_rain_capture.cache_hit is False
    assert forecaster.model_status == "UNCALIBRATED"

    edge_id = forecaster.edge_ids[0]
    t_query = forecaster.as_of + timedelta(minutes=30)
    dry_forecast = forecaster.predict_edge(edge_id, t_query)
    assert dry_forecast.rainfall_mm == pytest.approx(0.0)
    assert dry_forecast.rain_ponding_m == pytest.approx(0.0)

    # Refresh in place with heavier storm forecast without reloading compiled edge store
    store_before = forecaster._store
    t0 = perf_counter()

    def storm_fetcher(url: str) -> dict:
        return _mock_open_meteo_payload(base, [10.0] * 12)

    refreshed = forecaster.refresh_rain_forecast(
        force_refresh=True,
        fetcher=storm_fetcher,
    )
    refresh_ms = (perf_counter() - t0) * 1000
    assert refreshed.cache_hit is False
    assert forecaster._store is store_before
    assert refresh_ms < 200.0

    wet_forecast = forecaster.predict_edge(edge_id, forecaster.as_of + timedelta(minutes=30))
    assert wet_forecast.rainfall_mm is not None and wet_forecast.rainfall_mm > 0.0
    assert wet_forecast.rain_ponding_m is not None and wet_forecast.rain_ponding_m > 0.0


def test_multi_area_generalization_for_future_hcmc_expansion(tmp_path):
    """Verify a brand-new area (e.g. HCMC) plugs in purely via config + M2 manifest."""
    assert "binh_thanh" in M2RoadProvider().available_areas()
    assert "binh_thanh_drive" in M2RoadProvider().available_areas()

    # 1) Create a synthetic HCMC area config WITHOUT forecast_location to prove
    #    automatic representative_point() resolution from polygon.
    config_dir = tmp_path / "configs"
    elev_dir = tmp_path / "elevation"
    rain_dir = tmp_path / "rain"
    hcmc_config = {
        "area_id": "hcmc_test",
        "polygon_source": "synthetic",
        "polygon_version": "hcmc-test-v1",
        "polygon": {
            "type": "Polygon",
            "coordinates": [
                [
                    [106.68, 10.76],
                    [106.71, 10.76],
                    [106.71, 10.79],
                    [106.68, 10.79],
                    [106.68, 10.76],
                ]
            ],
        },
        "projected_crs": "EPSG:32648",
        "grid_size_m": 1000,
        "grid_origin_m": [680000, 1188000],
        "outside_area_policy": "no_data",
        "rain_window_hours": 1,
        "max_tide_gap_hours": 12,
        "forecast_max_lead_hours": 6,
        "max_rain_capture_age_hours": 6,
        "parameter_version": "hcmc-test-b0-v1",
        "allow_assumed_tide_datum": True,
        "tide_station": "Phu An",
        "default_tide_model": "data/flood/phu_an_2022/calibrated/model.json",
        "defaults": {
            "basin_connected": True,
            "drainage_capacity_mm_h": 0,
            "tide_to_road_offset_m": 0.89,
            "local_tide_transfer_id": "identity",
            "runoff_accumulation_ratio": 1.0,
        },
    }
    atomic_json(config_dir / "hcmc_test_m2.json", hcmc_config)
    assert resolve_area_config_path("hcmc_test", config_dir=config_dir).name == "hcmc_test_m2.json"
    lat, lon = resolve_area_forecast_location(load_area_config(config_dir / "hcmc_test_m2.json"))
    assert 10.76 < lat < 10.79 and 106.68 < lon < 106.71

    # 2) Create a checksum-validated M2 RoadInput + summary.json for hcmc_test
    graph_sha = "a" * 64
    road_payload = {
        "schema_version": "1.0",
        "area_id": "hcmc_test",
        "graph_version": f"sha256:{graph_sha}",
        "crs": "EPSG:4326",
        "edges": [
            {
                "edge_id": "10:20:0",
                "name": "Nguyen Hue",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[106.695, 10.772], [106.705, 10.778]],
                },
                "road_elevation_m": 1.20,
                "elevation_source": "estimated",
                "vertical_datum": "EGM2008",
                "road_structure_class": "ground",
            }
        ],
    }
    elev_dir.mkdir(parents=True, exist_ok=True)
    gz_bytes = gzip.compress(json.dumps(road_payload).encode("utf-8"))
    (elev_dir / "hcmc_test.road_input.json.gz").write_bytes(gz_bytes)
    atomic_json(
        elev_dir / "summary.json",
        [
            {
                "graph": "hcmc_test.graphml.gz",
                "files": {
                    "hcmc_test.graphml.gz": graph_sha,
                    "hcmc_test.road_input.json.gz": hashlib.sha256(gz_bytes).hexdigest(),
                },
            }
        ],
    )
    provider = M2RoadProvider(directory=elev_dir)
    assert provider.available_areas() == ("hcmc_test",)

    # 3) Run for_area_live("hcmc_test") and verify it queries HCMC coords, not Binh Thanh
    now_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    base = now_hour - timedelta(hours=3)
    requested_urls: list[str] = []

    def hcmc_fetcher(url: str) -> dict:
        requested_urls.append(url)
        payload = _mock_open_meteo_payload(base, [20.0] * 10)
        payload["latitude"] = lat
        payload["longitude"] = lon
        return payload

    fc = FutureFloodForecaster.for_area_live(
        "hcmc_test",
        provider="open-meteo",
        config_dir=config_dir,
        road_provider=provider,
        rain_forecast_dir=rain_dir,
        fetcher=hcmc_fetcher,
        output=tmp_path / "areas",
        preload_area=True,
    )
    assert fc.area_id == "hcmc_test"
    assert len(requested_urls) == 1
    assert f"latitude={lat}" in requested_urls[0]
    assert f"longitude={lon}" in requested_urls[0]
    assert "10.8297" not in requested_urls[0]

    window = fc.predict_window((10, 20, 0), fc.as_of, horizon_minutes=120, step_minutes=15)
    assert len(window) == 9
    assert all(pt.h_water_m is not None and pt.rain_ponding_m == pytest.approx(0.020) for pt in window)
    bundle = fc.build_forecast_overlay(fc.as_of, horizon_minutes=120, step_minutes=15)
    assert type(bundle.overlay) is ForecastOverlay
    assert bundle.wet_edge_count == 1


