"""Capture forecast rain and replay rain and Phu An vintages at an explicit cutoff."""

import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import math
from pathlib import Path

from . import tomorrow_io
from .gee_rain import PROVIDERS as SATELLITE_RAIN_PROVIDERS
from .area_config import atomic_json, fingerprint, read_json
from .history import normalize_phu_an_events
from .open_meteo import (
    fetch_json,
    fetch_multi_json,
    multi_location_forecast_url,
    normalize,
    normalize_multi,
    precipitation_forecast_url,
)
from .phu_an import LOCAL
from .water_depth import HistoricalWaterEstimator, _utc
from .rain_bias import apply_bias_correction

DEFAULT_FORECAST_MAX_LEAD_HOURS = 6
FORECAST_RAIN_PROVIDERS = ("open-meteo", "tomorrow-io")
RAIN_PROVIDERS = (*SATELLITE_RAIN_PROVIDERS, *FORECAST_RAIN_PROVIDERS, "gauge-csv")


def validate_rain_source(mode, provider):
    if mode == "historical_reconstruction" and provider not in ("open-meteo", "gauge-csv", *SATELLITE_RAIN_PROVIDERS):
        raise ValueError("Historical reconstruction requires Open-Meteo or GEE satellite rainfall")
    if mode == "forecast" and provider in (*SATELLITE_RAIN_PROVIDERS, "gauge-csv"):
        raise ValueError("GSMaP/IMERG are satellite observations, not future rainfall forecasts; "
                         "use historical_reconstruction or select an explicit forecast rain source")
    if provider not in RAIN_PROVIDERS:
        raise ValueError("Unsupported rainfall provider")


def capture_rain(latitude, longitude, directory, *, fetcher=None, provider="open-meteo", api_key=None):
    if provider == "tomorrow-io":
        return tomorrow_io.capture_rain(latitude, longitude, directory, api_key=api_key, fetcher=fetcher)
    if provider != "open-meteo":
        raise ValueError("Unsupported rainfall provider")
    url = precipitation_forecast_url(latitude, longitude)
    raw = (fetcher or fetch_json)(url)
    available_at = datetime.now(timezone.utc).isoformat()
    normalize(raw, "forecast")
    record = {
        "provider": "open-meteo", "product": "forecast", "model": "best_match",
        "available_at": available_at, "url": url, "rain_variable": "precipitation", "requested_latitude": latitude,
        "requested_longitude": longitude, "response_sha256": fingerprint(raw), "response": raw,
    }
    path = Path(directory) / f"{fingerprint(record)}.json"
    atomic_json(path, record)
    return path


def select_rain(paths, as_of, provider="open-meteo"):
    if provider not in FORECAST_RAIN_PROVIDERS:
        raise ValueError("Unsupported rainfall provider")
    candidates = {}
    points = set()
    for path in paths:
        record = read_json(path)
        if record["provider"] != provider or record["product"] != "forecast":
            raise ValueError(f"Expected captured {provider} forecasts; use one provider per replay")
        available_at = _utc(record["available_at"])
        if available_at > as_of:
            continue
        points.add((record["requested_latitude"], record["requested_longitude"], record["model"]))
        if available_at in candidates and candidates[available_at] != record:
            raise ValueError("Conflicting rainfall captures at the same availability time")
        candidates[available_at] = record
    if len(points) > 1:
        raise ValueError("Use the same representative point and model for all eligible rainfall captures")
    if not candidates:
        return {}, {"provider": provider, "product": "forecast", "reason": "NO_RAIN_CAPTURE_AS_OF"}
    record = candidates[max(candidates)]
    raw = record["response"]
    if fingerprint(raw) != record["response_sha256"]:
        raise ValueError("Forecast rainfall response checksum mismatch")
    if provider == "tomorrow-io":
        if (record.get("rain_unit") != "mm" or record.get("rain_variable") != "rainAccumulation"
                or record.get("rain_interval") != "preceding_hour"):
            raise ValueError("Expected Tomorrow.io rainAccumulation in mm over the preceding hour")
        rows = tomorrow_io.normalize(raw, expected_timestep=record.get("timestep", "1h"))
    else:
        rows = normalize(raw, "forecast")
    metadata = {name: value for name, value in record.items() if name != "response"}
    metadata.update(returned_latitude=raw.get("latitude"), returned_longitude=raw.get("longitude"))
    return {at: row["precipitation_mm"] for at, row in rows.items()}, metadata


