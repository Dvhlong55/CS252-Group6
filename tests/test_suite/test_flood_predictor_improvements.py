"""Comprehensive tests for M5/M2 flood predictor accuracy, performance, and reliability upgrades."""

from __future__ import annotations

import hashlib
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import networkx as nx
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString

from flood_predictor import (
    DepthUncertainty,
    EdgeSafetyBuffer,
    FutureFloodForecaster,
    SnapshotReader,
    compute_edge_safety_buffer,
    effective_drainage_capacity_mm_h,
    estimate_depth_uncertainty,
    evaluate_route_safety_buffer,
    simulate_ponding_state,
)
from flood_predictor.area_config import fingerprint
from flood_predictor.area_inputs import prepare_area_inputs
from flood_predictor.calibrate_tide_transfer import DATUM as PHU_AN_DATUM
from flood_predictor.calibrate_tide_transfer import calibrate as calibrate_tide_transfer
from flood_predictor.forecast import interpolate_multipoint_rain
from flood_predictor.gee_rain import dataset_spec as gee_dataset_spec
from flood_predictor.harmonic_tide import ESTUARINE_CONSTITUENTS, _times as utide_times, fit_model, load_model
from flood_predictor.rain_bias import apply_bias_correction
from flood_predictor.road_provider import FixtureRoadProvider
from flood_predictor.tomorrow_io import normalize as normalize_tomorrow_io
from flood_predictor.water_depth import HistoricalWaterEstimator
from smartroute.routing.elevation import enrich_elevation, road_input
from smartroute.routing.graph_builder import preprocess

MODEL_PATH = ROOT / "data/flood/phu_an_2022/calibrated/model.json"
BINH_THANH_FIXTURE = ROOT / "configs/areas/binh_thanh.json"


# ---------------------------------------------------------------------------
# 1. Rain bias correction: gauge safety, smooth_convective, duration & cap
# ---------------------------------------------------------------------------


def test_rain_bias_gauge_csv_never_inflated():
    cfg = {
        "enabled": True,
        "method": "convective_burst",
        "burst_threshold_mm": 2.0,
        "burst_factor": 4.0,
    }
    corrected, meta = apply_bias_correction(10.0, "gauge-csv", cfg)
    assert corrected == pytest.approx(10.0)
    assert meta["bias_applied"] is False
    assert meta["burst_applied"] is False

    cfg_smooth = {**cfg, "method": "smooth_convective", "burst_ramp_end_mm_h": 12.0}
    corrected2, meta2 = apply_bias_correction(10.0, "gauge-csv", cfg_smooth)
    assert corrected2 == pytest.approx(10.0)
    assert meta2["bias_applied"] is False
    assert meta2["burst_applied"] is False


def test_rain_bias_smooth_convective_continuity_duration_and_cap():
    cfg = {
        "enabled": True,
        "method": "smooth_convective",
        "default_factor": 1.0,
        "burst_threshold_mm": 2.0,
        "burst_ramp_end_mm_h": 12.0,
        "burst_factor": 4.0,
        "max_corrected_mm_h": 140.0,
    }
    below, _ = apply_bias_correction(1.999, "open-meteo", cfg, duration_hours=1.0)
    above, _ = apply_bias_correction(2.001, "open-meteo", cfg, duration_hours=1.0)
    assert abs(above - below) < 0.01

    at_end, meta_end = apply_bias_correction(12.0, "open-meteo", cfg, duration_hours=1.0)
    assert at_end == pytest.approx(48.0)
    assert meta_end["effective_factor"] == pytest.approx(4.0)

    capped, meta_cap = apply_bias_correction(60.0, "open-meteo", cfg, duration_hours=1.0)
    assert capped == pytest.approx(140.0)
    assert meta_cap["capped"] is True

    # 3 mm in 15 min == 12 mm/h intensity -> full 4x factor -> 12 mm in 15 min
    short_win, meta_short = apply_bias_correction(3.0, "open-meteo", cfg, duration_hours=0.25)
    assert short_win == pytest.approx(12.0)
    assert meta_short["effective_factor"] == pytest.approx(4.0)


# ---------------------------------------------------------------------------
# 2. Water depth: smooth drainage, B1 ponding state, uncertainty, cosine tide
# ---------------------------------------------------------------------------


