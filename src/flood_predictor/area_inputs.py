"""Prepare rain once per spatial source and Phu An once per area run."""

import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
from pathlib import Path
import time

from .area_config import atomic_json, fingerprint, read_json
from .history import normalize_phu_an_observations
from .open_meteo import DataError, fetch_json, normalize, request_url
from .water_depth import HistoricalWaterEstimator, _utc


def prepare_area_inputs(mapping, config, *, at, run_issued_at=None,
                        mode="historical_reconstruction", rain_source="fixture",
                        rain_fixture=None, phu_an_csv=None, cache_dir=None,
                        data_revision="archive-v1", refresh=False, fetcher=fetch_json,
                        request_pause_s=0.2):
    at = _utc(at)
    issued = _utc(run_issued_at) if run_issued_at else datetime.now(timezone.utc)
    if mode != "historical_reconstruction":
        raise ValueError("FORECAST_NOT_IMPLEMENTED: area MVP accepts historical_reconstruction only")
    if at > issued or at > datetime.now(timezone.utc):
        raise ValueError("Historical reconstruction cannot target a future time")
    if rain_source not in {"fixture", "open-meteo"}:
        raise ValueError("Unsupported rain_source")
    if not isinstance(data_revision, str) or not data_revision.strip():
        raise ValueError("data_revision must be nonempty")
    if not phu_an_csv:
        raise ValueError("Provide an observed Phu An CSV (synthetic fixture or downloaded bulletin)")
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
    fixture = None
    if rain_source == "fixture":
        if not rain_fixture:
            raise ValueError("rain_source=fixture requires rain_fixture")
        fixture = read_json(rain_fixture)
        if fixture.get("data_kind") != "synthetic" or not isinstance(fixture.get("sources"), dict):
            raise ValueError("Rain fixture must declare data_kind=synthetic and sources")
        unknown = set(fixture.get("zone_sources", {})) - {z["zone_id"] for z in mapping["zones"]}
        if unknown:
            raise ValueError(f"Unknown zone IDs in rain fixture: {sorted(unknown)}")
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
        if fixture:
            source_name = fixture.get("zone_sources", {}).get(zone["zone_id"], fixture.get("default_source"))
            if source_name not in fixture["sources"]:
                raise ValueError(f"No fixture rainfall source for {zone['zone_id']}")
            raw = fixture["sources"][source_name]
            identity = {"provider": "synthetic_fixture", "source_name": source_name, "data": raw}
            key = fingerprint(identity)
            metadata = {"provider": "synthetic_fixture", "source_name": source_name,
                        "path": str(Path(rain_fixture).resolve()), "sha256": fingerprint(raw)}
        else:
            url = request_url("rain", zone["representative_lat"], zone["representative_lon"],
                              beginning.date(), ceiling.date())
            # Keep requested point in the identity. Equal returned coordinates or
            # equal rainfall values alone do not prove equal downscaling inputs.
            identity = {"provider": "open-meteo", "product": "archive", "model": "era5",
                        "url": url, "data_revision": data_revision, "normalizer": "hourly-v1"}
            key = fingerprint(identity)
            metadata = {**identity, "requested_latitude": zone["representative_lat"],
                        "requested_longitude": zone["representative_lon"]}
        assignments[zone["zone_id"]] = key
        if key in sources:
            continue
        if not fixture:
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
                    normalize(raw, "rain")  # Never cache malformed API responses.
                except (DataError, OSError) as exc:
                    sources[key] = {"rainfall_mm": None, "rain_method": "RAIN_SOURCE_UNAVAILABLE",
                                    "metadata": {**metadata, "error": str(exc)}}
                    continue
                metadata["retrieved_at"] = datetime.now(timezone.utc).isoformat()
                if cached_path:
                    atomic_json(cached_path, {"identity": identity, "response": raw,
                                             "retrieved_at": metadata["retrieved_at"]})
            metadata.update(returned_latitude=raw.get("latitude"), returned_longitude=raw.get("longitude"),
                            returned_elevation_m=raw.get("elevation"), sha256=fingerprint(raw))
        rain = {timestamp: row["precipitation_mm"] for timestamp, row in normalize(raw, "rain").items()}
        amount, method = HistoricalWaterEstimator.from_series(rain, {}).rainfall_at(at, config["rain_window_hours"])
        sources[key] = {"rainfall_mm": amount, "rain_method": method, "metadata": metadata}
    stats["rain_source_count"] = len(sources)
    return {"time_utc": at.isoformat(), "run_issued_at": issued.isoformat(), "mode": mode,
            "rain_window_hours": config["rain_window_hours"], "rain_window_start_utc": beginning.isoformat(),
            "rain_source": rain_source, "zone_rain_sources": assignments, "rain_sources": sources,
            "tide_source_key": tide_hash, "tide_level_m": tide_level, "tide_metadata": tide_metadata,
            "metrics": stats}
