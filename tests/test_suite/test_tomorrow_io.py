"""Regression checks for Tomorrow.io units, cutoffs, credentials and area replay."""

import json
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

import pytest

from src.flood_predictor import forecast, tomorrow_io
from src.flood_predictor.area import run_area
from src.flood_predictor.area_config import atomic_json, fingerprint, load_area_config, read_json
from src.flood_predictor.open_meteo import DataError
from src.flood_predictor.phu_an import export_csv
from src.flood_predictor.road_provider import FixtureRoadProvider
from src.flood_predictor.water_depth import HistoricalWaterEstimator

ROOT = Path(__file__).resolve().parents[2]
AT = datetime(2026, 2, 21, tzinfo=timezone.utc)


def response():
    return {"data": {"timelines": [{"timestep": "1h", "intervals": [
        {"startTime": (AT + timedelta(hours=i)).isoformat(),
         "values": {"rainAccumulation": amount, "rainIntensity": 999, "precipitationProbability": 99}}
        for i, amount in enumerate((12, 8, None, 0))
    ]}]}}


def test_accumulation_units_interval_end_and_missing_values():
    rows = tomorrow_io.normalize(response())
    estimator = HistoricalWaterEstimator.from_series(
        {at: row["precipitation_mm"] for at, row in rows.items()}, {})
    assert estimator.rainfall_at(AT, 1) == (12, "hourly_total")
    assert estimator.rainfall_at(AT + timedelta(minutes=30), 1) == (10, "uniform_within_hour")
    assert estimator.rainfall_at(AT + timedelta(hours=1), 2) == (20, "hourly_total")
    assert estimator.rainfall_at(AT + timedelta(hours=2), 1)[0] is None
    assert estimator.rainfall_at(AT + timedelta(hours=3), 1)[0] == 0
    raw = response()
    del raw["data"]["timelines"][0]["intervals"][0]["values"]["rainAccumulation"]
    assert tomorrow_io.normalize(raw)[AT]["precipitation_mm"] is None


@pytest.mark.parametrize("amount", [-1, True, float("nan"), float("inf"), "12"])
def test_invalid_rain_is_rejected(amount):
    raw = response()
    raw["data"]["timelines"][0]["intervals"][0]["values"]["rainAccumulation"] = amount
    with pytest.raises(ValueError):
        tomorrow_io.normalize(raw)


@pytest.mark.parametrize("bad_time", ["2026-02-21T00:00:00", "2026-02-21T00:30:00Z"])
def test_ambiguous_or_nonhourly_timestamps_are_rejected(bad_time):
    raw = response()
    raw["data"]["timelines"][0]["intervals"][0]["startTime"] = bad_time
    with pytest.raises(ValueError):
        tomorrow_io.normalize(raw)


def test_duplicate_times_and_daily_timeline_are_rejected():
    raw = response()
    intervals = raw["data"]["timelines"][0]["intervals"]
    intervals.append(deepcopy(intervals[0]))
    with pytest.raises(ValueError, match="Duplicate"):
        tomorrow_io.normalize(raw)
    raw = response()
    raw["data"]["timelines"][0]["timestep"] = "1d"
    with pytest.raises(ValueError, match="hourly"):
        tomorrow_io.normalize(raw)


def test_transport_authentication_and_rate_limit_retry():
    calls, waits = [], []

    def opener(request, timeout):
        calls.append(request)
        assert parse_qs(urlsplit(request.full_url).query)["apikey"] == ["test-secret"]
        assert request.get_method() == "POST"
        assert json.loads(request.data)["units"] == "metric"
        if len(calls) == 1:
            raise HTTPError(request.full_url, 429, "test-secret", {"Retry-After": "1"}, BytesIO(b"test-secret"))
        return BytesIO(json.dumps(response()).encode())

    assert tomorrow_io.fetch_json({"units": "metric"}, api_key="test-secret", opener=opener,
                                  sleep=waits.append) == response()
    assert len(calls) == 2 and waits == [1]


@pytest.mark.parametrize("failure", ["auth", "network", "json"])
def test_transport_errors_redact_credentials(failure):
    def opener(request, timeout):
        if failure == "auth":
            raise HTTPError(request.full_url, 401, "test-secret", {}, BytesIO(b"test-secret"))
        if failure == "network":
            raise URLError("test-secret")
        return BytesIO(b"test-secret")

    with pytest.raises(DataError) as error:
        tomorrow_io.fetch_json({}, api_key="test-secret", opener=opener, attempts=1)
    assert "test-secret" not in str(error.value)
    assert error.value.__suppress_context__