def test_drainage_smooth_transition_eliminates_tide_cliff():
    model = {
        "enabled": True,
        "method": "tide_rain_regime",
        "smooth_transition": True,
        "low_tide_capacity_mm_h": 27.5,
        "heavy_rain_threshold_mm_h": 70.0,
        "heavy_rain_saturation_mm_h": 80.0,
        "heavy_rain_capacity_mm_h": 22.5,
        "tide_choke_threshold_m": 1.32,
        "tide_full_block_m": 1.60,
        "high_tide_max_capacity_mm_h": 10.0,
        "high_tide_min_capacity_mm_h": 0.0,
    }
    c_below = effective_drainage_capacity_mm_h(
        base_drainage_mm_h=27.5, tide_level_m=1.320, rainfall_mm=30.0, drainage_model=model
    )
    c_above = effective_drainage_capacity_mm_h(
        base_drainage_mm_h=27.5, tide_level_m=1.321, rainfall_mm=30.0, drainage_model=model
    )
    c_mid = effective_drainage_capacity_mm_h(
        base_drainage_mm_h=27.5, tide_level_m=1.460, rainfall_mm=30.0, drainage_model=model
    )
    c_block = effective_drainage_capacity_mm_h(
        base_drainage_mm_h=27.5, tide_level_m=1.600, rainfall_mm=30.0, drainage_model=model
    )
    assert c_below == pytest.approx(27.5)
    assert abs(c_below - c_above) < 0.01
    assert c_mid == pytest.approx(13.75, abs=0.01)
    assert c_block == pytest.approx(0.0)


def test_simulate_ponding_state_accumulation_recession_and_trapped_tide():
    drain_model = {
        "enabled": True,
        "method": "tide_rain_regime",
        "smooth_transition": True,
        "tide_choke_threshold_m": 1.32,
        "tide_full_block_m": 1.60,
        "high_tide_min_capacity_mm_h": 0.0,
    }
    rain = [20.0, 20.0, 20.0, 20.0, 0.0, 0.0, 0.0, 0.0]
    low_hist = simulate_ponding_state(
        step_rain_mm=rain,
        step_tide_m=[0.2] * 8,
        step_hours=0.25,
        road_elevation_m=2.0,
        drainage_capacity_mm_h=27.5,
        drainage_model=drain_model,
        runoff_accumulation_ratio=2.0,
    )
    assert low_hist[3] > low_hist[0] > 0.0
    assert low_hist[7] < low_hist[3]
    assert low_hist[4] > 0.0

    high_hist = simulate_ponding_state(
        step_rain_mm=rain,
        step_tide_m=[0.2, 0.2, 0.2, 0.2, 1.65, 1.65, 1.65, 1.65],
        step_hours=0.25,
        road_elevation_m=2.0,
        drainage_capacity_mm_h=27.5,
        drainage_model=drain_model,
        runoff_accumulation_ratio=2.0,
    )
    assert high_hist[7] == pytest.approx(high_hist[3], abs=1e-6)
    assert high_hist[7] > low_hist[7]


def test_estimate_depth_uncertainty_ordering_and_near_threshold_taper():
    unc = estimate_depth_uncertainty(
        h_water_m=0.20,
        tidal_depth_m=0.10,
        rain_ponding_m=0.10,
        road_elevation_m=2.0,
        tide_in_road_datum_m=2.10,
    )
    assert isinstance(unc, DepthUncertainty)
    assert 0.0 <= unc.h_p10_m <= unc.h_p50_m <= unc.h_p90_m
    assert unc.sigma_m > 0.0

    near = estimate_depth_uncertainty(
        h_water_m=0.0,
        tidal_depth_m=0.0,
        rain_ponding_m=0.0,
        road_elevation_m=2.0,
        tide_in_road_datum_m=1.85,
    )
    assert near.h_p50_m == 0.0
    assert near.h_p90_m > 0.0

    high = estimate_depth_uncertainty(
        h_water_m=0.0,
        tidal_depth_m=0.0,
        rain_ponding_m=0.0,
        road_elevation_m=6.0,
        tide_in_road_datum_m=1.0,
    )
    assert high.h_p90_m == 0.0


