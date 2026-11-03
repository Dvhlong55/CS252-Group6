"""Capture forecast rain and replay rain and Phu An vintages at an explicit cutoff."""

import argparse
import csv
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .area_config import atomic_json, fingerprint, read_json
from .history import normalize_phu_an_events
from .open_meteo import fetch_json, normalize, precipitation_forecast_url
from .phu_an import LOCAL
from .water_depth import HistoricalWaterEstimator, _utc


def capture_rain(latitude, longitude, directory, *, fetcher=fetch_json):
    url = precipitation_forecast_url(latitude, longitude)
    raw = fetcher(url)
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


def select_rain(paths, as_of):
    candidates = {}
    points = set()
    for path in paths:
        record = read_json(path)
        if record["provider"] != "open-meteo" or record["product"] != "forecast":
            raise ValueError("Expected captured Open-Meteo forecasts; archives cannot be replayed as forecasts")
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
        return {}, {"provider": "open-meteo", "product": "forecast", "reason": "NO_RAIN_CAPTURE_AS_OF"}
    record = candidates[max(candidates)]
    raw = record["response"]
    if fingerprint(raw) != record["response_sha256"]:
        raise ValueError("Forecast rainfall response checksum mismatch")
    rows = normalize(raw, "forecast")
    metadata = {name: value for name, value in record.items() if name != "response"}
    metadata.update(returned_latitude=raw.get("latitude"), returned_longitude=raw.get("longitude"))
    return {at: row["precipitation_mm"] for at, row in rows.items()}, metadata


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


def prepare_forecast_inputs(mapping, config, *, at, as_of, phu_an_csv, rain_paths):
    rain, rain_metadata = select_rain(rain_paths, as_of)
    tide, tide_metadata = select_tide(phu_an_csv, as_of, at)
    estimator = HistoricalWaterEstimator.from_series(rain, tide)
    window = config["rain_window_hours"]

    def forcing(valid_at):
        amount, method = estimator.rainfall_at(valid_at, window)
        level, tide_info = estimator.tide_at(valid_at, config["max_tide_gap_hours"])
        # The shared interpolation code was originally written for observations.
        if tide_info["method"] == "observed_extremum":
            tide_info["method"] = "forecast_extremum"
        if not rain:
            method = rain_metadata["reason"]
        if not tide and "reason" in tide_metadata:
            tide_info["reason"] = tide_metadata["reason"]
        return amount, method, level, tide_info

    amount, method, level, tide_info = forcing(at)
    alert_level = config.get("phu_an_alert_level_m")
    hourly = []
    first = at.replace(minute=0, second=0, microsecond=0)
    if first < at:
        first += timedelta(hours=1)
    for offset in range(24):
        valid_at = first + timedelta(hours=offset)
        rain_amount, rain_method, tide_level, tide_quality = forcing(valid_at)
        hourly.append({
            "valid_at": valid_at.isoformat(), "precipitation_window_mm": rain_amount,
            "rain_method": rain_method, "phu_an_level_m": tide_level,
            "tide_method": tide_quality["method"], "tide_reason": tide_quality.get("reason"),
            "rain_and_high_tide": (rain_amount > 0 and tide_level >= alert_level
                                   if None not in (alert_level, rain_amount, tide_level) else None),
        })

    rain_key = fingerprint(rain_metadata)
    return {
        "time_utc": at.isoformat(), "run_issued_at": as_of.isoformat(), "mode": "forecast",
        "rain_window_hours": window, "rain_window_start_utc": (at - timedelta(hours=window)).isoformat(),
        "rain_source": "open-meteo", "rain_model": rain_metadata.get("model"),
        "zone_rain_sources": {zone["zone_id"]: rain_key for zone in mapping["zones"]},
        "rain_sources": {rain_key: {"rainfall_mm": amount, "rain_method": method, "metadata": rain_metadata}},
        "tide_source_key": fingerprint(tide_metadata), "tide_level_m": level,
        "tide_metadata": {**tide_info, **tide_metadata}, "hourly_forecast": hourly,
        "phu_an_alert_level_m": alert_level,
        "metrics": {"api_request_count": 0, "queried_location_count": 0, "rain_cache_hits": 0,
                    "rain_source_count": int(bool(rain)), "tide_file_reads": 1},
    }


def main():
    parser = argparse.ArgumentParser(description="Capture a live Open-Meteo rain forecast for offline M5 replay")
    parser.add_argument("--latitude", type=float, required=True)
    parser.add_argument("--longitude", type=float, required=True)
    parser.add_argument("--output", default="data/flood/rain_forecasts")
    args = parser.parse_args()
    try:
        print(capture_rain(args.latitude, args.longitude, args.output).resolve())
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
