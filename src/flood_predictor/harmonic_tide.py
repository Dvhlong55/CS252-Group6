"""Local UTide astronomical predictions fitted to continuous station observations.

This model is not measured river level and does not predict storm surge, river
discharge, or changes in datum. No station constants or observations are invented.
"""

import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import math
from pathlib import Path

from .area_config import atomic_json
from .water_depth import _number, _utc

SCHEMA = "utide-harmonic-v1"
CONSTITUENTS = ("M2", "S2", "K1", "O1")
MIN_TRAINING_DAYS = 30
MAX_SAMPLE_GAP_HOURS = 3
LIMITATIONS = ["astronomical_tide_only", "no_storm_surge_or_river_discharge",
               "station_specific", "requires_independent_validation"]
_OPTIONS = {"twodim": False, "notrend": True, "nodsatlint": False,
            "nodsatnone": False, "gwchlint": False, "gwchnone": False,
            "nodiagn": True, "prefilt": None}


def _dependencies():
    try:
        import numpy as np
        import utide
    except ImportError as exc:
        raise ValueError("Harmonic tides require UTide; install requirements.txt") from exc
    return np, utide


def _text(name, value):
    if not isinstance(value, str) or not value.strip() or value.strip().lower() in {"unknown", "unspecified"}:
        raise ValueError(f"{name} must be supplied explicitly")
    return value.strip()


def _times(values, np):
    # UTide interprets datetime64 as UTC. Remove timezone only AFTER UTC conversion.
    return np.array([_utc(value).replace(tzinfo=None) for value in values], dtype="datetime64[us]")


def read_samples(path, *, station, vertical_datum):
    """Validate continuous observations; sparse high/low bulletins are not samples."""
    payload = Path(path).read_bytes()
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
    if not {"time_utc", "water_level_m"}.issubset(reader.fieldnames or []):
        raise ValueError("Station samples need time_utc and water_level_m columns")
    samples = {}
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError("Station CSV rows must have the same columns as the header")
        if any(row.get(key, "").strip() for key in ("event_type", "extremum", "high_low")):
            raise ValueError("High/low extrema are not continuous station observations")
        if row.get("kind", "observed").strip().lower() != "observed":
            raise ValueError("Fit requires observed station samples, not forecasts")
        for key, expected in (("station", station), ("vertical_datum", vertical_datum)):
            if row.get(key, "").strip() and row[key].strip() != expected:
                raise ValueError(f"Mixed or mismatched {key} in station samples")
        instant = _utc(row["time_utc"])
        if instant in samples:
            raise ValueError("Duplicate station sample timestamp")
        level = float(row["water_level_m"])
        _number("water_level_m", level)
        samples[instant] = level
    times = sorted(samples)
    if len(times) < 2 or times[-1] - times[0] < timedelta(days=MIN_TRAINING_DAYS):
        raise ValueError(f"Fit requires at least {MIN_TRAINING_DAYS} days of continuous observations")
    if any(right - left > timedelta(hours=MAX_SAMPLE_GAP_HOURS) for left, right in zip(times, times[1:])):
        raise ValueError(f"Station samples have a gap exceeding {MAX_SAMPLE_GAP_HOURS} hours")
    return times, [samples[t] for t in times], hashlib.sha256(payload).hexdigest()


def _pack_coefficients(coef):
    """Store only JSON data required for scalar reconstruction; never use pickle."""
    return {"name": [str(v) for v in coef["name"]],
            "A": [float(v) for v in coef["A"]], "g": [float(v) for v in coef["g"]],
            "mean": float(coef["mean"]),
            "aux": {"reftime": float(coef["aux"]["reftime"]),
                    "frq": [float(v) for v in coef["aux"]["frq"]],
                    "lind": [int(v) for v in coef["aux"]["lind"]],
                    "lat": float(coef["aux"]["lat"]), "opt": dict(_OPTIONS)}}