def test_historical_tide_cosine_and_harmonic_residual():
    t0 = datetime(2026, 2, 21, 0, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 2, 21, 6, 0, tzinfo=timezone.utc)
    t_q = datetime(2026, 2, 21, 1, 30, tzinfo=timezone.utc)
    tide_obs = {
        t0: {"phu_an_level_m": 0.0, "phu_an_event_type": "low"},
        t1: {"phu_an_level_m": 1.0, "phu_an_event_type": "high"},
    }
    est = HistoricalWaterEstimator.from_series({}, tide_obs)
    lvl_lin, _ = est.tide_at(t_q, method="linear")
    lvl_cos, meta_cos = est.tide_at(t_q, method="cosine")
    assert lvl_lin == pytest.approx(0.25)
    assert lvl_cos == pytest.approx(0.5 * (1.0 - math.cos(math.pi * 0.25)))
    assert meta_cos["method"] == "cosine_between_extrema"

    model = load_model(MODEL_PATH)
    lvl_hr, meta_hr = est.tide_at(t_q, method="harmonic_residual", harmonic_guide=model)
    assert meta_hr["method"] == "harmonic_residual_between_extrema"
    assert math.isfinite(lvl_hr)
    assert est.tide_at(t0, method="harmonic_residual", harmonic_guide=model)[0] == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 3. Harmonic tide: 12-constituent model, fast NumPy parity, lag & residual anchor
# ---------------------------------------------------------------------------


def test_estuarine_harmonic_model_parity_and_residual_assimilation():
    import utide

    model = load_model(MODEL_PATH)
    assert len(model.record["constituents"]) == 12
    assert set(ESTUARINE_CONSTITUENTS).issubset(set(model.record["constituents"]))

    base = datetime(2026, 10, 15, 0, 0, tzinfo=timezone.utc)
    times = [base + timedelta(minutes=37 * k) for k in range(25)]
    fast_vals = model.predict(times)

    coef = model._ensure_coefficients(np, utide)
    shifted = [t + timedelta(minutes=model._lag_minutes) for t in times]
    utide_vals = np.asarray(
        utide.reconstruct(
            utide_times(shifted, np), coef, constit=model.record["constituents"], verbose=False
        ).h,
        dtype=float,
    )
    assert np.max(np.abs(np.asarray(fast_vals) - utide_vals)) < 1e-6

    # Residual assimilation: exact bias at anchor, decays exponentially, ignores future anchors for earlier as_of
    anchor_t = base + timedelta(hours=2)
    base_at_anchor = model.predict([anchor_t])[0]
    obs_level = base_at_anchor + 0.20
    anchored = model.with_residual_anchor(anchor_t, obs_level, decay_hours=6.0)
    assert anchored.predict([anchor_t])[0] == pytest.approx(obs_level, abs=1e-6)
    later = anchor_t + timedelta(hours=6)
    assert (anchored.predict([later])[0] - model.predict([later])[0]) == pytest.approx(
        0.20 * math.exp(-1.0), abs=1e-4
    )
    # Anti-lookahead: when as_of precedes anchor_t, anchor must NOT leak into prediction
    earlier_as_of = datetime(2026, 11, 5, 0, 0, tzinfo=timezone.utc)
    future_anchor = earlier_as_of + timedelta(hours=3)
    anchored_future = model.with_residual_anchor(
        future_anchor, model.predict([future_anchor])[0] + 0.50, decay_hours=6.0
    )
    assert anchored_future.predict([earlier_as_of], as_of=earlier_as_of)[0] == pytest.approx(
        model.predict([earlier_as_of], as_of=earlier_as_of)[0], abs=1e-9
    )


