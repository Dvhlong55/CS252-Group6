"""Prepare rain once per spatial source and Phu An once per area run."""

import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
from pathlib import Path
import time

from .area_config import atomic_json, fingerprint, read_json
from .forecast import prepare_forecast_inputs
from .history import normalize_phu_an_observations
from .open_meteo import HISTORICAL_RAIN_MODEL, fetch_json, normalize, request_url
from .water_depth import HistoricalWaterEstimator, _utc


def prepare_area_inputs(mapping, config, *, at, run_issued_at=None,
                        mode="historical_reconstruction", rain_source="open-meteo",
                        phu_an_csv=None, cache_dir=None,
                        data_revision="archive-v1", refresh=False, fetcher=fetch_json,
                        request_pause_s=0.2, rain_forecasts=()):
    at = _utc(at)
    issued = _utc(run_issued_at) if run_issued_at else datetime.now(timezone.utc)
    if rain_source != "open-meteo":
        raise ValueError("H_water requires Open-Meteo rainfall")
    if mode == "forecast":
        if not run_issued_at or not phu_an_csv:
            raise ValueError("Forecast requires --as-of and a Phu An forecast CSV")
        if issued > datetime.now(timezone.utc) or at < issued:
            raise ValueError("Forecast requires as_of <= now and valid_at >= as_of")
        if refresh:
            raise ValueError("Capture new rainfall separately before replaying a forecast")
        return prepare_forecast_inputs(mapping, config, at=at, as_of=issued,
                                       phu_an_csv=phu_an_csv, rain_paths=rain_forecasts)
    if mode != "historical_reconstruction":
        raise ValueError("Unknown M5 mode")
    if rain_forecasts:
        raise ValueError("Forecast captures cannot be used in historical reconstruction")
    if at > issued or at > datetime.now(timezone.utc):
        raise ValueError("Historical reconstruction cannot target a future time")
    if not isinstance(data_revision, str) or not data_revision.strip():
        raise ValueError("data_revision must be nonempty")
    if not phu_an_csv:
        raise ValueError("Provide an observed Phu An CSV with --phu-an-csv")
    tide_path = Path(phu_an_csv)
    tide_bytes = tide_path.read_bytes()
    tide_hash = hashlib.sha256(tide_bytes).hexdigest()
    tide_rows, tide = normalize_phu_an_observations(
        list(csv.DictReader(io.StringIO(tide_bytes.decode("utf-8-sig")))))
    tide_level, tide_provenance = HistoricalWaterEstimator.from_series({}, tide).tide_at(
        at, config["max_tide_gap_hours"])
    tide_metadata = {"path": str(tide_path.resolve()), "sha256": tide_hash, "kind": "observed",
                     "vertical_datums": sorted({row.get("vertical_datum", "unknown") for row in tide_rows}),
                     "input_source_urls": sorted({row.get("source_url", "") for row in tide_rows}),
                     **tide_provenance}
    stats = {"api_request_count": 0, "queried_location_count": 0,
             "rain_cache_hits": 0, "rain_source_count": 0, "tide_file_reads": 1}
    beginning = at - timedelta(hours=config["rain_window_hours"])
    # Hourly precipitation is the sum for the preceding hour. A partial final hour
    # requires its next hourly endpoint, even across a UTC date boundary.
    ceiling = at.replace(minute=0, second=0, microsecond=0)
    if ceiling < at:
        ceiling += timedelta(hours=1)
    sources, assignments = {}, {}

    def count_attempt():
        stats["api_request_count"] += 1

    for zone in mapping["zones"]:
        url = request_url("rain", zone["representative_lat"], zone["representative_lon"],
                          beginning.date(), ceiling.date())
        # Keep requested point in the identity. Equal returned coordinates or
        # equal rainfall values alone do not prove equal downscaling inputs.
        identity = {"provider": "open-meteo", "product": "archive", "model": HISTORICAL_RAIN_MODEL,
                    "url": url, "data_revision": data_revision, "normalizer": "hourly-v2",
                    "rain_variable": "precipitation"}
        key = fingerprint(identity)
        metadata = {**identity, "requested_latitude": zone["representative_lat"],
                    "requested_longitude": zone["representative_lon"]}
        assignments[zone["zone_id"]] = key
        if key in sources:
            continue
        raw = None
        cached_path = Path(cache_dir) / f"{key}.json" if cache_dir else None
        if cached_path and cached_path.exists() and not refresh:
            cached = read_json(cached_path)
            age = (datetime.now(timezone.utc) - _utc(cached["retrieved_at"])).total_seconds()
            if cached.get("identity") == identity and 0 <= age < 86400:
                raw = cached["response"]
                metadata["retrieved_at"] = cached["retrieved_at"]
                stats["rain_cache_hits"] += 1
        if raw is None:
            stats["queried_location_count"] += 1
            try:
                if stats["api_request_count"] and request_pause_s:
                    time.sleep(request_pause_s)
                raw = fetcher(url, on_attempt=count_attempt)
                normalized = normalize(raw, "rain")
            except (ValueError, OSError) as exc:
                sources[key] = {"rainfall_mm": None, "rain_method": "RAIN_SOURCE_UNAVAILABLE",
                                "metadata": {**metadata, "error": str(exc)}}
                continue
            metadata["retrieved_at"] = datetime.now(timezone.utc).isoformat()
            if cached_path:
                atomic_json(cached_path, {"identity": identity, "response": raw,
                                         "retrieved_at": metadata["retrieved_at"]})
        else:
            normalized = normalize(raw, "rain")
        metadata.update(returned_latitude=raw.get("latitude"), returned_longitude=raw.get("longitude"),
                        returned_elevation_m=raw.get("elevation"), sha256=fingerprint(raw))
        rain = {timestamp: row["precipitation_mm"] for timestamp, row in normalized.items()}
        amount, method = HistoricalWaterEstimator.from_series(rain, {}).rainfall_at(at, config["rain_window_hours"])
        sources[key] = {"rainfall_mm": amount, "rain_method": method, "metadata": metadata}
    stats["rain_source_count"] = len(sources)
    return {"time_utc": at.isoformat(), "run_issued_at": issued.isoformat(), "mode": mode,
            "rain_window_hours": config["rain_window_hours"], "rain_window_start_utc": beginning.isoformat(),
            "rain_source": rain_source, "rain_model": HISTORICAL_RAIN_MODEL,
            "zone_rain_sources": assignments, "rain_sources": sources,
            "tide_source_key": tide_hash, "tide_level_m": tide_level, "tide_metadata": tide_metadata,
            "metrics": stats}