def fit_model(samples_csv, output_path, *, station, latitude, vertical_datum,
              source, available_at=None):
    """Fit four constituents with nodal corrections and no extrapolated trend.

    available_at is the declared time the calibrated model became available, not
    its last sample time. Use the actual release time for honest forecast replay.
    """
    station, vertical_datum = _text("station", station), _text("vertical_datum", vertical_datum)
    source = _text("source", source)
    _number("latitude", latitude)
    if not -90 <= latitude <= 90 or latitude == 0:
        raise ValueError("latitude must be nonzero and within [-90, 90]")
    times, heights, sample_hash = read_samples(samples_csv, station=station, vertical_datum=vertical_datum)
    created = datetime.now(timezone.utc)
    available = _utc(available_at) if available_at is not None else created
    if available < times[-1]:
        raise ValueError("Model available_at cannot precede training_end")
    if times[-1] > created or available > created:
        raise ValueError("Observations and model available_at cannot be in the future")
    np, utide = _dependencies()
    coef = utide.solve(_times(times, np), np.asarray(heights), lat=latitude,
                       constit=list(CONSTITUENTS), method="ols", trend=False,
                       nodal=True, phase="Greenwich", conf_int="none", verbose=False)
    reconstructed = utide.reconstruct(_times(times, np), coef, constit=list(CONSTITUENTS), verbose=False).h
    rmse = float(np.sqrt(np.mean((reconstructed - heights) ** 2)))
    record = {"schema": SCHEMA, "provider": "utide", "station": station,
              "latitude": float(latitude), "vertical_datum": vertical_datum,
              "source": source, "available_at": available.isoformat(),
              "created_at": created.isoformat(), "training_start": times[0].isoformat(),
              "training_end": times[-1].isoformat(), "sample_count": len(times),
              "sample_sha256": sample_hash, "utide_version": utide.__version__,
              "constituents": list(CONSTITUENTS), "phase_convention": "Greenwich",
              "height_unit": "m", "trend": False, "nodal_corrections": True,
              "training_rmse_m": rmse, "validation_status": "NOT_INDEPENDENTLY_VALIDATED",
              "limitations": LIMITATIONS, "coefficients": _pack_coefficients(coef)}
    _validate_model(record)
    atomic_json(output_path, record)
    return record


def _validate_model(record):
    if not isinstance(record, dict) or record.get("schema") != SCHEMA or record.get("provider") != "utide":
        raise ValueError("Unsupported harmonic model; use harmonic_tide fit to generate JSON")
    for key in ("station", "vertical_datum", "source", "utide_version"):
        _text(key, record.get(key))
    if (record.get("height_unit") != "m" or record.get("phase_convention") != "Greenwich"
            or record.get("trend") is not False or record.get("nodal_corrections") is not True):
        raise ValueError("Unsupported harmonic units, phase convention, trend, or nodal corrections")
    start, end, available = (_utc(record[key]) for key in ("training_start", "training_end", "available_at"))
    if end - start < timedelta(days=MIN_TRAINING_DAYS) or available < end:
        raise ValueError("Invalid harmonic training range or availability")
    transfer = record.get("station_transfer")
    if transfer is not None:
        if (not isinstance(transfer, dict)
                or transfer.get("schema") != "phu-an-extrema-transfer-v1"
                or transfer.get("target_station") != record["station"]
                or transfer.get("target_vertical_datum") != record["vertical_datum"]
                or transfer.get("lag_minutes") != 0
                or transfer.get("absolute_egm2008_verified") is not False):
            raise ValueError("Invalid empirical station transfer")
        _number("transfer intercept", transfer.get("a_m"))
        _number("transfer scale", transfer.get("b"), minimum=0)
        if transfer["b"] == 0 or _utc(transfer["calibration_end"]) > end:
            raise ValueError("Invalid transfer scale or training cutoff")
    _number("latitude", record.get("latitude"))
    if not -90 <= record["latitude"] <= 90 or record["latitude"] == 0:
        raise ValueError("Invalid harmonic latitude")
    if set(record.get("constituents", [])) != set(CONSTITUENTS):
        raise ValueError("Expected M2, S2, K1, O1 constituents")
    coef = record.get("coefficients", {})
    if not isinstance(coef, dict):
        raise ValueError("Harmonic coefficients must be an object")
    if set(coef.get("name", [])) != set(CONSTITUENTS) or len(coef.get("name", [])) != 4:
        raise ValueError("Invalid harmonic constituent names")
    _number("mean", coef.get("mean"))
    aux = coef.get("aux", {})
    if not isinstance(aux, dict):
        raise ValueError("Harmonic coefficient metadata must be an object")
    if aux.get("opt") != _OPTIONS or aux.get("lat") != record["latitude"]:
        raise ValueError("Invalid harmonic reconstruction options")
    _number("reference time", aux.get("reftime"))
    for key, values in (("A", coef.get("A")), ("g", coef.get("g")), ("frq", aux.get("frq"))):
        if not isinstance(values, list) or len(values) != 4:
            raise ValueError(f"Invalid harmonic {key}")
        for value in values:
            _number(key, value, minimum=0 if key in {"A", "frq"} else None)
    indices = aux.get("lind")
    if (not isinstance(indices, list) or len(indices) != 4
            or any(isinstance(i, bool) or not isinstance(i, int) or i < 0 for i in indices)):
        raise ValueError("Invalid harmonic constituent indices")