def test_calibrate_tide_transfer_fits_lag(tmp_path):
    t0 = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)
    samples_csv = tmp_path / "samples.csv"
    sample_lines = ["station,time_utc,water_level_m,vertical_datum"]
    for h in range(24 * 32):
        ts = t0 + timedelta(hours=h)
        lvl = (
            0.5
            + 0.8 * math.sin(2 * math.pi * h / 12.4206)
            + 0.4 * math.sin(2 * math.pi * h / 23.9345)
        )
        sample_lines.append(f"SYN,{ts.isoformat()},{lvl:.6f},LOCAL")
    samples_csv.write_text("\n".join(sample_lines) + "\n", encoding="utf-8")

    base_path = tmp_path / "base_model.json"
    fit_model(
        samples_csv,
        base_path,
        station="SYN",
        latitude=10.77,
        vertical_datum="LOCAL",
        source="synthetic",
        available_at="2025-02-05T00:00:00+00:00",
    )
    base_model = load_model(base_path)

    # 128 train (days 0..32) + 36 holdout (days 32..41) with +25 min phase shift, scale 1.1, offset +0.2
    obs_csv = tmp_path / "phu_an.csv"
    cols = (
        "station,kind,value_status,reported_date_local,event_type,"
        "time_utc,water_level_m,vertical_datum,issued_at,source_url,source_sha256"
    )
    lines = [cols]
    for k in range(164):
        obs_t = t0 + timedelta(hours=6 * k + 2)
        pred_shifted = base_model.predict([obs_t + timedelta(minutes=25)])[0]
        lvl = 1.1 * pred_shifted + 0.2
        ev = "high" if k % 2 == 0 else "low"
        lines.append(
            f"Phu An,observed,available,{obs_t.date().isoformat()},{ev},"
            f"{obs_t.isoformat()},{lvl:.5f},{PHU_AN_DATUM},2025-03-01T00:00:00+00:00,local,deadbeef"
        )
    obs_csv.write_text("\n".join(lines) + "\n", encoding="utf-8")

    cal_out = tmp_path / "cal_out"
    report = calibrate_tide_transfer(
        base_path,
        obs_csv,
        cal_out,
        validation_end="2025-03-01T00:00:00+00:00",
        fit_lag=True,
        available_at="2025-03-01T00:00:00+00:00",
    )
    cal_model = load_model(cal_out / "model.json")
    assert abs(cal_model._lag_minutes - 25.0) <= 5.0
    assert abs(cal_model.record["station_transfer"]["b"] - 1.1) < 0.05
    assert abs(cal_model.record["station_transfer"]["a_m"] - 0.2) < 0.05
    assert report["holdout"]["rmse_m"] < 0.05


# ---------------------------------------------------------------------------
# 4. FutureFloodForecaster B1 stateful parity, uncertainty, overlay & SnapshotReader
# ---------------------------------------------------------------------------


def _make_mini_forecaster(tmp_path: Path, rain_by_hour: dict[int, float]) -> FutureFloodForecaster:
    as_of = datetime(2026, 11, 5, 6, 0, tzinfo=timezone.utc)
    times = [(as_of + timedelta(hours=h)).strftime("%Y-%m-%dT%H:00") for h in range(-6, 13)]
    precips = [rain_by_hour.get(h, 0.0) for h in range(-6, 13)]
    rain_file = tmp_path / "rain.json"
    resp = {
        "utc_offset_seconds": 0,
        "hourly_units": {"precipitation": "mm"},
        "hourly": {"time": times, "precipitation": precips},
    }
    rain_file.write_text(
        json.dumps(
            {
                "provider": "open-meteo",
                "product": "forecast",
                "model": "best_match",
                "available_at": (as_of - timedelta(minutes=10)).isoformat(),
                "requested_latitude": 10.8,
                "requested_longitude": 106.7,
                "response_sha256": fingerprint(resp),
                "response": resp,
            }
        ),
        encoding="utf-8",
    )
    road_payload = {
        "schema_version": "1.0",
        "crs": "EPSG:4326",
        "area_id": "test_b1",
        "graph_version": "test-b1-v1",
        "edges": [
            {
                "edge_id": "10:20:0",
                "geometry": {"type": "LineString", "coordinates": [[106.701, 10.794], [106.703, 10.794]]},
                "road_elevation_m": 2.0,
                "elevation_source": "estimated",
                "elevation_dataset": "FABDEM V1-2",
                "vertical_datum": "EGM2008",
                "road_structure_class": "ground",
                "topographic_runoff_ratio": 2.0,
            },
            {
                "edge_id": "20:30:0",
                "geometry": {"type": "LineString", "coordinates": [[106.703, 10.794], [106.705, 10.794]]},
                "road_elevation_m": 1.4,
                "elevation_source": "estimated",
                "elevation_dataset": "FABDEM V1-2",
                "vertical_datum": "EGM2008",
                "road_structure_class": "ground",
                "topographic_runoff_ratio": 3.0,
            },
        ],
    }
    road_path = tmp_path / "roads.json"
    road_path.write_text(json.dumps(road_payload), encoding="utf-8")

    cfg = json.loads(BINH_THANH_FIXTURE.read_text(encoding="utf-8"))
    cfg["area_id"] = "test_b1"
    cfg["allow_assumed_tide_datum"] = True
    cfg["hydrology_mode"] = "b0"
    cfg["defaults"]["drainage_capacity_mm_h"] = 27.5
    cfg["defaults"]["tide_to_road_offset_m"] = 0.89
    cfg["defaults"]["runoff_accumulation_ratio"] = 2.0
    cfg["drainage_model"] = {
        "enabled": True,
        "method": "tide_rain_regime",
        "smooth_transition": True,
        "tide_choke_threshold_m": 1.32,
        "tide_full_block_m": 1.60,
        "high_tide_min_capacity_mm_h": 0.0,
    }
    cfg["rain_bias_correction"] = {"enabled": False}
    cfg["use_edge_runoff_ratio"] = True
    cfg["zone_overrides"] = {}
    cfg["edge_overrides"] = {}
    return FutureFloodForecaster(
        config=cfg,
        road_provider=FixtureRoadProvider(road_path),
        as_of=as_of,
        rain_forecasts=[rain_file],
        tide_source="harmonic",
        tide_model=MODEL_PATH,
        output=tmp_path / "out",
        preload_area=True,
        enforce_as_of_not_future=False,
    )