def test_missing_key_fails_before_network(monkeypatch):
    monkeypatch.delenv("TOMORROW_API_KEY", raising=False)
    with pytest.raises(DataError, match="TOMORROW_API_KEY"):
        tomorrow_io.fetch_json({})


def test_capture_cli_and_area_replay_end_to_end(tmp_path, monkeypatch, capsys):
    def fetcher(params, *, api_key):
        assert params["fields"] == ["rainAccumulation"]
        assert params["units"] == "metric" and params["timesteps"] == ["1h"]
        assert "apikey" not in params
        return response()

    monkeypatch.setattr(tomorrow_io, "fetch_json", fetcher)
    monkeypatch.setattr("sys.argv", ["forecast", "--provider", "tomorrow-io", "--latitude", "10.8297",
                                    "--longitude", "106.7226", "--output", str(tmp_path / "rain")])
    forecast.main()
    capture = Path(capsys.readouterr().out.strip())
    record = read_json(capture)
    assert "apikey" not in capture.read_text(encoding="utf-8")
    cutoff = AT - timedelta(hours=4)
    record["available_at"] = cutoff.isoformat()
    atomic_json(capture, record)
    before, missing = forecast.select_rain([capture], cutoff - timedelta(seconds=1), "tomorrow-io")
    assert before == {} and missing["provider"] == "tomorrow-io"
    assert missing["reason"] == "NO_RAIN_CAPTURE_AS_OF"
    with pytest.raises(ValueError, match="one provider"):
        forecast.select_rain([capture], cutoff, "open-meteo")

    tide_path = tmp_path / "tide.csv"
    export_csv(tide_path, [{
        "kind": "forecast", "station": "Phu An", "reported_date_local": "2026-02-21",
        "time_utc": AT.isoformat(), "water_level_m": 1.6, "value_status": "available",
        "event_type": "high", "issued_at": cutoff.isoformat(), "source_sha256": "fixture",
        "source_url": "fixture:tide", "vertical_datum": "assumed_common_datum",
    }])
    config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
    kwargs = dict(config=config, road_provider=FixtureRoadProvider(ROOT / "tests/fixtures/area_roads.json"),
                  at=AT, output=tmp_path / "area", mode="forecast", run_issued_at=cutoff,
                  phu_an_csv=tide_path, rain_forecasts=[capture], rain_source="tomorrow-io")
    result = run_area(**kwargs)
    snapshot = Path(result["snapshot_path"])
    assert result["manifest"]["rain_source"] == "tomorrow-io"
    assert result["manifest"]["rain_model"] == "tomorrow_timelines"
    assert result["manifest"]["routing_ready"] is False
    edges = {row["edge_id"]: row for row in read_json(snapshot / "edge_depths.json")}
    assert edges["demo-a"]["h_telemetry_m"] == pytest.approx(.412)
    assert edges["demo-missing"]["h_telemetry_m"] is None
    assert "Mưa Tomorrow.io" in (snapshot / "rain-map.svg").read_text(encoding="utf-8")
    inputs = read_json(snapshot / "inputs.json")
    assert inputs["hourly_forecast"][0]["precipitation_window_mm"] == 12
    assert inputs["hourly_forecast"][2]["precipitation_window_mm"] is None
    stale = run_area(**{**kwargs, "config": {**config, "max_rain_capture_age_hours": .5},
                       "run_issued_at": cutoff + timedelta(hours=1)}, edge_id="demo-a")["telemetry"]
    assert stale["h_telemetry_m"] is None
    assert "STALE_RAIN_FORECAST" in stale["reason_codes"]
    with pytest.raises(ValueError, match="requires Open-Meteo"):
        run_area(**{**kwargs, "mode": "historical_reconstruction"})
    record["response"]["data"]["timelines"][0]["intervals"][0]["values"]["rainAccumulation"] = 100
    atomic_json(capture, record)
    with pytest.raises(ValueError, match="checksum"):
        forecast.select_rain([capture], cutoff, "tomorrow-io")
    record["response_sha256"] = fingerprint(record["response"])
    record["rain_unit"] = "inch"
    atomic_json(capture, record)
    with pytest.raises(ValueError, match="in mm"):
        forecast.select_rain([capture], cutoff, "tomorrow-io")