class HarmonicTideModel:
    def __init__(self, record, *, path=None, sha256=None):
        _validate_model(record)
        self.record = record
        self.source_key = sha256 or hashlib.sha256(json.dumps(record, sort_keys=True, allow_nan=False).encode()).hexdigest()
        self.metadata = {key: record[key] for key in ("station", "latitude", "vertical_datum", "available_at",
                                                     "training_start", "training_end", "utide_version")}
        self.metadata.update(provider="utide", kind="harmonic_prediction", method="utide_harmonic",
                             vertical_datums=[record["vertical_datum"]], input_source_urls=[record["source"]],
                             sha256=self.source_key, path=str(path) if path else None,
                             limitations=list(LIMITATIONS), validation_status="NOT_INDEPENDENTLY_VALIDATED")
        if "source_metadata" in record:
            self.metadata["source_metadata"] = record["source_metadata"]
        if "station_transfer" in record:
            self.metadata["station_transfer"] = record["station_transfer"]
            self.metadata["validation_status"] = "EXTREMA_HOLDOUT_ONLY"
            self.metadata["method"] = "utide_harmonic_affine_station_transfer"
            self.metadata["input_source_urls"] += record["station_transfer"]["source_urls"]
        self.metadata["limitations"] = sorted(set(LIMITATIONS) | set(record.get("limitations", [])))
        self._coefficients = None

    def _unavailable_reason(self, as_of):
        if as_of is not None:
            cutoff = _utc(as_of)
            if _utc(self.record["training_end"]) > cutoff:
                return "HARMONIC_TRAINING_AFTER_AS_OF"
            if _utc(self.record["available_at"]) > cutoff:
                return "HARMONIC_MODEL_UNAVAILABLE_AS_OF"
        return None

    def predict(self, times, *, as_of=None):
        """Return metres in the station's datum, with no network requests."""
        reason = self._unavailable_reason(as_of)
        if reason:
            raise ValueError(reason)
        np, utide = _dependencies()
        times = list(times)
        if not times:
            return []
        if self._coefficients is None:
            # Restore numerical arrays only, with no executable deserialization.
            coef = json.loads(json.dumps(self.record["coefficients"]))
            for key in ("A", "g"):
                coef[key] = np.asarray(coef[key], dtype=float)
            coef["name"] = np.asarray(coef["name"])
            coef["aux"]["frq"] = np.asarray(coef["aux"]["frq"], dtype=float)
            coef["aux"]["lind"] = np.asarray(coef["aux"]["lind"], dtype=int)
            # Reject modified/foreign constituent indices before UTide indexes tables.
            from utide._ut_constants import ut_constants
            for name, index in zip(coef["name"], coef["aux"]["lind"]):
                if index >= len(ut_constants.const.name) or ut_constants.const.name[index] != name:
                    raise ValueError("Harmonic constituent indices do not match installed UTide")
            self._coefficients = coef
        # A year at minute resolution is computed in batches to bound memory.
        values = []
        for offset in range(0, len(times), 10000):
            output = utide.reconstruct(_times(times[offset:offset + 10000], np), self._coefficients,
                                      constit=list(CONSTITUENTS), verbose=False).h
            if not np.isfinite(output).all():
                raise ValueError("UTide produced nonfinite water levels")
            values.extend(float(value) for value in output)
        return values

    def tide_at(self, at, *, as_of=None):
        at = _utc(at)
        metadata = {**self.metadata, "time_utc": at.isoformat()}
        reason = self._unavailable_reason(as_of)
        if reason:
            return None, {**metadata, "reason": reason}
        return self.predict([at], as_of=as_of)[0], metadata