def test_forecaster_b1_stateful_vectorized_parity_and_uncertainty(tmp_path):
    fc_b0 = _make_mini_forecaster(tmp_path, {0: 60.0, 1: 60.0, 2: 0.0, 3: 0.0})
    fc_b1 = fc_b0.with_hydrology_mode("b1_stateful")

    t_after = fc_b0.as_of + timedelta(hours=2, minutes=15)
    b0_edge = fc_b0.predict_edge("10:20:0", t_after)
    b1_edge = fc_b1.predict_edge("10:20:0", t_after)

    assert b0_edge.rain_ponding_m == pytest.approx(0.0, abs=1e-6)
    assert b1_edge.rain_ponding_m > 0.01

    fast_map = fc_b1.predict_edges_at([t_after])[t_after]
    for eid in ("10:20:0", "20:30:0"):
        scalar = fc_b1.predict_edge(eid, t_after)
        assert fast_map[eid] == pytest.approx(scalar.h_water_m, abs=1e-4)

    d = b1_edge.to_dict()
    assert {"h_p10_m", "h_p50_m", "h_p90_m", "uncertainty_m"}.issubset(d)
    assert d["h_p10_m"] <= d["h_p50_m"] <= d["h_p90_m"]
    telem = fc_b0.estimate_telemetry_dict("10:20:0", t_after)
    assert "h_p90_m" not in telem

    t_now = fc_b0.as_of
    base_tide = fc_b0.predict_edge("10:20:0", t_now).tide_level_m
    anchored = fc_b0.with_tide_residual_anchor(
        observed_at=t_now,
        observed_level_m=base_tide + 0.25,
    )
    assert (
        anchored.predict_edge("10:20:0", t_now).tide_level_m - base_tide
    ) == pytest.approx(0.25, abs=1e-5)

    # FloodHazardOverlay vectorized .get() matches predict_edge()
    live_ov = fc_b0.as_hazard_overlay()
    q_t = t_now + timedelta(minutes=30)
    hs = live_ov.get((10, 20, 0), q_t.timestamp())
    ref = fc_b0.predict_edge("10:20:0", q_t)
    if ref.h_water_m and ref.h_water_m > 0.0:
        assert hs is not None and hs.depth_m == pytest.approx(ref.h_water_m, abs=1e-5)
    else:
        assert hs is None