def compute_idw_weights(edge_lats, edge_lons, point_coords, *, power: float = 2.0):
    """Build a row-normalized ``(N_edges, K_points)`` float32 IDW weight matrix."""
    import numpy as np

    lats = np.asarray(edge_lats, dtype=np.float64)
    lons = np.asarray(edge_lons, dtype=np.float64)
    n = len(lats)
    k = len(point_coords)
    if k == 0:
        raise ValueError("point_coords must be non-empty")
    if k == 1 or n == 0:
        return np.ones((n, k), dtype=np.float32)

    p_lats = np.asarray([float(p[0]) for p in point_coords], dtype=np.float64)
    p_lons = np.asarray([float(p[1]) for p in point_coords], dtype=np.float64)
    cos_lat = np.cos(np.radians(lats))[:, None]
    dlat = lats[:, None] - p_lats[None, :]
    dlon = (lons[:, None] - p_lons[None, :]) * cos_lat
    dist = np.hypot(dlat, dlon)

    exact_mask = dist < 1e-6
    any_exact = np.any(exact_mask, axis=1)
    safe_dist = np.where(dist < 1e-6, 1.0, dist)
    inv = np.power(safe_dist, -float(power))
    weights = inv / np.sum(inv, axis=1, keepdims=True)
    if np.any(any_exact):
        exact_rows = np.flatnonzero(any_exact)
        for row_idx in exact_rows:
            hit = int(np.argmax(exact_mask[row_idx]))
            weights[row_idx, :] = 0.0
            weights[row_idx, hit] = 1.0
    return weights.astype(np.float32)


def capture_rain_grid(locations, directory, *, fetcher=None, provider="open-meteo", api_key=None, available_at=None):
    """Capture a multi-point rainfall forecast grid in a single batched Open-Meteo call."""
    if not locations:
        raise ValueError("locations must be non-empty")
    norm_locs = []
    for idx, item in enumerate(locations):
        if len(item) == 3:
            loc_id, lat, lon = str(item[0]), float(item[1]), float(item[2])
        else:
            loc_id, lat, lon = f"p{idx}", float(item[0]), float(item[1])
        norm_locs.append({"id": loc_id, "latitude": lat, "longitude": lon})

    if provider != "open-meteo":
        raise ValueError("capture_rain_grid currently supports provider='open-meteo'")

    coords = [(item["latitude"], item["longitude"]) for item in norm_locs]
    url = multi_location_forecast_url(coords)
    raw_list = (fetcher or fetch_multi_json)(url)
    if isinstance(raw_list, dict):
        raw_list = [raw_list]
    if len(raw_list) != len(norm_locs):
        raise ValueError(
            f"Multi-location forecast returned {len(raw_list)} items for {len(norm_locs)} requested points"
        )
    normalize_multi(raw_list, "forecast")
    avail_iso = (
        _utc(available_at).isoformat()
        if available_at is not None
        else datetime.now(timezone.utc).isoformat()
    )
    record = {
        "provider": "open-meteo",
        "product": "forecast_grid",
        "model": "best_match",
        "available_at": avail_iso,
        "url": url,
        "rain_variable": "precipitation",
        "point_count": len(norm_locs),
        "locations": norm_locs,
        "response_sha256": fingerprint(raw_list),
        "responses": raw_list,
    }
    path = Path(directory) / f"{fingerprint(record)}.json"
    atomic_json(path, record)
    return path


def select_rain_grid(paths, as_of, provider="open-meteo"):
    """Select the latest eligible multi-point grid capture at or before ``as_of``."""
    if provider not in FORECAST_RAIN_PROVIDERS:
        raise ValueError("Unsupported rainfall provider")
    candidates = {}
    for path in paths:
        record = read_json(path)
        if record.get("provider") != provider or record.get("product") != "forecast_grid":
            continue
        available_at = _utc(record["available_at"])
        if available_at > as_of:
            continue
        if available_at in candidates and candidates[available_at] != record:
            raise ValueError("Conflicting rainfall grid captures at the same availability time")
        candidates[available_at] = record
    if not candidates:
        return [], {"provider": provider, "product": "forecast_grid", "reason": "NO_RAIN_CAPTURE_AS_OF"}
    record = candidates[max(candidates)]
    raw_list = record["responses"]
    if fingerprint(raw_list) != record["response_sha256"]:
        raise ValueError("Forecast rainfall grid response checksum mismatch")
    normalized_list = normalize_multi(raw_list, "forecast")
    point_series = []
    for loc, rows in zip(record["locations"], normalized_list):
        series = {at: row["precipitation_mm"] for at, row in rows.items()}
        point_series.append((str(loc["id"]), float(loc["latitude"]), float(loc["longitude"]), series))
    metadata = {name: value for name, value in record.items() if name != "responses"}
    return point_series, metadata


