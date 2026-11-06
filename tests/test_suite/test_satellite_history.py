"""History-export contracts: source units, interval boundaries, and tide datum."""

import csv
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.flood_predictor import gee_rain
from src.flood_predictor.history import collect_history


DAY = date(2025, 1, 1)


def satellite_response(latitude, longitude, start, end, *, provider, project, chunk_days):
    spec = gee_rain.DATASETS[provider]
    region = [["id", "longitude", "latitude", "time", spec["band"]]]
    current = start
    while current < end:
        rate = 2 if provider == "gee-gsmap" else 4 if current.minute == 0 else 8
        region.append([current.isoformat(), longitude, latitude, current.timestamp() * 1000, rate])
        current += timedelta(minutes=spec["step_minutes"])
    return {**spec, "provider": provider, "unit": "mm/h", "interval": "starting_at_timestamp",
            "retrieved_at": "2025-02-01T00:00:00+00:00", "region": region}


@pytest.fixture
def model(tmp_path, monkeypatch):
    from src.flood_predictor import harmonic_tide

    path = tmp_path / "model.json"
    path.write_text('{"fixture": true}', encoding="utf-8")
    value = SimpleNamespace(
        metadata={"station": "Phu An", "vertical_datum": "fixture_station_datum",
                  "method": "utide_harmonic", "kind": "harmonic_prediction"},
        source_key="fixture-model-hash", predict=lambda times: [-0.25] * len(times),
    )
    monkeypatch.setattr(harmonic_tide, "load_model", lambda _: value)
    return path


def read_rows(run):
    with (run / "hourly.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


@pytest.mark.parametrize(("provider", "hourly_amount"), [("gee-gsmap", 2), ("gee-imerg", 6)])
def test_satellite_intervals_and_harmonic_datum_are_preserved(tmp_path, model, provider, hourly_amount):
    calls = []

    def fetch(*args, **kwargs):
        calls.append((args, kwargs))
        return satellite_response(*args, **kwargs)

    def unexpected_http(*args, **kwargs):
        pytest.fail("GEE and harmonic tide must not call Open-Meteo")

    run, manifest = collect_history(
        DAY, DAY + timedelta(days=1), 10.81, 106.71, tmp_path / "runs", chunk_days=1,
        rain_source=provider, tide_source="harmonic", tide_model=model, gee_project="fixture-project",
        gee_fetcher=fetch, fetcher=unexpected_http,
    )
    rows = read_rows(run)
    assert manifest["status"] == "complete"
    assert manifest["available_counts"] == {"precipitation_mm": 48, "tide_level_m": 48}
    assert len(calls) == 2
    assert calls[0][0][2] == datetime(2024, 12, 31, 23, tzinfo=timezone.utc)
    assert calls[0][0][3] == calls[1][0][2]
    assert calls[0][1]["project"] == "fixture-project"
    assert all(float(row["precipitation_mm"]) == hourly_amount for row in rows)
    assert float(rows[23]["precipitation_24h_mm"]) == 24 * hourly_amount
    assert rows[0]["precipitation_interval_start_utc"] == "2024-12-31T23:00:00+00:00"
    assert all(row["rain_mm"] == row["sea_level_height_msl_m"] == "" for row in rows)
    assert all(row["tide_level_m"] == "-0.25" for row in rows)
    assert rows[0]["tide_vertical_datum"] == "fixture_station_datum"
    assert rows[0]["tide_status"] == "harmonic_prediction"
    assert "phu_an_level_m" not in rows[0]
    assert (run / "raw/tide_model.json").read_bytes() == model.read_bytes()
    assert manifest["requests"][0]["raw_sha256"]
    assert "Open-Meteo" not in manifest["attribution"]


def test_missing_half_hour_does_not_become_zero_or_full_hour(tmp_path, model):
    def missing(*args, **kwargs):
        raw = satellite_response(*args, **kwargs)
        raw["region"][1][-1] = None
        return raw

    run, manifest = collect_history(
        DAY, DAY, 10.81, 106.71, tmp_path / "runs", rain_source="gee-imerg",
        tide_source="harmonic", tide_model=model, gee_fetcher=missing,
    )
    rows = read_rows(run)
    assert manifest["status"] == "partial"
    assert manifest["available_counts"]["precipitation_mm"] == 23
    assert rows[0]["precipitation_mm"] == ""
    assert rows[0]["rain_status"] == "missing"
    assert rows[1]["precipitation_mm"] == "6.0"
    assert rows[23]["precipitation_24h_mm"] == ""


def test_gee_failure_records_missing_without_legacy_fallback(tmp_path, model):
    def unavailable(*args, **kwargs):
        raise ValueError("Earth Engine credentials are unavailable")

    def legacy(*args, **kwargs):
        pytest.fail("Provider failures must not silently fall back")

    run, manifest = collect_history(
        DAY, DAY, 10.81, 106.71, tmp_path / "runs", rain_source="gee-gsmap",
        tide_source="harmonic", tide_model=model, gee_fetcher=unavailable, fetcher=legacy,
    )
    assert manifest["status"] == "partial"
    assert manifest["request_errors"] == 1
    assert manifest["requests"][0]["error"] == "Earth Engine credentials are unavailable"
    assert all(row["precipitation_mm"] == "" for row in read_rows(run))


def test_invalid_harmonic_output_preserves_rain_but_does_not_export_nan(tmp_path, model, monkeypatch):
    from src.flood_predictor import harmonic_tide

    provider = harmonic_tide.load_model(model)
    monkeypatch.setattr(provider, "predict", lambda times: [float("nan")] * len(times))
    run, manifest = collect_history(
        DAY, DAY, 10.81, 106.71, tmp_path / "runs", rain_source="gee-imerg",
        tide_source="harmonic", tide_model=model, gee_fetcher=satellite_response,
    )
    assert manifest["status"] == "partial"
    assert manifest["available_counts"] == {"precipitation_mm": 24, "tide_level_m": 0}
    assert manifest["request_errors"] == 1
    assert all(row["tide_level_m"] == "" for row in read_rows(run))


@pytest.mark.parametrize("kwargs", [
    {"tide_source": "harmonic"},
    {"tide_source": "phu-an-csv"},
    {"tide_source": "open-meteo", "tide_model": "model.json"},
    {"rain_source": "tomorrow-io"},
])
def test_invalid_sources_fail_before_creating_output(tmp_path, kwargs):
    output = tmp_path / "runs"
    with pytest.raises(ValueError):
        collect_history(DAY, DAY, 10.81, 106.71, output, **kwargs)
    assert not output.exists()


def test_cli_selects_satellite_and_harmonic_defaults(tmp_path, monkeypatch, capsys):
    from src.flood_predictor import __main__ as command

    captured = {}

    def collect(*args, **kwargs):
        captured.update(kwargs)
        return tmp_path, {"status": "complete", "row_count": 24, "available_counts": {}, "requests": []}

    monkeypatch.setattr(command, "collect_history", collect)
    monkeypatch.setattr("sys.argv", ["history", "--start", "2025-01-01", "--end", "2025-01-01",
                                     "--tide-model", "station.json", "--gee-project", "project"])
    assert command.main() == 0
    assert captured["rain_source"] == "gee-gsmap"
    assert captured["tide_source"] == "harmonic"
    assert captured["tide_model"] == "station.json"
    assert captured["gee_project"] == "project"
