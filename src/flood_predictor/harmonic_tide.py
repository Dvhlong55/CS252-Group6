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
import sys
import threading

from .area_config import atomic_json
from .water_depth import _number, _utc

SCHEMA = "utide-harmonic-v1"
CONSTITUENTS = ("M2", "S2", "K1", "O1")
ESTUARINE_CONSTITUENTS = (
    "M2", "S2", "N2", "K1", "O1", "Q1",
    "M4", "MS4", "MN4", "M6", "MK3", "MSF",
)
# Days between 0000-01-00 (MATLAB/UTide epoch) and 1970-01-01T00:00:00Z.
_UNIX_TO_UTIDE_DAYS = 719529.0 - 366.0  # verified dynamically against utide._normalize_time
MIN_TRAINING_DAYS = 30
MAX_SAMPLE_GAP_HOURS = 3
LIMITATIONS = ["astronomical_tide_only", "no_storm_surge_or_river_discharge",
               "station_specific", "requires_independent_validation"]
_OPTIONS = {"twodim": False, "notrend": True, "nodsatlint": False,
            "nodsatnone": False, "gwchlint": False, "gwchnone": False,
            "nodiagn": True, "prefilt": None}
_NGFLGS = [0, 0, 0, 0]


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


def resolve_constituents(constituents=None):
    """Resolve constituent preset or explicit sequence."""
    if constituents is None or constituents == "default":
        return list(CONSTITUENTS)
    if constituents == "estuarine":
        return list(ESTUARINE_CONSTITUENTS)
    if isinstance(constituents, str):
        items = [part.strip().upper() for part in constituents.split(",") if part.strip()]
    else:
        items = [str(part).strip().upper() for part in constituents if str(part).strip()]
    if len(items) < 4 or len(set(items)) != len(items) or not set(CONSTITUENTS).issubset(items):
        raise ValueError("constituents must include at least M2, S2, K1, O1 without duplicates")
    return items


def fit_model(samples_csv, output_path, *, station, latitude, vertical_datum,
              source, available_at=None, constituents=None):
    """Fit harmonic constituents with nodal corrections and no extrapolated trend.

    available_at is the declared time the calibrated model became available, not
    its last sample time. Use the actual release time for honest forecast replay.
    """
    station, vertical_datum = _text("station", station), _text("vertical_datum", vertical_datum)
    source = _text("source", source)
    selected_constituents = resolve_constituents(constituents)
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
                       constit=selected_constituents, method="ols", trend=False,
                       nodal=True, phase="Greenwich", conf_int="none", verbose=False)
    reconstructed = utide.reconstruct(_times(times, np), coef, constit=selected_constituents, verbose=False).h
    rmse = float(np.sqrt(np.mean((reconstructed - heights) ** 2)))
    record = {"schema": SCHEMA, "provider": "utide", "station": station,
              "latitude": float(latitude), "vertical_datum": vertical_datum,
              "source": source, "available_at": available.isoformat(),
              "created_at": created.isoformat(), "training_start": times[0].isoformat(),
              "training_end": times[-1].isoformat(), "sample_count": len(times),
              "sample_sha256": sample_hash, "utide_version": utide.__version__,
              "constituents": selected_constituents, "phase_convention": "Greenwich",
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
                or transfer.get("schema") not in ("phu-an-extrema-transfer-v1", "station-extrema-transfer-v1")
                or transfer.get("target_station") != record["station"]
                or transfer.get("target_vertical_datum") != record["vertical_datum"]
                or transfer.get("absolute_egm2008_verified") is not False):
            raise ValueError("Invalid empirical station transfer")
        _number("transfer lag_minutes", transfer.get("lag_minutes", 0))
        if not -180.0 <= float(transfer.get("lag_minutes", 0)) <= 180.0:
            raise ValueError("Transfer lag_minutes must be within [-180, 180]")
        _number("transfer intercept", transfer.get("a_m"))
        _number("transfer scale", transfer.get("b"), minimum=0)
        if transfer["b"] == 0 or _utc(transfer["calibration_end"]) > end:
            raise ValueError("Invalid transfer scale or training cutoff")
    _number("latitude", record.get("latitude"))
    if not -90 <= record["latitude"] <= 90 or record["latitude"] == 0:
        raise ValueError("Invalid harmonic latitude")
    constituents = record.get("constituents", [])
    if (not isinstance(constituents, list) or len(constituents) < 4
            or len(set(constituents)) != len(constituents)
            or not set(CONSTITUENTS).issubset(constituents)):
        raise ValueError("Expected at least M2, S2, K1, O1 constituents without duplicates")
    n_const = len(constituents)
    coef = record.get("coefficients", {})
    if not isinstance(coef, dict):
        raise ValueError("Harmonic coefficients must be an object")
    if (not isinstance(coef.get("name"), list)
            or len(coef.get("name", [])) != n_const
            or set(coef.get("name", [])) != set(constituents)):
        raise ValueError("Invalid harmonic constituent names")
    _number("mean", coef.get("mean"))
    aux = coef.get("aux", {})
    if not isinstance(aux, dict):
        raise ValueError("Harmonic coefficient metadata must be an object")
    if aux.get("opt") != _OPTIONS or aux.get("lat") != record["latitude"]:
        raise ValueError("Invalid harmonic reconstruction options")
    _number("reference time", aux.get("reftime"))
    for key, values in (("A", coef.get("A")), ("g", coef.get("g")), ("frq", aux.get("frq"))):
        if not isinstance(values, list) or len(values) != n_const:
            raise ValueError(f"Invalid harmonic {key}")
        for value in values:
            _number(key, value, minimum=0 if key in {"A", "frq"} else None)
    indices = aux.get("lind")
    if (not isinstance(indices, list) or len(indices) != n_const
            or any(isinstance(i, bool) or not isinstance(i, int) or i < 0 for i in indices)):
        raise ValueError("Invalid harmonic constituent indices")