def interpolate_multipoint_rain(
    point_series: list[tuple[float, float, dict[datetime, float | None]]],
    target_lat: float,
    target_lon: float,
    *,
    power: float = 2.0,
) -> dict[datetime, float | None]:
    """Inverse-distance-weighted (IDW) rainfall interpolation across multi-point forecasts."""
    if not point_series:
        return {}
    if len(point_series) == 1:
        return dict(point_series[0][2])
    cos_lat = math.cos(math.radians(target_lat))
    weights = []
    for lat, lon, _ in point_series:
        dist = math.hypot(lat - target_lat, (lon - target_lon) * cos_lat)
        if dist < 1e-6:
            return dict(point_series[len(weights)][2])
        weights.append(1.0 / (dist ** power))
    all_times = sorted({t for _, _, s in point_series for t in s})
    blended: dict[datetime, float | None] = {}
    for t in all_times:
        num = 0.0
        den = 0.0
        for w, (_, _, s) in zip(weights, point_series):
            val = s.get(t)
            if val is not None:
                num += w * val
                den += w
        blended[t] = (num / den) if den > 0.0 else None
    return blended


def select_tide(path, as_of, valid_at):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    target_day = valid_at.astimezone(LOCAL).date()
    editions = {}
    for row in rows:
        if row["kind"] != "forecast" or row["station"] != "Phu An":
            raise ValueError("Expected a Phu An forecast CSV")
        issued_at = _utc(row["issued_at"])
        if issued_at <= as_of:
            editions.setdefault(issued_at, []).append(row)
    for issued_at in sorted(editions, reverse=True):
        edition = editions[issued_at]
        if not any(date.fromisoformat(row["reported_date_local"]) == target_day for row in edition):
            continue
        if len({row["source_sha256"] for row in edition}) != 1:
            raise ValueError("Conflicting tide bulletin revisions at the same issue time")
        _, tide = normalize_phu_an_events(edition, kind="forecast")
        return tide, {
            "kind": "forecast", "issued_at": issued_at.isoformat(),
            "sha256": edition[0]["source_sha256"], "source_url": edition[0]["source_url"],
            "vertical_datums": sorted({row["vertical_datum"] for row in edition}),
        }
    return {}, {"kind": "forecast", "reason": "NO_TIDE_BULLETIN_AS_OF"}