def test_snapshot_reader_o1_lookup_and_integrity(tmp_path):
    snap = tmp_path / "snap"
    snap.mkdir()
    rows = [
        {"edge_id": "1:2:0", "h_water_m": 0.15, "data_status": "OK"},
        {"edge_id": "2:3:0", "h_water_m": 0.0, "data_status": "OK"},
    ]
    edge_file = snap / "edge_depths.json"
    edge_bytes = json.dumps(rows).encode("utf-8")
    edge_file.write_bytes(edge_bytes)
    manifest = {
        "time_utc": "2026-11-05T06:00:00+00:00",
        "artifacts": {
            "edge_depths.json": {
                "sha256": hashlib.sha256(edge_bytes).hexdigest(),
                "bytes": len(edge_bytes),
            }
        },
    }
    (snap / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    reader = SnapshotReader(snap)
    assert len(reader) == 2
    assert reader.lookup("1:2:0", t0="2026-11-05T06:00:00+00:00")["h_water_m"] == 0.15
    assert reader.lookup("1:2:0")["h_telemetry_m"] == 0.15
    with pytest.raises(KeyError):
        reader.lookup("missing")
    with pytest.raises(ValueError, match="does not match"):
        reader.lookup("1:2:0", t0="2026-11-05T07:00:00+00:00")


# ---------------------------------------------------------------------------
# 5. Satellite pixel dedup, Tomorrow.io 15m nowcast, IDW multi-point rain
# ---------------------------------------------------------------------------


def test_satellite_pixel_deduplication_collapses_nearby_zones(tmp_path):
    mapping = {
        "zones": [
            {"zone_id": "z1", "representative_lat": 10.801, "representative_lon": 106.701},
            {"zone_id": "z2", "representative_lat": 10.804, "representative_lon": 106.705},
            {"zone_id": "z3", "representative_lat": 10.809, "representative_lon": 106.709},
        ]
    }
    cfg = {
        "rain_window_hours": 1.0,
        "max_tide_gap_hours": 12.0,
        "deduplicate_satellite_pixels": True,
    }
    calls = []

    def fake_gee_fetch(latitude, longitude, start, end, *, provider, project, on_attempt):
        calls.append((latitude, longitude))
        on_attempt()
        spec = gee_dataset_spec(provider)
        rows = [["id", "longitude", "latitude", "time", spec["band"]]]
        cursor = start
        while cursor < end:
            rows.append([str(cursor), longitude, latitude, cursor.timestamp() * 1000, 12.0])
            cursor += timedelta(minutes=spec["step_minutes"])
        return {
            "provider": provider,
            **spec,
            "unit": "mm/h",
            "interval": "starting_at_timestamp",
            "image_statuses": ["provisional"],
            "region": rows,
        }

    tide_csv = tmp_path / "phu_an.csv"
    tide_csv.write_text(
        "station,kind,value_status,reported_date_local,event_type,time_utc,water_level_m,vertical_datum,issued_at,source_url,source_sha256\n"
        f"Phu An,observed,available,2026-02-21,low,2026-02-21T06:00:00+00:00,0.2,{PHU_AN_DATUM},2026-02-22T00:00:00+00:00,u,a\n"
        f"Phu An,observed,available,2026-02-21,high,2026-02-21T12:00:00+00:00,1.2,{PHU_AN_DATUM},2026-02-22T00:00:00+00:00,u,a\n",
        encoding="utf-8",
    )
    out = prepare_area_inputs(
        mapping,
        cfg,
        at="2026-02-21T07:00:00+00:00",
        phu_an_csv=tide_csv,
        rain_source="gee-gsmap",
        gee_project="test-project",
        cache_dir=tmp_path / "sat_cache",
        gee_fetcher=fake_gee_fetch,
        request_pause_s=0,
    )
    assert len(calls) == 1
    assert len(out["zone_rain_sources"]) == 3


def test_tomorrow_io_15m_nowcast_and_idw_multipoint():
    payload = {
        "data": {
            "timelines": [
                {
                    "timestep": "15m",
                    "intervals": [
                        {"startTime": "2026-11-05T06:15:00Z", "values": {"rainAccumulation": 2.0}},
                        {"startTime": "2026-11-05T06:30:00Z", "values": {"rainAccumulation": 3.0}},
                        {"startTime": "2026-11-05T06:45:00Z", "values": {"rainAccumulation": 4.0}},
                        {"startTime": "2026-11-05T07:00:00Z", "values": {"rainAccumulation": 1.0}},
                        {"startTime": "2026-11-05T07:15:00Z", "values": {"rainAccumulation": 5.0}},
                    ],
                }
            ]
        }
    }
    rows = normalize_tomorrow_io(payload, expected_timestep="15m")
    h7 = datetime(2026, 11, 5, 7, 0, tzinfo=timezone.utc)
    h8 = datetime(2026, 11, 5, 8, 0, tzinfo=timezone.utc)
    assert rows[h7]["precipitation_mm"] == pytest.approx(10.0)
    assert rows[h8]["precipitation_mm"] is None

    s1 = {h7: 10.0}
    s2 = {h7: 30.0}
    mid = interpolate_multipoint_rain([(10.80, 106.70, s1), (10.84, 106.70, s2)], 10.82, 106.70)
    assert mid[h7] == pytest.approx(20.0, abs=1e-6)
    exact = interpolate_multipoint_rain([(10.80, 106.70, s1), (10.84, 106.70, s2)], 10.80, 106.70)
    assert exact[h7] == pytest.approx(10.0)


# ---------------------------------------------------------------------------
# 6. Safety buffer: water drag slowdown & 2-hop dead-end escape rejection
# ---------------------------------------------------------------------------


def test_safety_buffer_water_drag_slows_crossing_time(tmp_path):
    fc = _make_mini_forecaster(tmp_path, {0: 85.0, 1: 85.0})
    t0 = fc.as_of + timedelta(minutes=30)
    depth = fc.h_water("10:20:0", t0)
    assert depth is not None and 0.05 < depth < 0.25

    edge_len = fc.edge_length_m("10:20:0")
    speed = 5.0
    dry_time = edge_len / speed

    buf = compute_edge_safety_buffer(
        fc, "10:20:0", t0, h_safe_m=0.25, speed_mps=speed, horizon_minutes=60
    )
    assert isinstance(buf, EdgeSafetyBuffer)
    assert buf.crossing_time_s > dry_time


def test_safety_buffer_rejects_deadend_and_flooded_trap_escapes(tmp_path):
    as_of = datetime(2026, 11, 5, 6, 0, tzinfo=timezone.utc)
    rain_file = tmp_path / "rain_esc.json"
    times = [(as_of + timedelta(hours=h)).strftime("%Y-%m-%dT%H:00") for h in range(-1, 6)]
    resp_esc = {
        "utc_offset_seconds": 0,
        "hourly_units": {"precipitation": "mm"},
        "hourly": {"time": times, "precipitation": [80.0] * len(times)},
    }
    rain_file.write_text(
        json.dumps(
            {
                "provider": "open-meteo",
                "product": "forecast",
                "model": "best_match",
                "available_at": (as_of - timedelta(minutes=10)).isoformat(),
                "requested_latitude": 10.8,
                "requested_longitude": 106.7,
                "response_sha256": fingerprint(resp_esc),
                "response": resp_esc,
            }
        ),
        encoding="utf-8",
    )

    def _edge(eid: str, elev: float, x0: float):
        return {
            "edge_id": eid,
            "geometry": {"type": "LineString", "coordinates": [[x0, 10.794], [x0 + 0.001, 10.794]]},
            "road_elevation_m": elev,
            "elevation_source": "estimated",
            "elevation_dataset": "FABDEM V1-2",
            "vertical_datum": "EGM2008",
            "road_structure_class": "ground",
        }

    edges = [
        _edge("1:2:0", 5.0, 106.701),
        _edge("2:3:0", 0.2, 106.702),  # flooded threat
        _edge("2:4:0", 5.0, 106.702),  # dead-end alley (only 4->2 back)
        _edge("4:2:0", 5.0, 106.703),
        _edge("2:5:0", 5.0, 106.702),  # trap leading only to flooded 5->6
        _edge("5:6:0", 0.2, 106.703),
        _edge("2:7:0", 5.0, 106.702),  # valid escape leading to dry 7->8
        _edge("7:8:0", 5.0, 106.703),
    ]
    road_path = tmp_path / "esc_roads.json"
    road_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "crs": "EPSG:4326",
                "area_id": "test_esc",
                "graph_version": "esc-v1",
                "edges": edges,
            }
        ),
        encoding="utf-8",
    )
    cfg = json.loads(BINH_THANH_FIXTURE.read_text(encoding="utf-8"))
    cfg["area_id"] = "test_esc"
    cfg["allow_assumed_tide_datum"] = True
    cfg["defaults"]["tide_to_road_offset_m"] = 0.89
    cfg["defaults"]["drainage_capacity_mm_h"] = 27.5
    cfg["defaults"]["runoff_accumulation_ratio"] = 1.0
    cfg["rain_bias_correction"] = {"enabled": False}
    cfg["zone_overrides"] = {}
    cfg["edge_overrides"] = {}
    fc = FutureFloodForecaster(
        config=cfg,
        road_provider=FixtureRoadProvider(road_path),
        as_of=as_of,
        rain_forecasts=[rain_file],
        tide_source="harmonic",
        tide_model=MODEL_PATH,
        output=tmp_path / "out_esc",
        preload_area=True,
        enforce_as_of_not_future=False,
    )
    g = nx.MultiDiGraph()
    for e in edges:
        u, v, k = (int(p) for p in e["edge_id"].split(":"))
        g.add_edge(u, v, key=k)

    t_eval = as_of + timedelta(hours=1)
    assert fc.h_water("2:3:0", t_eval) > 0.20
    assert fc.h_water("2:7:0", t_eval) < 0.20

    res = evaluate_route_safety_buffer(
        fc,
        upcoming_edges=["1:2:0", "2:3:0"],
        current_time=t_eval,
        h_safe_m=0.20,
        graph=g,
        horizon_minutes=60,
    )
    assert res.decision_node_id == 2
    assert res.escape_edge_ids == ("2:7:0",)