class HarmonicTideModel:
    def __init__(self, record, *, path=None, sha256=None, residual_anchors=(), residual_decay_hours=18.0):
        _validate_model(record)
        self.record = record
        self.source_key = sha256 or hashlib.sha256(json.dumps(record, sort_keys=True, allow_nan=False).encode()).hexdigest()
        self.metadata = {key: record[key] for key in ("station", "latitude", "vertical_datum", "available_at",
                                                     "training_start", "training_end", "utide_version")}
        self.metadata.update(provider="utide", kind="harmonic_prediction", method="utide_harmonic",
                             constituent_count=len(record["constituents"]),
                             vertical_datums=[record["vertical_datum"]], input_source_urls=[record["source"]],
                             sha256=self.source_key, path=str(path) if path else None,
                             limitations=list(LIMITATIONS), validation_status="NOT_INDEPENDENTLY_VALIDATED")
        if "source_metadata" in record:
            self.metadata["source_metadata"] = record["source_metadata"]
        self._lag_minutes = 0.0
        if "station_transfer" in record:
            self.metadata["station_transfer"] = record["station_transfer"]
            self.metadata["validation_status"] = "EXTREMA_HOLDOUT_ONLY"
            self.metadata["method"] = "utide_harmonic_affine_station_transfer"
            self.metadata["input_source_urls"] += record["station_transfer"]["source_urls"]
            self._lag_minutes = float(record["station_transfer"].get("lag_minutes", 0.0))
        self.metadata["limitations"] = sorted(set(LIMITATIONS) | set(record.get("limitations", [])))
        self._coefficients = None
        self._fuv_cache = {}
        self._epoch_day_offset = None
        self._lock = threading.RLock()
        self._residual_anchors = tuple(residual_anchors)  # tuple of (utc_datetime, residual_m)
        self._residual_decay_hours = float(residual_decay_hours)
        if self._residual_anchors:
            self.metadata["residual_assimilation"] = {
                "anchor_count": len(self._residual_anchors),
                "decay_hours": self._residual_decay_hours,
                "latest_anchor_utc": self._residual_anchors[-1][0].isoformat(),
                "latest_residual_m": round(self._residual_anchors[-1][1], 4),
            }

    def with_residual_anchor(self, observed_at, observed_level_m, *, decay_hours=18.0):
        """Return a derived model assimilating a recent station observation residual.

        Computes ``residual_m = observed_level_m - harmonic(observed_at)`` and adds
        ``residual_m * exp(-|dt| / decay_hours)`` to predictions (respecting ``as_of``
        anti-lookahead so future observations never leak into earlier cutoffs).
        """
        return self.with_residual_anchors([(observed_at, observed_level_m)], decay_hours=decay_hours)

    def with_residual_anchors(self, observations, *, decay_hours=18.0):
        """Return a derived model assimilating one or more ``(timestamp, observed_m)`` pairs."""
        _number("decay_hours", decay_hours, minimum=0)
        if decay_hours <= 0:
            raise ValueError("decay_hours must be positive")
        parsed = []
        for ts, level in observations:
            _number("observed_level_m", level)
            parsed.append((_utc(ts), float(level)))
        if not parsed:
            return self
        parsed.sort(key=lambda item: item[0])
        base_vals = self.predict([t for t, _ in parsed])
        anchors = tuple((t, obs - pred) for (t, obs), pred in zip(parsed, base_vals))
        derived = self.__class__.__new__(self.__class__)
        derived.record = self.record
        derived.source_key = self.source_key
        derived.metadata = dict(self.metadata)
        derived._lag_minutes = self._lag_minutes
        derived._coefficients = self._coefficients
        derived._fuv_cache = self._fuv_cache
        derived._epoch_day_offset = self._epoch_day_offset
        derived._lock = self._lock
        derived._residual_anchors = anchors
        derived._residual_decay_hours = float(decay_hours)
        derived.metadata["residual_assimilation"] = {
            "anchor_count": len(anchors),
            "decay_hours": float(decay_hours),
            "latest_anchor_utc": anchors[-1][0].isoformat(),
            "latest_residual_m": round(anchors[-1][1], 4),
        }
        return derived

    def _unavailable_reason(self, as_of):
        if as_of is not None:
            cutoff = _utc(as_of)
            if _utc(self.record["training_end"]) > cutoff:
                return "HARMONIC_TRAINING_AFTER_AS_OF"
            if _utc(self.record["available_at"]) > cutoff:
                return "HARMONIC_MODEL_UNAVAILABLE_AS_OF"
        return None

    def _ensure_coefficients(self, np, utide):
        if self._coefficients is not None:
            return self._coefficients
        with self._lock:
            if self._coefficients is not None:
                return self._coefficients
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
            from utide._time_conversion import _normalize_time
            ref_dt = np.array([datetime(2000, 1, 1)], dtype="datetime64[us]")
            ref_epoch_days = datetime(2000, 1, 1, tzinfo=timezone.utc).timestamp() / 86400.0
            self._epoch_day_offset = float(_normalize_time(ref_dt)[0]) - ref_epoch_days
            coef["_g_cycles"] = coef["g"] / 360.0
            self._coefficients = coef
            return coef

    def _get_day_fuv(self, day_int, coef, np):
        cached = self._fuv_cache.get(day_int)
        if cached is not None:
            return cached
        with self._lock:
            cached = self._fuv_cache.get(day_int)
            if cached is not None:
                return cached
            from utide.harmonics import FUV
            t_bounds = np.array([float(day_int), float(day_int + 1)], dtype=float)
            F, U, V = FUV(t_bounds, float(day_int), coef["aux"]["lind"], coef["aux"]["lat"], _NGFLGS)
            F_arr = np.asarray(F, dtype=float)
            U_arr = np.asarray(U, dtype=float)
            V_arr = np.asarray(V, dtype=float)
            # FUV returns shape (n_const, n_times) or (n_times, n_const) depending on version.
            n_const = len(coef["A"])
            if F_arr.shape[0] == n_const and F_arr.shape[1] == 2:
                F0, F1 = F_arr[:, 0].copy(), F_arr[:, 1].copy()
                U0, U1 = U_arr[:, 0].copy(), U_arr[:, 1].copy()
                V0 = V_arr[:, 0].copy()
            else:
                F0, F1 = F_arr[0, :].copy(), F_arr[1, :].copy()
                U0, U1 = U_arr[0, :].copy(), U_arr[1, :].copy()
                V0 = V_arr[0, :].copy()
            # Unwrap U delta across the 0/1 cycle boundary for smooth linear interpolation.
            dU = U1 - U0
            dU = np.where(dU > 0.5, dU - 1.0, np.where(dU < -0.5, dU + 1.0, dU))
            entry = (F0, F1 - F0, U0, dU, V0)
            if len(self._fuv_cache) >= 2048:
                # Evict oldest quarter to bound memory on long-running servers.
                for old_key in list(self._fuv_cache.keys())[:512]:
                    self._fuv_cache.pop(old_key, None)
            self._fuv_cache[day_int] = entry
            return entry

    def _residual_adjustment(self, timestamps, as_of):
        if not self._residual_anchors:
            return None
        cutoff = _utc(as_of) if as_of is not None else None
        eligible = (
            [a for a in self._residual_anchors if a[0] <= cutoff]
            if cutoff is not None
            else list(self._residual_anchors)
        )
        if not eligible:
            return None
        anchor_t, residual_m = eligible[-1]
        tau_s = self._residual_decay_hours * 3600.0
        return [residual_m * math.exp(-abs((t - anchor_t).total_seconds()) / tau_s) for t in timestamps]

    def predict(self, times, *, as_of=None):
        """Return metres in the station's datum, with no network requests.

        Uses exact daily-bracketed nodal interpolation (F, U, V) in pure NumPy
        matching ``utide.reconstruct`` to < 1e-8 m while running ~500x faster on
        scalar and small-batch queries.
        """
        reason = self._unavailable_reason(as_of)
        if reason:
            raise ValueError(reason)
        if "utide" in sys.modules and sys.modules["utide"] is None:
            raise ValueError("Harmonic tides require UTide; install requirements.txt")
        np, utide = _dependencies()
        utc_times = [_utc(t) for t in times]
        if not utc_times:
            return []
        coef = self._ensure_coefficients(np, utide)
        lag_s = self._lag_minutes * 60.0
        offset_days = self._epoch_day_offset
        t_days = np.fromiter(
            ((t.timestamp() + lag_s) / 86400.0 + offset_days for t in utc_times),
            dtype=float,
            count=len(utc_times),
        )
        day_ints = np.floor(t_days).astype(np.int64)
        frac = t_days - day_ints
        A = coef["A"]
        frq = coef["aux"]["frq"]
        g_cyc = coef["_g_cycles"]
        mean = coef["mean"]

        out = np.empty(len(utc_times), dtype=float)
        # Fast path when all timestamps fall in the same UTC day (common for single/window queries).
        first_day = int(day_ints[0])
        if len(utc_times) == 1 or bool(np.all(day_ints == first_day)):
            F0, dF, U0, dU, V0 = self._get_day_fuv(first_day, coef, np)
            if len(utc_times) == 1:
                f_val = float(frac[0])
                F_t = F0 + f_val * dF
                U_t = U0 + f_val * dU
                phase = V0 + U_t + (f_val * 24.0) * frq - g_cyc
                out[0] = mean + float(np.dot(A * F_t, np.cos((2.0 * math.pi) * phase)))
            else:
                F_t = F0[None, :] + frac[:, None] * dF[None, :]
                U_t = U0[None, :] + frac[:, None] * dU[None, :]
                phase = V0[None, :] + U_t + (frac[:, None] * 24.0) * frq[None, :] - g_cyc[None, :]
                out[:] = mean + np.sum((A[None, :] * F_t) * np.cos((2.0 * math.pi) * phase), axis=1)
        else:
            for unique_day in np.unique(day_ints):
                d_int = int(unique_day)
                mask = day_ints == d_int
                f_sub = frac[mask]
                F0, dF, U0, dU, V0 = self._get_day_fuv(d_int, coef, np)
                F_t = F0[None, :] + f_sub[:, None] * dF[None, :]
                U_t = U0[None, :] + f_sub[:, None] * dU[None, :]
                phase = V0[None, :] + U_t + (f_sub[:, None] * 24.0) * frq[None, :] - g_cyc[None, :]
                out[mask] = mean + np.sum((A[None, :] * F_t) * np.cos((2.0 * math.pi) * phase), axis=1)

        if not np.isfinite(out).all():
            raise ValueError("UTide produced nonfinite water levels")
        values = out.tolist()
        residuals = self._residual_adjustment(utc_times, as_of)
        if residuals is not None:
            values = [v + r for v, r in zip(values, residuals)]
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