def prepare_forecast_inputs(mapping, config, *, at, as_of, phu_an_csv, rain_paths, rain_source="open-meteo",
                            harmonic_model=None):
    validate_rain_source("forecast", rain_source)
    rain, rain_metadata = select_rain(rain_paths, as_of, provider=rain_source)
    if harmonic_model is None:
        tide, tide_metadata = select_tide(phu_an_csv, as_of, at)
    else:
        tide, tide_metadata = {}, dict(harmonic_model.metadata)
    max_lead = config.get("forecast_max_lead_hours", DEFAULT_FORECAST_MAX_LEAD_HOURS)
    lead = (at - as_of).total_seconds() / 3600
    rain_age = ((as_of - _utc(rain_metadata["available_at"])).total_seconds() / 3600
                if "available_at" in rain_metadata else None)
    tide_age = ((as_of - _utc(tide_metadata["issued_at"])).total_seconds() / 3600
                if "issued_at" in tide_metadata else None)
    rain_age_limit = config.get("max_rain_capture_age_hours")
    tide_age_limit = config.get("max_tide_bulletin_age_hours")
    if rain_age is not None and rain_age_limit is not None and rain_age > rain_age_limit:
        rain = {}
        rain_metadata["reason"] = "STALE_RAIN_FORECAST"
    if harmonic_model is None and tide_age is not None and tide_age_limit is not None and tide_age > tide_age_limit:
        tide = {}
        tide_metadata["reason"] = "STALE_TIDE_BULLETIN"
    estimator = HistoricalWaterEstimator.from_series(rain, tide)
    window = config["rain_window_hours"]

    def forcing(valid_at):
        amount, method = estimator.rainfall_at(valid_at, window)
        if harmonic_model is None:
            level, tide_info = estimator.tide_at(valid_at, config["max_tide_gap_hours"])
        else:
            level, tide_info = harmonic_model.tide_at(valid_at, as_of=as_of)
        # The shared interpolation code was originally written for observations.
        if tide_info["method"] == "observed_extremum":
            tide_info["method"] = "forecast_extremum"
        if not rain:
            method = rain_metadata["reason"]
        if not tide and "reason" in tide_metadata:
            tide_info["reason"] = tide_metadata["reason"]
        return amount, method, level, tide_info

    bias_cfg = config.get("rain_bias_correction")
    raw_amount, method, level, tide_info = forcing(at)
    amount, bias_meta = apply_bias_correction(
        raw_amount, rain_source, bias_cfg, duration_hours=window
    )
    rain_metadata.update(bias_meta)
    alert_level = config.get("phu_an_alert_level_m")
    alert_reason = None
    if (harmonic_model is not None and alert_level is not None
            and config.get("phu_an_alert_vertical_datum") != tide_metadata.get("vertical_datum")):
        alert_level = None
        alert_reason = "UNVERIFIED_ALERT_DATUM"
    hourly = []
    first = at.replace(minute=0, second=0, microsecond=0)
    if first < at:
        first += timedelta(hours=1)
    for offset in range(24):
        valid_at = first + timedelta(hours=offset)
        hourly_lead = (valid_at - as_of).total_seconds() / 3600
        rain_amount, rain_method, tide_level, tide_quality = forcing(valid_at)
        corrected_rain, _ = apply_bias_correction(
            rain_amount, rain_source, bias_cfg, duration_hours=window
        )
        hourly.append({
            "valid_at": valid_at.isoformat(), "precipitation_window_mm": corrected_rain,
            "forecast_lead_hours": hourly_lead, "within_telemetry_horizon": 0 <= hourly_lead <= max_lead,
            "rain_method": rain_method, "phu_an_level_m": tide_level,
            "tide_method": tide_quality["method"], "tide_reason": tide_quality.get("reason"),
            "rain_and_high_tide": (corrected_rain > 0 and tide_level >= alert_level
                                   if None not in (alert_level, corrected_rain, tide_level) else None),
        })

    rain_key = fingerprint(rain_metadata)
    return {
        "time_utc": at.isoformat(), "run_issued_at": as_of.isoformat(), "mode": "forecast",
        "forecast_policy": {
            "lead_hours": lead, "max_lead_hours": max_lead, "within_horizon": 0 <= lead <= max_lead,
            "rain_capture_age_hours": rain_age, "max_rain_capture_age_hours": rain_age_limit,
            "tide_bulletin_age_hours": tide_age, "max_tide_bulletin_age_hours": tide_age_limit,
        },
        "rain_window_hours": window, "rain_window_start_utc": (at - timedelta(hours=window)).isoformat(),
        "rain_source": rain_source, "rain_model": rain_metadata.get("model"),
        "tide_source": "harmonic" if harmonic_model is not None else "phu-an-csv",
        "zone_rain_sources": {zone["zone_id"]: rain_key for zone in mapping["zones"]},
        "rain_sources": {rain_key: {"rainfall_mm": amount, "rain_method": method, "metadata": rain_metadata}},
        "tide_source_key": fingerprint(tide_metadata), "tide_level_m": level,
        "tide_metadata": {**tide_info, **tide_metadata}, "hourly_forecast": hourly,
        "phu_an_alert_level_m": alert_level,
        "phu_an_alert_reason": alert_reason,
        "metrics": {"api_request_count": 0, "queried_location_count": 0, "rain_cache_hits": 0,
                    "rain_source_count": int(bool(rain)), "tide_file_reads": 1},
    }


def main():
    parser = argparse.ArgumentParser(description="Capture a live hourly rain forecast for offline M5 replay")
    parser.add_argument("--provider", choices=FORECAST_RAIN_PROVIDERS, default="open-meteo")
    parser.add_argument("--latitude", type=float, required=True)
    parser.add_argument("--longitude", type=float, required=True)
    parser.add_argument("--output", default="data/flood/rain_forecasts")
    args = parser.parse_args()
    try:
        print(capture_rain(args.latitude, args.longitude, args.output, provider=args.provider).resolve())
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
