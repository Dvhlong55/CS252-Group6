"""Tests for Binh Thanh flood-depth calibration, B1 recession parity, and storm evaluation."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests/benchmark"))

import replay_binh_thanh_storms as rbs
from flood_predictor.area_config import load_area_config, validate_area_config
from flood_predictor.future_forecast import FutureFloodForecaster
from flood_predictor.road_provider import FixtureRoadProvider

MODEL_PATH = ROOT / "data/flood/phu_an_2022/calibrated/model.json"
BINH_THANH_CFG = ROOT / "configs/areas/binh_thanh_m2.json"
STORM_FIXTURE = ROOT / "tests/evaluation_results/binh_thanh_storm_inputs.json"


def _make_b1_test_forecaster(tmp_path: Path, *, recession_scale: float = 1.0) -> FutureFloodForecaster:
    as_of = datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc)
    rain_series = {
        as_of - timedelta(hours=2): 0.0,
        as_of - timedelta(hours=1): 65.0,
        as_of: 65.0,
        as_of + timedelta(hours=1): 0.0,
        as_of + timedelta(hours=2): 0.0,
    }
    road_payload = {
        "schema_version": "1.0",
        "crs": "EPSG:4326",
        "area_id": "test_b1_rec",
        "graph_version": "test-b1-rec-v1",
        "edges": [
            {
                "edge_id": "10:20:0",
                "name": "Nguyen Huu Canh",
                "geometry": {"type": "LineString", "coordinates": [[106.712, 10.793], [106.715, 10.794]]},
                "road_elevation_m": 2.45,
                "elevation_source": "estimated",
                "elevation_dataset": "FABDEM_V1-2",
                "vertical_datum": "EGM2008",
                "road_structure_class": "ground",
                "topographic_runoff_ratio": 3.2,
            },
            {
                "edge_id": "20:30:0",
                "name": "Ung Van Khiem",
                "geometry": {"type": "LineString", "coordinates": [[106.715, 10.805], [106.719, 10.806]]},
                "road_elevation_m": 2.85,
                "elevation_source": "estimated",
                "elevation_dataset": "FABDEM_V1-2",
                "vertical_datum": "EGM2008",
                "road_structure_class": "ground",
                "topographic_runoff_ratio": 2.5,
            },
        ],
    }
    tmp_path.mkdir(parents=True, exist_ok=True)
    road_path = tmp_path / "roads.json"
    road_path.write_text(json.dumps(road_payload), encoding="utf-8")

    cfg = load_area_config(BINH_THANH_CFG)
    cfg["area_id"] = "test_b1_rec"
    cfg["allow_assumed_tide_datum"] = True
    cfg["hydrology_mode"] = "b1_stateful"
    cfg["b1_warmup_hours"] = 3.0
    cfg["b1_step_minutes"] = 15
    cfg["b1_recession_scale"] = recession_scale
    cfg["use_edge_runoff_ratio"] = True
    cfg["defaults"]["drainage_capacity_mm_h"] = 27.5
    cfg["defaults"]["tide_to_road_offset_m"] = 0.89
    cfg["rain_bias_correction"] = {"enabled": False}
    cfg["zone_overrides"] = {}
    cfg["edge_overrides"] = {}
    return FutureFloodForecaster(
        config=cfg,
        road_provider=FixtureRoadProvider(road_path),
        as_of=as_of,
        rain_series=rain_series,
        apply_rain_bias=False,
        tide_source="harmonic",
        tide_model=MODEL_PATH,
        output=tmp_path / "out",
        preload_area=True,
        enforce_as_of_not_future=False,
    )


def test_b1_recession_scale_parity_single_vs_vectorized_and_overlay(tmp_path):
    """Verify recession_scale propagates identically to single-edge and vectorized batch branches."""
    fc_slow = _make_b1_test_forecaster(tmp_path / "slow", recession_scale=0.35)
    fc_std = fc_slow.with_hydrology_mode("b1_stateful", recession_scale=1.0)
    fc_fast = fc_slow.with_hydrology_mode("b1_stateful", recession_scale=1.5)

    t_rec = fc_slow.as_of + timedelta(hours=1)  # 1h into dry recession

    for fc in (fc_slow, fc_std, fc_fast):
        batch = fc.predict_edges_at([t_rec])[t_rec]
        overlay_bundle = fc.build_forecast_overlay(t_rec, horizon_minutes=0, step_minutes=15)
        lazy_ov = fc.as_hazard_overlay()
        for eid, etuple in (("10:20:0", (10, 20, 0)), ("20:30:0", (20, 30, 0))):
            single = fc.predict_edge(eid, t_rec).h_water_m
            assert single is not None
            assert batch[eid] == pytest.approx(single, rel=1e-12, abs=1e-12)
            ov_state = overlay_bundle.overlay.get(etuple, t_rec.timestamp())
            lazy_state = lazy_ov.get(etuple, t_rec.timestamp())
            if single > 0.0:
                assert ov_state is not None and ov_state.depth_m == pytest.approx(single, rel=1e-12, abs=1e-12)
                assert lazy_state is not None and lazy_state.depth_m == pytest.approx(single, rel=1e-12, abs=1e-12)
            else:
                assert ov_state is None and lazy_state is None

    # Physical ordering: slower recession retains strictly more water after rain stops
    d_slow = fc_slow.predict_edge("10:20:0", t_rec).rain_ponding_m
    d_std = fc_std.predict_edge("10:20:0", t_rec).rain_ponding_m
    d_fast = fc_fast.predict_edge("10:20:0", t_rec).rain_ponding_m
    assert d_slow is not None and d_std is not None and d_fast is not None
    assert d_slow > d_std > d_fast


def test_live_refresh_preserves_b1_settings_and_model_overrides_are_validated(tmp_path):
    fc = _make_b1_test_forecaster(tmp_path, recession_scale=0.35)
    at = fc.as_of + timedelta(hours=1)
    expected = fc.predict_edge("10:20:0", at).h_water_m
    live = fc.for_live_rain_refresh()
    depths, valid = live.depth_arrays_at(at)
    index = live._store.edge_ids.index("10:20:0")
    assert valid[index] and depths[index] == pytest.approx(expected)
    for kwargs in ({"step_minutes": 0}, {"step_minutes": 0.5}, {"warmup_hours": float("nan")}):
        with pytest.raises(ValueError):
            fc.with_hydrology_mode("b1_stateful", **kwargs)


def test_area_config_validates_b1_parameters():
    cfg = load_area_config(BINH_THANH_CFG)
    assert cfg["hydrology_mode"] == "b1_stateful"
    assert cfg["b1_warmup_hours"] == 3.0
    assert cfg["b1_step_minutes"] == 15
    assert cfg["b1_recession_scale"] == 1.0
    assert cfg["rain_bias_correction"]["burst_factor"] == 3.0

    bad_rec = dict(cfg, b1_recession_scale=-0.1)
    with pytest.raises(ValueError, match="b1_recession_scale"):
        validate_area_config(bad_rec)

    bad_warm = dict(cfg, b1_warmup_hours=0)
    with pytest.raises(ValueError, match="b1_warmup_hours"):
        validate_area_config(bad_warm)

    bad_step = dict(cfg, b1_step_minutes=0)
    with pytest.raises(ValueError, match="b1_step_minutes"):
        validate_area_config(bad_step)


def test_storm_fixture_has_manor_paired_labels_and_scoring_helpers():
    assert rbs.interval_error_cm(0.0, 20.0, 30.0) == 20.0
    assert rbs.interval_error_cm(25.0, 20.0, 30.0) == 0.0
    assert rbs.interval_error_cm(35.0, 20.0, 30.0) == 5.0
    assert rbs.interval_error_cm(7.5, 0.0, 0.0) == 7.5

    # Bidirectional deduplication merges reversed identical coordinates
    e_fwd = {"edge_id": "1:2:0", "geometry": {"coordinates": [[106.71, 10.80], [106.72, 10.81]]}}
    e_rev = {"edge_id": "2:1:0", "geometry": {"coordinates": [[106.72, 10.81], [106.71, 10.80]]}}
    assert rbs.canonical_segment_key(e_fwd) == rbs.canonical_segment_key(e_rev)

    fixture = json.loads(STORM_FIXTURE.read_text("utf-8"))
    manor_ev = next(e for e in fixture["events"] if e["date"] == "2020-05-20")
    assert manor_ev["infrastructure_era"] == "pre_2021_upgrade"
    obs_by_id = {o["observation_id"]: o for o in manor_ev["observations"]}
    assert "bt_20200520_nhc_manor_midday" in obs_by_id
    assert "bt_20200520_nhc_manor_dry_14h" in obs_by_id
    assert obs_by_id["bt_20200520_nhc_manor_midday"]["depth_min_cm"] == 20.0
    assert obs_by_id["bt_20200520_nhc_manor_midday"]["depth_max_cm"] == 30.0
    assert obs_by_id["bt_20200520_nhc_manor_dry_14h"]["depth_min_cm"] == 0.0
    assert obs_by_id["bt_20200520_nhc_manor_dry_14h"]["depth_max_cm"] == 0.0
