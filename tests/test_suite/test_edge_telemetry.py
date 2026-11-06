"""End-to-end checks for M5's configured (edge_id, t0) contract."""

from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path

import pytest

from src.flood_predictor.area import main, run_area
from src.flood_predictor.area_config import atomic_json, fingerprint, load_area_config, read_json
from src.flood_predictor.phu_an import export_csv
from src.flood_predictor.snapshot import lookup_edge_depth
from src.flood_predictor.telemetry import EdgeTelemetryEstimator
from src.smartroute.routing.edge_lookup import EdgeLookup


ROOT = Path(__file__).resolve().parents[2]
AT = "2026-02-21T07:00:00+07:00"
AT_UTC = "2026-02-21T00:00:00+00:00"


class CountingRoadProvider:
    def __init__(self):
        self.payload = read_json(ROOT / "tests/fixtures/area_roads.json")
        self.calls = 0

    def load_edges(self, area_id):
        assert area_id == self.payload["area_id"]
        self.calls += 1
        return self.payload


@pytest.fixture
def settings(tmp_path):
    requests = []
    rain = read_json(ROOT / "tests/fixtures/area_rain.json")["sources"]["rain-west"]

    def fetch_rain(url, on_attempt):
        requests.append(url)
        on_attempt()
        return deepcopy(rain)

    return {
        "config": load_area_config(ROOT / "configs/areas/binh_thanh.json"),
        "road_provider": CountingRoadProvider(),
        "output": tmp_path,
        "phu_an_csv": ROOT / "tests/fixtures/area_phu_an_observed.csv",
        "fetcher": fetch_rain,
    }, requests


def test_exact_t0_changes_depth_without_rounding_or_timezone_drift(settings):
    kwargs, requests = settings
    estimator = EdgeTelemetryEstimator(**kwargs)
    at_high_tide = estimator.estimate("demo-a", AT)
    half_hour = estimator.estimate("demo-a", "2026-02-21T07:30:00+07:00")
    equivalent = estimator.estimate("demo-a", datetime.fromisoformat(AT_UTC))

    assert at_high_tide["valid_at"] == AT_UTC
    assert at_high_tide["h_telemetry_m"] == pytest.approx(.320)
    assert half_hour["valid_at"] == "2026-02-21T00:30:00+00:00"
    # Tide falls linearly from 1.5 m at 00:00 to -0.8 m at 06:00.
    # The 23:30-00:30 rain window has half of 20 mm and half of 10 mm.
    assert half_hour["tidal_depth_m"] == pytest.approx(1.5 - 2.3 / 12 - 1.2)
    assert half_hour["rain_ponding_m"] == pytest.approx(.015)
    assert half_hour["h_telemetry_m"] == pytest.approx(1.5 - 2.3 / 12 - 1.2 + .015)
    assert equivalent["h_telemetry_m"] == at_high_tide["h_telemetry_m"]
    assert equivalent["valid_at"] == at_high_tide["valid_at"]
    assert at_high_tide["graph_version"] == estimator.graph_version == "synthetic-roads-v1"
    assert at_high_tide["model_status"] == "UNCALIBRATED"
    assert requests
    assert not (kwargs["output"] / kwargs["config"]["area_id"] / "snapshots").exists()


def test_estimator_freezes_road_payload_and_configuration_once(settings):
    kwargs, _ = settings
    estimator = EdgeTelemetryEstimator(**kwargs)
    kwargs["road_provider"].payload["edges"][0]["road_elevation_m"] = 100
    kwargs["config"]["defaults"]["drainage_capacity_mm_h"] = 100

    assert estimator.h_telemetry("demo-a", AT) == pytest.approx(.320)
    assert estimator.h_telemetry("demo-a", AT_UTC) == pytest.approx(.320)
    assert kwargs["road_provider"].calls == 1


def test_coordinate_match_feeds_the_same_graph_edge_into_m5(settings):
    kwargs, _ = settings
    payload = kwargs["road_provider"].payload
    lookup = EdgeLookup.from_road_input(payload)
    road = next(edge for edge in payload["edges"] if edge["edge_id"] == "demo-a")
    longitude, latitude = road["geometry"]["coordinates"][0]
    match = lookup.nearest(latitude, longitude)
    estimator = EdgeTelemetryEstimator(**kwargs)

    row = estimator.estimate(match.edge_id, AT)
    assert match.edge_id == row["edge_id"] == "demo-a"
    assert match.graph_version == estimator.graph_version == row["graph_version"]
    assert row["valid_at"] == AT_UTC
    assert row["h_telemetry_m"] == pytest.approx(.320)


