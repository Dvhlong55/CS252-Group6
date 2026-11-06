"""Tests for rainfall bias correction, multi-model ensemble, and IMERG Final."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest

from src.flood_predictor import area_inputs, forecast, gee_rain, open_meteo
from src.flood_predictor.area_config import atomic_json, fingerprint, load_area_config, read_json
from src.flood_predictor.open_meteo import DataError
from src.flood_predictor.phu_an import export_csv
from src.flood_predictor.rain_bias import (
    DEFAULT_BIAS_FACTORS,
    apply_bias_correction,
    get_bias_factor,
    validate_bias_config,
)
from src.flood_predictor.zoning import build_area_mapping

ROOT = Path(__file__).resolve().parents[2]
AT = "2026-02-21T07:00:00+07:00"


def test_imerg_final_provider_registered():
    assert "gee-imerg-final" in gee_rain.PROVIDERS
    spec = gee_rain.dataset_spec("gee-imerg-final")
    assert spec["collection"] == "NASA/GPM_L3/IMERG_V07"
    assert spec["band"] == "precipitation"
    assert spec["step_minutes"] == 30
    assert spec["scale_m"] == 11132


def test_validate_bias_config():
    validate_bias_config(None)
    validate_bias_config(True)
    validate_bias_config(False)
    validate_bias_config(1.5)
    validate_bias_config(0)
    validate_bias_config({"enabled": True, "factors": {"open-meteo": 2.0}})
    validate_bias_config({"enabled": False, "default_factor": 1.2})
    validate_bias_config({"enabled": True, "method": "convective_burst", "burst_threshold_mm": 2.0, "burst_factor": 6.0})

    with pytest.raises(ValueError, match="non-negative"):
        validate_bias_config(-1.0)
    with pytest.raises(ValueError, match="boolean"):
        validate_bias_config({"enabled": "yes"})
    with pytest.raises(ValueError, match="method"):
        validate_bias_config({"method": "exponential"})
    with pytest.raises(ValueError, match="burst_threshold_mm"):
        validate_bias_config({"burst_threshold_mm": -1.0})
    with pytest.raises(ValueError, match="burst_threshold_mm"):
        validate_bias_config({"burst_threshold_mm": True})
    with pytest.raises(ValueError, match="burst_factor"):
        validate_bias_config({"burst_factor": -2.0})
    with pytest.raises(ValueError, match="burst_factor"):
        validate_bias_config({"burst_factor": "high"})
    with pytest.raises(ValueError, match="dictionary"):
        validate_bias_config({"factors": [1, 2]})
    with pytest.raises(ValueError, match="non-negative"):
        validate_bias_config({"factors": {"open-meteo": -2.0}})
    with pytest.raises(ValueError, match="non-negative"):
        validate_bias_config({"default_factor": -0.5})
    with pytest.raises(ValueError, match="Unsupported"):
        validate_bias_config("invalid")


def test_get_bias_factor():
    # Defaults
    assert get_bias_factor("open-meteo", None) == 1.0
    assert get_bias_factor("open-meteo", False) == 1.0
    assert get_bias_factor("open-meteo", True) == DEFAULT_BIAS_FACTORS["open-meteo"]
    assert get_bias_factor("gee-gsmap", True) == 2.5
    assert get_bias_factor("gee-imerg", True) == 1.3
    assert get_bias_factor("gee-imerg-final", True) == 1.3
    assert get_bias_factor("tomorrow-io", True) == 1.0

    # Number
    assert get_bias_factor("open-meteo", 2.5) == 2.5
    with pytest.raises(ValueError):
        get_bias_factor("open-meteo", -1.0)

    # Dict
    assert get_bias_factor("open-meteo", {"enabled": False, "factors": {"open-meteo": 3.0}}) == 1.0
    assert get_bias_factor("open-meteo", {"enabled": True, "factors": {"open-meteo": 3.0}}) == 3.0
    assert get_bias_factor("unknown", {"enabled": True, "default_factor": 1.8}) == 1.8
    assert get_bias_factor("open-meteo", {"enabled": True}) == DEFAULT_BIAS_FACTORS["open-meteo"]


def test_apply_bias_correction():
    # None preserves None
    corrected, meta = apply_bias_correction(None, "open-meteo", True)
    assert corrected is None
    assert meta["raw_rainfall_mm"] is None
    assert meta["bias_applied"] is False
    assert meta["bias_factor"] == 2.0

    # Dry preserves 0.0
    corrected, meta = apply_bias_correction(0.0, "open-meteo", True)
    assert corrected == 0.0
    assert meta["raw_rainfall_mm"] == 0.0
    assert meta["bias_applied"] is True

    # Scaling applied
    corrected, meta = apply_bias_correction(3.4, "open-meteo", True)
    assert corrected == 6.8
    assert meta["raw_rainfall_mm"] == 3.4
    assert meta["bias_applied"] is True
    assert meta["bias_factor"] == 2.0

    # No bias when config is None
    corrected, meta = apply_bias_correction(3.4, "open-meteo", None)
    assert corrected == 3.4
    assert meta["raw_rainfall_mm"] == 3.4
    assert meta["bias_applied"] is False
    assert meta["bias_factor"] == 1.0


def test_open_meteo_multi_model_request_url():
    url = open_meteo.request_url("rain", 10.8, 106.7,
                                 datetime(2026, 10, 8, tzinfo=timezone.utc).date(),
                                 datetime(2026, 10, 9, tzinfo=timezone.utc).date(),
                                 models=["ecmwf_ifs", "icon_seamless"])
    assert "models=ecmwf_ifs%2Cicon_seamless" in url


def test_open_meteo_multi_model_normalize_ensemble_max():
    times = ["2026-10-08T00:00", "2026-10-08T01:00", "2026-10-08T02:00"]
    payload = {
        "latitude": 10.8,
        "longitude": 106.7,
        "utc_offset_seconds": 0,
        "hourly_units": {
            "time": "iso8601",
            "precipitation_ecmwf_ifs": "mm",
            "precipitation_icon_seamless": "mm",
            "rain_ecmwf_ifs": "mm",
            "rain_icon_seamless": "mm",
        },
        "hourly": {
            "time": times,
            "precipitation_ecmwf_ifs": [1.0, 3.0, None],
            "precipitation_icon_seamless": [2.5, 1.5, 0.5],
            "rain_ecmwf_ifs": [0.8, 2.0, None],
            "rain_icon_seamless": [2.0, 1.0, 0.4],
        },
    }
    rows = open_meteo.normalize(payload, "rain")
    t0 = datetime(2026, 10, 8, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 10, 8, 1, tzinfo=timezone.utc)
    t2 = datetime(2026, 10, 8, 2, tzinfo=timezone.utc)

    # Max across models: max(1.0, 2.5) = 2.5
    assert rows[t0]["precipitation_mm"] == 2.5
    assert rows[t0]["rain_mm"] == 2.0
    # max(3.0, 1.5) = 3.0
    assert rows[t1]["precipitation_mm"] == 3.0
    assert rows[t1]["rain_mm"] == 2.0
    # max(None, 0.5) = 0.5
    assert rows[t2]["precipitation_mm"] == 0.5
    assert rows[t2]["rain_mm"] == 0.4


def test_open_meteo_multi_model_invalid_rejected():
    times = ["2026-10-08T00:00"]
    # Unit mismatch
    bad_unit = {
        "utc_offset_seconds": 0,
        "hourly_units": {"precipitation_m1": "inch"},
        "hourly": {"time": times, "precipitation_m1": [1.0]},
    }
    with pytest.raises(DataError, match="unit"):
        open_meteo.normalize(bad_unit, "forecast")

    # Negative precipitation
    negative = {
        "utc_offset_seconds": 0,
        "hourly_units": {"precipitation_m1": "mm"},
        "hourly": {"time": times, "precipitation_m1": [-1.0]},
    }
    with pytest.raises(DataError, match="Negative"):
        open_meteo.normalize(negative, "forecast")


def test_area_inputs_with_bias_correction_and_multi_model():
    config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
    roads = read_json(ROOT / "tests/fixtures/area_roads.json")
    mapping = build_area_mapping(config, roads)
    rain_fixture = read_json(ROOT / "tests/fixtures/area_rain.json")
    tide_fixture = ROOT / "tests/fixtures/area_phu_an_observed.csv"

    def fetcher(url, on_attempt=None):
        if on_attempt:
            on_attempt()
        # Return standard area rain response
        raw = deepcopy(rain_fixture["sources"]["rain-west"])
        raw["hourly"]["precipitation"] = [v + 1 for v in raw["hourly"]["rain"]]
        return raw

    # 1. Without bias correction
    inputs_no_bias = area_inputs.prepare_area_inputs(
        mapping, config, at=AT, fetcher=fetcher, request_pause_s=0, phu_an_csv=tide_fixture
    )
    raw_amount = list(inputs_no_bias["rain_sources"].values())[0]["rainfall_mm"]
    assert list(inputs_no_bias["rain_sources"].values())[0]["metadata"]["bias_applied"] is False

    # 2. With bias correction enabled
    config_with_bias = dict(config, rain_bias_correction={"enabled": True, "factors": {"open-meteo": 2.5}})
    inputs_bias = area_inputs.prepare_area_inputs(
        mapping, config_with_bias, at=AT, fetcher=fetcher, request_pause_s=0, phu_an_csv=tide_fixture
    )
    source = list(inputs_bias["rain_sources"].values())[0]
    assert source["rainfall_mm"] == pytest.approx(raw_amount * 2.5, abs=1e-4)
    assert source["metadata"]["bias_applied"] is True
    assert source["metadata"]["bias_factor"] == 2.5
    assert source["metadata"]["raw_rainfall_mm"] == raw_amount

    # 3. With open_meteo_models parameter
    inputs_models = area_inputs.prepare_area_inputs(
        mapping, config, at=AT, fetcher=fetcher, request_pause_s=0, phu_an_csv=tide_fixture,
        open_meteo_models=["ecmwf_ifs", "icon_seamless"]
    )
    assert inputs_models["rain_model"] == "ecmwf_ifs,icon_seamless"
    m = list(inputs_models["rain_sources"].values())[0]["metadata"]
    assert "ecmwf_ifs%2Cicon_seamless" in m["url"]


def test_forecast_inputs_with_bias_correction(tmp_path):
    config = {
        "rain_window_hours": 1,
        "max_tide_gap_hours": 12,
        "phu_an_alert_level_m": 1.4,
        "rain_bias_correction": {"enabled": True, "factors": {"open-meteo": 2.0}},
    }
    mapping = {"zones": [{"zone_id": "demo"}]}
    as_of = "2026-02-20T20:00:00+00:00"
    valid_at = "2026-02-21T00:00:00+00:00"

    response = {
        "utc_offset_seconds": 0, "hourly_units": {"precipitation": "mm"},
        "hourly": {"time": [valid_at[:16]], "precipitation": [4.0]},
    }
    rain_path = tmp_path / "rain-forecast.json"
    atomic_json(rain_path, {
        "provider": "open-meteo", "product": "forecast", "model": "best_match",
        "requested_latitude": 10.8297, "requested_longitude": 106.7226,
        "available_at": as_of, "response_sha256": fingerprint(response), "response": response,
    })

    tide_rows = [
        {"kind": "forecast", "station": "Phu An", "reported_date_local": "2026-02-21",
         "time_utc": "2026-02-20T23:30:00+00:00", "water_level_m": 0.1, "value_status": "available",
         "event_type": "low", "issued_at": as_of, "source_sha256": as_of,
         "source_url": "fixture:tide", "vertical_datum": "assumed_common_datum"},
        {"kind": "forecast", "station": "Phu An", "reported_date_local": "2026-02-21",
         "time_utc": valid_at, "water_level_m": 1.6, "value_status": "available",
         "event_type": "high", "issued_at": as_of, "source_sha256": as_of,
         "source_url": "fixture:tide", "vertical_datum": "assumed_common_datum"},
    ]
    tide_csv = tmp_path / "tide.csv"
    export_csv(tide_csv, tide_rows)

    issued_dt = datetime.fromisoformat(as_of)
    valid_dt = datetime.fromisoformat(valid_at)

    inputs = forecast.prepare_forecast_inputs(
        mapping, config, at=valid_dt, as_of=issued_dt,
        phu_an_csv=tide_csv, rain_paths=[rain_path]
    )
    # Raw 4.0 mm scaled by 2.0 -> 8.0 mm
    source = list(inputs["rain_sources"].values())[0]
    assert source["rainfall_mm"] == 8.0
    assert source["metadata"]["bias_applied"] is True
    assert source["metadata"]["raw_rainfall_mm"] == 4.0

    # Hourly forecast entries also scaled
    for h in inputs["hourly_forecast"]:
        if h["precipitation_window_mm"] is not None:
            assert h["precipitation_window_mm"] == 8.0


def test_convective_burst_scaling():
    burst_cfg = {
        "enabled": True,
        "method": "convective_burst",
        "burst_threshold_mm": 2.0,
        "burst_factor": 5.0,
        "factors": {"open-meteo": 2.0},
    }

    # Below threshold (1.5 mm < 2.0 mm): only base bias applied (1.5 * 2.0 = 3.0)
    corrected_sub, meta_sub = apply_bias_correction(1.5, "open-meteo", burst_cfg)
    assert corrected_sub == 3.0
    assert meta_sub["raw_rainfall_mm"] == 1.5
    assert meta_sub["bias_applied"] is True
    assert meta_sub["burst_applied"] is False
    assert meta_sub["effective_factor"] == 2.0

    # At or above threshold (3.0 mm >= 2.0 mm): base bias * burst factor applied (3.0 * (2.0 * 5.0) = 30.0)
    corrected_burst, meta_burst = apply_bias_correction(3.0, "open-meteo", burst_cfg)
    assert corrected_burst == 30.0
    assert meta_burst["raw_rainfall_mm"] == 3.0
    assert meta_burst["bias_applied"] is True
    assert meta_burst["burst_applied"] is True
    assert meta_burst["effective_factor"] == 10.0
    assert meta_burst["method"] == "convective_burst"


def test_area_inputs_with_gauge_csv(tmp_path):
    config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
    roads = read_json(ROOT / "tests/fixtures/area_roads.json")
    mapping = build_area_mapping(config, roads)
    tide_fixture = ROOT / "tests/fixtures/area_phu_an_observed.csv"

    # Create dummy gauge station CSV
    at_dt = datetime.fromisoformat(AT).astimezone(timezone.utc)
    gauge_csv = tmp_path / "rain_gauge.csv"
    with gauge_csv.open("w", encoding="utf-8") as f:
        f.write("time_utc,precipitation_mm\n")
        f.write(f"{(at_dt - timedelta(hours=1)).isoformat()},10.0\n")
        f.write(f"{at_dt.isoformat()},85.0\n")
        f.write(f"{(at_dt + timedelta(hours=1)).isoformat()},5.0\n")

    # Missing rain_gauge_csv raises ValueError
    with pytest.raises(ValueError, match="rain_gauge_csv"):
        area_inputs.prepare_area_inputs(
            mapping, config, at=AT, rain_source="gauge-csv", phu_an_csv=tide_fixture
        )

    # Valid gauge CSV ingestion
    inputs = area_inputs.prepare_area_inputs(
        mapping, config, at=AT, rain_source="gauge-csv", phu_an_csv=tide_fixture,
        rain_gauge_csv=gauge_csv
    )
    assert inputs["rain_source"] == "gauge-csv"
    assert inputs["rain_model"] == "gauge_station_csv"
    sources = inputs["rain_sources"]
    assert len(sources) == 1
    gauge_src = list(sources.values())[0]
    assert gauge_src["rainfall_mm"] == 85.0
    assert gauge_src["metadata"]["provider"] == "gauge-csv"
    # All zones assigned to the gauge source
    for zone_id, src_key in inputs["zone_rain_sources"].items():
        assert src_key in sources

