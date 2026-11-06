"""Numerical roundtrip and data-provenance checks for the local tide provider."""

import csv
from datetime import datetime, timedelta, timezone
import json

import pytest

from src.flood_predictor import harmonic_tide as tide


START = datetime(2024, 1, 1, tzinfo=timezone.utc)
AVAILABLE = START + timedelta(days=32)


def write_samples(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


@pytest.fixture(scope="module")
def fitted(tmp_path_factory):
    """Synthetic truth uses UTide's astronomical basis, not site constants."""
    np = pytest.importorskip("numpy")
    utide = pytest.importorskip("utide")
    directory = tmp_path_factory.mktemp("harmonic")
    times = [START + timedelta(hours=i) for i in range(24 * 31 + 1)]
    time_array = tide._times(times, np)
    # Solve once only to obtain UTide's standard constituent metadata, then set
    # explicitly synthetic coefficients and generate independent noiseless truth.
    prototype = utide.solve(time_array, np.sin(np.arange(len(times))), lat=10.78,
                            constit=list(tide.CONSTITUENTS), trend=False, nodal=True,
                            phase="Greenwich", method="ols", conf_int="none", verbose=False)
    prototype.A = np.array([0.8, 0.3, 0.2, 0.1])
    prototype.g = np.array([15.0, 50.0, 120.0, 280.0])
    prototype["mean"] = 0.7
    values = utide.reconstruct(time_array, prototype, constit=list(tide.CONSTITUENTS), verbose=False).h
    samples = write_samples(directory / "samples.csv", [
        {"time_utc": t.isoformat(), "water_level_m": value, "station": "synthetic station",
         "vertical_datum": "synthetic datum", "kind": "observed"}
        for t, value in zip(times, values)])
    model_path = directory / "model.json"
    record = tide.fit_model(samples, model_path, station="synthetic station", latitude=10.78,
                            vertical_datum="synthetic datum", source="fixture:synthetic-only",
                            available_at=AVAILABLE)
    return tide.load_model(model_path), record, prototype, samples


def test_numeric_fit_json_roundtrip_and_future_minutes(fitted):
    np = pytest.importorskip("numpy")
    utide = pytest.importorskip("utide")
    model, record, prototype, _ = fitted
    times = [START + timedelta(days=50, minutes=17), START + timedelta(days=364, minutes=59)]
    truth = utide.reconstruct(tide._times(times, np), prototype,
                              constit=list(tide.CONSTITUENTS), verbose=False).h
    assert model.predict(times) == pytest.approx(truth, abs=1e-8)
    assert record["training_rmse_m"] < 1e-8
    assert model.metadata["kind"] == "harmonic_prediction"
    assert model.metadata["vertical_datums"] == ["synthetic datum"]
    assert len(model.source_key) == 64
    # +07:00 is the same UTC instant; no 7-hour phase error.
    instant = times[0].astimezone(timezone(timedelta(hours=7))).isoformat()
    assert model.tide_at(instant)[0] == pytest.approx(truth[0], abs=1e-8)


def test_station_transfer_uses_only_training_references(fitted, tmp_path):
    from src.flood_predictor.calibrate_tide_transfer import calibrate, DATUM
    base = fitted[0]
    times = [START + timedelta(hours=6 * i) for i in range(150)]
    truth = base.predict(times)
    cutoff = datetime.fromisoformat(base.record["training_end"])
    # Deliberately corrupt only holdout levels: these must not move a or b.
    rows = [{"time_utc": t.isoformat(), "water_level_m": 0.3 + 1.2 * h + (5 if t > cutoff else 0),
             "station": "Phu An", "vertical_datum": DATUM, "kind": "observed",
             "value_status": "available", "source_url": "fixture:synthetic-reference"}
            for t, h in zip(times, truth)]
    refs = write_samples(tmp_path / "refs.csv", rows)
    report = calibrate(base.metadata["path"], refs, tmp_path / "result", validation_end=times[-1])
    assert report["a_m"] == pytest.approx(0.3, abs=1e-8)
    assert report["b"] == pytest.approx(1.2, abs=1e-8)
    assert report["holdout"]["rmse_m"] == pytest.approx(5, abs=1e-8)
    corrected = tide.load_model(tmp_path / "result/model.json")
    future = [START + timedelta(days=365)]
    assert corrected.predict(future) == pytest.approx([0.3 + 1.2 * base.predict(future)[0]])
    assert corrected.metadata["source_metadata"]["absolute_datum_verified"] is False
    assert corrected.metadata["validation_status"] == "EXTREMA_HOLDOUT_ONLY"
    assert corrected.tide_at(future[0], as_of=AVAILABLE)[0] is None


def test_forecast_availability_blocks_lookahead(fitted):
    model = fitted[0]
    instant = START + timedelta(days=60)
    value, meta = model.tide_at(instant, as_of=START + timedelta(days=20))
    assert value is None
    assert meta["reason"] == "HARMONIC_TRAINING_AFTER_AS_OF"
    value, meta = model.tide_at(instant, as_of=START + timedelta(days=31, hours=1))
    assert value is None
    assert meta["reason"] == "HARMONIC_MODEL_UNAVAILABLE_AS_OF"
    assert model.tide_at(instant, as_of=AVAILABLE)[0] is not None
    with pytest.raises(ValueError, match="UNAVAILABLE_AS_OF"):
        model.predict([instant], as_of=START + timedelta(days=31, hours=1))


def test_training_cutoff_cannot_precede_last_sample(fitted, tmp_path):
    with pytest.raises(ValueError, match="precede training_end"):
        tide.fit_model(fitted[3], tmp_path / "bad.json", station="synthetic station", latitude=10.78,
                       vertical_datum="synthetic datum", source="fixture", available_at=START)


@pytest.mark.parametrize("mutation,match", [
    (lambda rows: rows.append(dict(rows[0])), "Duplicate"),
    (lambda rows: rows[0].update(water_level_m="nan"), "finite"),
    (lambda rows: rows[0].update(time_utc="2024-01-01T00:00:00"), "timezone"),
    (lambda rows: rows[0].update(station="other station"), "station"),
    (lambda rows: rows[0].update(vertical_datum="other datum"), "datum"),
    (lambda rows: rows[0].update(kind="forecast"), "observed"),
    (lambda rows: rows[0].update(event_type="high"), "extrema"),
])
def test_rejects_bad_station_samples(tmp_path, mutation, match):
    rows = [{"time_utc": (START + timedelta(hours=i)).isoformat(), "water_level_m": 0.4,
             "station": "test", "vertical_datum": "test datum", "kind": "observed", "event_type": ""}
            for i in range(24 * 30 + 1)]
    mutation(rows)
    with pytest.raises(ValueError, match=match):
        tide.read_samples(write_samples(tmp_path / "bad.csv", rows), station="test", vertical_datum="test datum")


def test_rejects_sparse_extrema_and_short_series(tmp_path):
    for step, count, match in ((6, 121, "gap"), (1, 50, "30 days")):
        rows = [{"time_utc": (START + timedelta(hours=i * step)).isoformat(), "water_level_m": 0.4}
                for i in range(count)]
        with pytest.raises(ValueError, match=match):
            tide.read_samples(write_samples(tmp_path / "bad.csv", rows), station="test", vertical_datum="test datum")


@pytest.mark.parametrize("line", ["2024-01-01T00:00:00+00:00,0.4", "2024-01-01T00:00:00+00:00,0.4,test,extra"])
def test_malformed_csv_columns_have_actionable_error(tmp_path, line):
    path = tmp_path / "malformed.csv"
    path.write_text("time_utc,water_level_m,station\n" + line + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="same columns"):
        tide.read_samples(path, station="test", vertical_datum="test datum")


def test_export_end_exclusive_and_annual_hourly(fitted, tmp_path):
    model = fitted[0]
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    path = tmp_path / "year.csv"
    count = tide.export_predictions(model, path, start=start, end=start + timedelta(days=365), step_minutes=60)
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert count == len(rows) == 8760
    assert rows[-1]["time_utc"] == "2025-12-31T23:00:00+00:00"
    assert rows[0]["kind"] == "harmonic_prediction"
    assert rows[0]["vertical_datum"] == "synthetic datum"
    assert "observed" not in rows[0].values()
    with pytest.raises(ValueError, match="step_minutes"):
        tide.export_predictions(model, path, start=start, end=start + timedelta(days=1), step_minutes=0)


def test_long_minute_prediction_keeps_batch_boundaries(fitted):
    np = pytest.importorskip("numpy")
    utide = pytest.importorskip("utide")
    model, _, prototype, _ = fitted
    times = [START + timedelta(days=365, minutes=i) for i in range(10005)]
    predictions = model.predict(times)
    indices = [0, 9999, 10000, 10004]
    truth = utide.reconstruct(tide._times([times[i] for i in indices], np), prototype,
                              constit=list(tide.CONSTITUENTS), verbose=False).h
    assert len(predictions) == len(times)
    assert [predictions[i] for i in indices] == pytest.approx(truth, abs=1e-8)


def test_model_rejects_bad_schema_datum_units_and_indices(fitted, tmp_path):
    record = fitted[1]
    for key, value in (("schema", "other"), ("vertical_datum", "unknown"), ("height_unit", "cm"),
                       ("coefficients", [])):
        bad = {**record, key: value}
        path = tmp_path / "model.json"
        path.write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(ValueError):
            tide.load_model(path)
    bad = json.loads(json.dumps(record))
    bad["coefficients"]["aux"]["lind"][0] = 999999
    model = tide.HarmonicTideModel(bad)
    with pytest.raises(ValueError, match="indices"):
        model.predict([START])


def test_missing_utide_is_actionable(monkeypatch, fitted):
    import sys
    monkeypatch.setitem(sys.modules, "utide", None)
    with pytest.raises(ValueError, match="requirements.txt"):
        fitted[0].predict([START])
