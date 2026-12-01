"""Integration tests verifying M5 FutureFloodForecaster, dynamic C_drain, and Safety Buffer wiring in server.py."""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest

from src.flood_predictor.demo_hydrology import compute_hydrology_snapshot


@pytest.fixture(scope="module")
def srv():
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("m5_integrated_server", root / "server.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.ROUTER_AVAILABLE, "Requires committed Binh Thanh graph"
    assert module.M5_AVAILABLE, "Requires M5 FutureFloodForecaster"
    return module


def _call_handler(module, method_name: str, payload: str) -> dict:
    captured: list[dict] = []
    handler = SimpleNamespace(send_json_response=captured.append)
    getattr(module.SmartRouteHandler, method_name)(handler, payload)
    assert len(captured) == 1
    # Strict JSON check: forbid NaN / Infinity
    return json.loads(json.dumps(captured[0], allow_nan=False))


def test_demo_hydrology_uses_dynamic_c_drain_regime():
    peak = compute_hydrology_snapshot("2026-11-21", "17:30")
    low = compute_hydrology_snapshot("2026-11-21", "10:00")

    assert peak["drainage_model"] == "tide_rain_regime"
    assert peak["tide_phu_an_m"] >= 1.60
    # At BĐ III (>= 1.60 m), tidal outfall choking drives C_drain_eff to 0.0 mm/h
    assert peak["effective_drainage_mm_h"] == 0.0
    assert peak["max_flood_depth_cm"] >= peak["primary_depth_cm"] > 30
    assert all(z["effective_drainage_mm_h"] == 0.0 for z in peak["zones"])

    # At low tide (<= 1.32 m) and dry weather, base C_drain stays intact
    assert low["tide_phu_an_m"] < 1.32
    assert low["effective_drainage_mm_h"] == 28.0
    assert low["max_flood_depth_cm"] == 0


def test_route_api_includes_m5_safety_and_edges(srv):
    res = _call_handler(
        srv,
        "handle_route_api",
        urlencode(dict(orig="hang_xanh", dest="ftu2", veh="SCOOTER_AUTO", date="2026-11-21", time="17:30")),
    )
    assert res["status"] == "OK"
    assert res["engine"] == "astar_offline"
    assert len(res["edges"]) > 0
    assert len(res["arrival_times"]) >= len(res["edges"])
    assert res["hydrology"]["effective_drainage_mm_h"] == 0.0
    assert res["m5_safety"] is not None
    assert res["m5_safety"]["alert_level"] in ("NONE", "WARNING", "CRITICAL")
    assert res["m5_safety"]["evaluated_edge_count"] > 0
    assert isinstance(res["m5_safety"]["message_vi"], str) and res["m5_safety"]["message_vi"]


def test_departure_advisor_uses_m5_forecaster_and_real_routing(srv):
    res = _call_handler(
        srv,
        "handle_departure_advisor_api",
        urlencode(dict(orig="hang_xanh", dest="ftu2", date="2026-11-21", time="17:30", vehicle="Honda Vision", h_safe="20")),
    )
    assert res["m5_engine"] == "FutureFloodForecaster"
    assert res["drainage_model"] == "tide_rain_regime"
    assert len(res["slots"]) == 9  # 0..120 min step 15 min
    assert any(s["is_golden"] for s in res["slots"])
    first = res["slots"][0]
    assert first["max_flood_cm"] > 20.0
    assert first["effective_drainage_mm_h"] == 0.0
    assert first["eta_minutes"] > 0
    # Later slot after evening tide subsides should have lower flood & restored C_drain
    last = res["slots"][-1]
    assert last["max_flood_cm"] < first["max_flood_cm"]
    assert last["effective_drainage_mm_h"] > first["effective_drainage_mm_h"]


def test_safety_buffer_api_with_rain_surge_triggers_ponr_or_warning(srv):
    route = _call_handler(
        srv,
        "handle_route_api",
        urlencode(dict(orig="hang_xanh", dest="ftu2", veh="SCOOTER_AUTO", date="2026-11-21", time="17:30")),
    )
    payload = json.dumps({
        "date": "2026-11-21",
        "time": "17:30",
        "veh": "SCOOTER_AUTO",
        "custom_h": 0.20,
        "edges": route["edges"],
        "arrival_times": route["arrival_times"],
        "progress_ratio": 0.0,
        "rain_surge_mm_h": 120.0,
        "surge_pre_min": 30.0,
        "surge_duration_min": 120.0,
    })
    res = _call_handler(srv, "handle_safety_buffer_api", payload)
    assert res["status"] == "OK"
    assert res["model_status"] == "SCENARIO"
    assert res["rain_surge_mm_h"] == 120.0
    assert res["alert_level"] in ("WARNING", "CRITICAL")
    assert res["max_dh_dt_cm_per_min"] is not None and res["max_dh_dt_cm_per_min"] > 0.0
    assert res["min_safety_buffer_s"] is not None
    assert res["threat_point"] is not None and len(res["threat_point"]) == 2
    assert res["decision_node_id"] is not None
    assert res["decision_point"] is not None and len(res["decision_point"]) == 2
    assert "dâng" in res["message_vi"] or "ngập" in res["message_vi"]


def test_m5_forecast_api_single_edge_and_latlon(srv):
    res = _call_handler(
        srv,
        "handle_m5_forecast_api",
        urlencode(dict(lat="10.8059", lon="106.7160", date="2026-11-21", time="17:30", rain_surge_mm_h="90", surge_pre_min="20")),
    )
    assert res["status"] == "OK"
    assert ":" in res["edge_id"]
    assert len(res["window"]) == 9
    assert res["rising_rate"]["edge_id"] == res["edge_id"]
    assert res["safety_buffer"]["edge_id"] == res["edge_id"]
    assert res["weather_forecast"] is not None


def test_m5_flood_map_5km_returns_per_road_depths_and_segments(srv):
    res = _call_handler(
        srv,
        "handle_m5_flood_map_api",
        urlencode(dict(lat="10.8016", lon="106.7115", radius_m="5000", date="2026-11-21", time="17:30", veh="SCOOTER_AUTO", live="0")),
    )
    assert res["status"] == "OK"
    assert res["radius_m"] == 5000
    assert res["summary"]["total_edges_in_radius"] > 1000
    assert res["summary"]["total_named_streets"] > 50
    assert res["summary"]["flooded_named_streets"] > 0
    assert len(res["streets"]) == res["summary"]["total_named_streets"]
    assert res["weather_forecast"] is not None
    assert res["weather_forecast"]["mode"] == "scenario"

    # Streets must be sorted descending by max_depth_cm
    depths = [st["max_depth_cm"] for st in res["streets"]]
    assert depths == sorted(depths, reverse=True)

    assert len(res["segments"]) > 0
    for seg in res["segments"]:
        assert len(seg["coords"]) >= 2
        assert seg["distance_m"] <= 5000
        assert seg["severity"] in ("SHALLOW", "MODERATE", "DEEP", "SEVERE")


def test_m5_flood_map_changes_with_selected_time(srv):
    peak = _call_handler(
        srv,
        "handle_m5_flood_map_api",
        urlencode(dict(lat="10.8016", lon="106.7115", radius_m="5000", date="2026-11-29", time="06:00", live="0")),
    )
    low = _call_handler(
        srv,
        "handle_m5_flood_map_api",
        urlencode(dict(lat="10.8016", lon="106.7115", radius_m="5000", date="2026-11-29", time="00:00", live="0")),
    )
    assert peak["status"] == "OK" and low["status"] == "OK"
    assert peak["summary"]["flooded_edges_5cm"] > low["summary"]["flooded_edges_5cm"]
    assert peak["summary"]["max_depth_cm"] > low["summary"]["max_depth_cm"]


def test_vinhomes_embankment_blocks_tide_but_allows_rain_ponding(srv):
    at = datetime(2026, 12, 1, 0, 28, tzinfo=timezone.utc)  # 07:28 in Bình Thạnh
    base = srv._get_m5_base_forecaster("binh_thanh")
    hours = [at.replace(minute=0) + timedelta(hours=h) for h in range(-5, 3)]
    dry = base.with_rain_series(dict.fromkeys(hours, 0.0), as_of=at)
    villas = "4947173922:4947173924:0"  # FABDEM 0.98 m, previously 60.4 cm of tidal depth
    # Both directions of a road inside the bounding box but outside the protected polygon.
    outside = ("6859224524:10139212019:0", "10139212019:6859224524:0")
    for tide_m in (0.694, 1.299):
        fc = dry.with_tide_residual_anchor(at, tide_m)
        depths, valid = fc.depth_arrays_at(at)
        for eid in (villas, *outside):
            expected = 0.0 if eid == villas else max(0.0, tide_m + 0.89 - 1.83)
            idx = fc.edge_ids.index(eid)
            assert valid[idx]
            assert depths[idx] == pytest.approx(expected, abs=1e-6)
            assert fc.predict_edge(eid, at).tidal_depth_m == pytest.approx(expected, abs=1e-6)

    wet = base.with_rain_series(dict.fromkeys(hours, 70.0), as_of=at).with_tide_residual_anchor(at, 0.694)
    prediction = wet.predict_edge(villas, at)
    assert prediction.tidal_depth_m == 0.0
    assert prediction.rain_ponding_m > 0.0
    depths, valid = wet.depth_arrays_at(at)
    idx = wet.edge_ids.index(villas)
    assert valid[idx] and depths[idx] == pytest.approx(prediction.rain_ponding_m)


def test_m5_live_weather_forecast_auto_mode_and_hhmm_clamping(srv, monkeypatch, tmp_path):
    from src.flood_predictor.area_config import resolve_area_forecast_location
    from src.flood_predictor.forecast import capture_rain

    monkeypatch.setattr(srv, "_M5_LIVE_FORECASTER", None)
    monkeypatch.setattr(srv, "_M5_LIVE_LAST_CHECK", 0.0)
    base_fc = srv._get_m5_base_forecaster("binh_thanh")
    assert base_fc is not None
    req_lat, req_lon = resolve_area_forecast_location(base_fc._config)

    now_utc = datetime.now(timezone.utc)
    hourly_times = [(now_utc + timedelta(hours=h)).strftime("%Y-%m-%dT%H:00") for h in range(-2, 24)]
    fake_raw = {
        "latitude": req_lat,
        "longitude": req_lon,
        "utc_offset_seconds": 0,
        "hourly_units": {"time": "iso8601", "precipitation": "mm"},
        "hourly": {
            "time": hourly_times,
            "precipitation": [4.5 for _ in hourly_times],
        },
    }
    captured_path = capture_rain(
        req_lat,
        req_lon,
        tmp_path,
        fetcher=lambda _url: fake_raw,
        provider="open-meteo",
    )

    monkeypatch.setitem(base_fc._live_rain_defaults, "directory", tmp_path)

    # Simulate HTML <input type="time"> HH:MM truncation slightly earlier than as_of
    truncated_dt = now_utc - timedelta(seconds=45)
    fc, query_dt, meta = srv.resolve_m5_forecaster_with_meta(truncated_dt, live_mode="auto")
    assert fc is not None
    assert query_dt >= fc.as_of
    assert meta is not None
    assert meta["mode"] == "live_open_meteo"
    assert meta["provider"] == "open-meteo"
    assert meta["model_status"] == "UNCALIBRATED"
    assert meta["capture_file"] == captured_path.name
    assert meta["cache_hit"] is True
    assert meta["rainfall_1h_mm"] is not None and meta["rainfall_1h_mm"] > 0.0
    # The live clone must also evaluate depths with the area's B1 settings.
    depths, valid = fc.depth_arrays_at(query_dt)
    idx = next(i for i, ok in enumerate(valid) if ok)
    assert depths[idx] == pytest.approx(fc.predict_edge(fc._store.edge_ids[idx], query_dt).h_water_m)