# ---------------------------------------------------------------------------
# 7. Elevation: FABDEM 0.0 m water pixel masking & topographic runoff ratio
# ---------------------------------------------------------------------------


def test_elevation_masks_zero_water_pixels_and_computes_tpi_runoff(tmp_path):
    arr = np.full((9, 9), 2.5, dtype="float32")
    arr[:, 0] = 0.0  # flattened river pixel
    arr[1, 4:7] = 4.5  # ridge
    arr[7, 4:7] = 1.3  # local depression
    dem_path = tmp_path / "dem_water.tif"
    with rasterio.open(
        dem_path,
        "w",
        driver="GTiff",
        width=9,
        height=9,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=from_origin(0, 9, 1, 1),
        nodata=-9999,
    ) as dst:
        dst.write(arr, 1)
    dem_path.with_suffix(".meta.json").write_text(
        json.dumps(
            {
                "dataset": "FABDEM V1-2",
                "vertical_datum": "EGM2008",
                "vertical_units": "m",
                "resolution_arcsec": 1,
                "sha256": hashlib.sha256(dem_path.read_bytes()).hexdigest(),
            }
        ),
        encoding="utf-8",
    )

    g = nx.MultiDiGraph(crs="EPSG:4326")
    # Connect all 3 test edges into a single strongly connected component for preprocess()
    g.add_edge(1, 2, geometry=LineString([(0.5, 4.5), (2.5, 4.5)]))
    g.add_edge(2, 1, geometry=LineString([(2.5, 4.5), (0.5, 4.5)]))
    g.add_edge(2, 3, geometry=LineString([(2.5, 4.5), (4.5, 7.5)]))
    g.add_edge(3, 2, geometry=LineString([(4.5, 7.5), (2.5, 4.5)]))
    g.add_edge(3, 4, geometry=LineString([(4.5, 7.5), (6.5, 7.5)]))
    g.add_edge(4, 3, geometry=LineString([(6.5, 7.5), (4.5, 7.5)]))
    g.add_edge(4, 5, geometry=LineString([(6.5, 7.5), (4.5, 1.5)]))
    g.add_edge(5, 4, geometry=LineString([(4.5, 1.5), (6.5, 7.5)]))
    g.add_edge(5, 6, geometry=LineString([(4.5, 1.5), (6.5, 1.5)]))
    g.add_edge(6, 5, geometry=LineString([(6.5, 1.5), (4.5, 1.5)]))
    for n, (x, y) in {
        1: (0.5, 4.5), 2: (2.5, 4.5),
        3: (4.5, 7.5), 4: (6.5, 7.5),
        5: (4.5, 1.5), 6: (6.5, 1.5),
    }.items():
        g.nodes[n]["x"] = x
        g.nodes[n]["y"] = y
    g = preprocess(g)

    enriched = enrich_elevation(g, dem_path)
    embankment = enriched[1][2][0]
    ridge = enriched[3][4][0]
    depression = enriched[5][6][0]

    assert embankment["road_elevation_m"] == pytest.approx(2.5)
    assert ridge["topographic_runoff_ratio"] <= 1.2
    assert depression["topographic_runoff_ratio"] > ridge["topographic_runoff_ratio"]

    payload = road_input(enriched, "water-test")
    by_id = {e["edge_id"]: e for e in payload["edges"]}
    assert by_id["1:2:0"]["road_elevation_m"] == pytest.approx(2.5)
    assert by_id["5:6:0"]["topographic_runoff_ratio"] > by_id["3:4:0"]["topographic_runoff_ratio"]