def load_model(path):
    path = Path(path).resolve()
    payload = path.read_bytes()
    try:
        record = json.loads(payload.decode("utf-8-sig"))
        return HarmonicTideModel(record, path=path, sha256=hashlib.sha256(payload).hexdigest())
    except (KeyError, TypeError) as exc:
        raise ValueError("Malformed harmonic model JSON") from exc


def export_predictions(model, path, *, start, end, step_minutes=60, as_of=None):
    start, end = _utc(start), _utc(end)
    if (isinstance(step_minutes, bool) or not isinstance(step_minutes, int)
            or step_minutes <= 0 or end <= start):
        raise ValueError("Export needs end > start and a positive integer step_minutes")
    count = math.ceil((end - start).total_seconds() / (step_minutes * 60))
    if count > 600000:
        raise ValueError("Export is limited to 600000 samples; split longer ranges")
    times = [start + timedelta(minutes=step_minutes * i) for i in range(count)]
    levels = model.predict(times, as_of=as_of)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["time_utc", "tide_level_m", "station", "vertical_datum",
                                                   "kind", "method", "model_sha256"])
        writer.writeheader()
        for instant, level in zip(times, levels):
            writer.writerow({"time_utc": instant.isoformat(), "tide_level_m": level,
                             "station": model.metadata["station"], "vertical_datum": model.metadata["vertical_datum"],
                             "kind": "harmonic_prediction", "method": model.metadata["method"], "model_sha256": model.source_key})
    return len(times)


def main():
    parser = argparse.ArgumentParser(description="Fit and export local astronomical tide predictions with UTide")
    commands = parser.add_subparsers(dest="command", required=True)
    fit = commands.add_parser("fit", help="Fit continuous observed station water levels")
    fit.add_argument("--samples", required=True)
    fit.add_argument("--output", required=True)
    fit.add_argument("--station", required=True)
    fit.add_argument("--latitude", type=float, required=True)
    fit.add_argument("--vertical-datum", required=True)
    fit.add_argument("--source", required=True)
    fit.add_argument("--available-at")
    export = commands.add_parser("export", help="Export predictions; --end is exclusive")
    export.add_argument("--model", required=True)
    export.add_argument("--start", required=True)
    export.add_argument("--end", required=True)
    export.add_argument("--step-minutes", type=int, default=60)
    export.add_argument("--output", required=True)
    export.add_argument("--as-of")
    args = parser.parse_args()
    try:
        if args.command == "fit":
            record = fit_model(args.samples, args.output, station=args.station, latitude=args.latitude,
                               vertical_datum=args.vertical_datum, source=args.source, available_at=args.available_at)
            print(json.dumps({"model": str(Path(args.output).resolve()), "station": record["station"],
                              "sample_count": record["sample_count"], "training_rmse_m": record["training_rmse_m"],
                              "validation_status": record["validation_status"]}, ensure_ascii=False))
        else:
            count = export_predictions(load_model(args.model), args.output, start=args.start, end=args.end,
                                       step_minutes=args.step_minutes, as_of=args.as_of)
            print(json.dumps({"output": str(Path(args.output).resolve()), "prediction_count": count}))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