def test_missing_data_is_distinct_from_a_calculated_dry_edge(settings):
    kwargs, _ = settings
    estimator = EdgeTelemetryEstimator(**kwargs)

    missing = estimator.estimate("demo-missing", AT)
    assert missing["h_telemetry_m"] is None
    assert "MISSING_ROAD_ELEVATION_M" in missing["reason_codes"]
    assert estimator.h_telemetry("demo-missing", AT) is None
    # demo-d is disconnected from tide; rain before 23:00 is explicitly zero.
    dry = estimator.estimate("demo-d", "2026-02-20T23:00:00+00:00")
    assert dry["h_telemetry_m"] == 0.0
    assert dry["data_status"] == "AVAILABLE"
    assert estimator.h_telemetry("demo-d", "2026-02-20T23:00:00+00:00") == 0.0


@pytest.mark.parametrize("t0", ["2026-02-21T07:00:00", datetime(2026, 2, 21, 7), "bad-time", 0])
def test_invalid_timestamp_fails_before_weather(settings, t0):
    kwargs, requests = settings
    estimator = EdgeTelemetryEstimator(**kwargs)
    with pytest.raises(ValueError):
        estimator.estimate("demo-a", t0)
    assert requests == []


def test_unknown_edge_fails_before_weather(settings):
    kwargs, requests = settings
    estimator = EdgeTelemetryEstimator(**kwargs)
    with pytest.raises(KeyError, match="edge_id"):
        estimator.estimate("unknown-edge", AT)
    assert requests == []


def test_configured_forecast_cutoff_and_horizon_are_preserved(settings, tmp_path):
    kwargs, requests = settings
    as_of = "2026-02-20T20:00:00+00:00"
    response = {
        "utc_offset_seconds": 0, "hourly_units": {"precipitation": "mm"},
        "hourly": {"time": ["2026-02-21T00:00"], "precipitation": [12]},
    }
    rain_path = tmp_path / "forecast.json"
    atomic_json(rain_path, {
        "provider": "open-meteo", "product": "forecast", "model": "best_match",
        "requested_latitude": 10.8297, "requested_longitude": 106.7226,
        "available_at": as_of, "response_sha256": fingerprint(response), "response": response,
    })
    tide_path = tmp_path / "forecast_tide.csv"
    export_csv(tide_path, [
        {
            "kind": "forecast", "station": "Phu An", "reported_date_local": "2026-02-21",
            "time_utc": timestamp, "water_level_m": level, "value_status": "available",
            "event_type": kind, "issued_at": as_of, "source_sha256": "fixture-forecast",
            "source_url": "fixture:tide", "vertical_datum": "assumed_common_datum",
        }
        for kind, timestamp, level in (
            ("low", "2026-02-20T23:30:00+00:00", .1),
            ("high", AT_UTC, 1.6),
        )
    ])
    estimator = EdgeTelemetryEstimator(**{
        **kwargs, "phu_an_csv": tide_path, "mode": "forecast",
        "run_issued_at": as_of, "rain_forecasts": [rain_path],
    })

    result = estimator.estimate("demo-a", AT)
    assert result["as_of"] == as_of
    assert result["valid_at"] == AT_UTC
    assert result["h_telemetry_m"] == pytest.approx(.412)
    assert result["forecast_policy"]["lead_hours"] == 4
    beyond = estimator.estimate("demo-a", "2026-02-21T02:30:00+00:00")
    assert beyond["h_telemetry_m"] is None
    assert "FORECAST_HORIZON_EXCEEDED" in beyond["reason_codes"]
    assert requests == []


def test_snapshot_lookup_and_cli_require_the_requested_t0(settings, monkeypatch, capsys):
    kwargs, _ = settings
    snapshot_path = run_area(**kwargs, at=AT)["snapshot_path"]

    row = lookup_edge_depth(snapshot_path, "demo-a", t0=AT)
    assert row["valid_at"] == AT_UTC
    assert lookup_edge_depth(snapshot_path, "demo-a")["h_telemetry_m"] == row["h_telemetry_m"]
    with pytest.raises(ValueError):
        lookup_edge_depth(snapshot_path, "demo-a", t0="2026-02-21T00:30:00+00:00")

    monkeypatch.setattr("sys.argv", ["area", "--snapshot", snapshot_path, "--edge-id", "demo-a", "--t0", AT])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["valid_at"] == AT_UTC
    monkeypatch.setattr("sys.argv", ["area", "--snapshot", snapshot_path, "--edge-id", "demo-missing",
                                   "--t0", AT])
    assert main() == 2
    assert json.loads(capsys.readouterr().out)["h_telemetry_m"] is None
    monkeypatch.setattr("sys.argv", ["area", "--snapshot", snapshot_path, "--edge-id", "demo-a",
                                   "--t0", "2026-02-21T00:30:00+00:00"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
