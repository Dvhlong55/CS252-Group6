"""Prepare rain once per spatial source and Phu An once per area run."""

import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import io
import math
from pathlib import Path
import time

from .area_config import atomic_json, fingerprint, read_json
from . import gee_rain, harmonic_tide
from .forecast import prepare_forecast_inputs, validate_rain_source
from .history import normalize_phu_an_observations
from .open_meteo import HISTORICAL_RAIN_MODEL, fetch_json, normalize, request_url
from .water_depth import HistoricalWaterEstimator, _utc
from .rain_bias import apply_bias_correction


def _gee_pixel_center(lat: float, lon: float) -> tuple[float, float]:
    """Exact 0.1-degree pixel center for GEE GSMaP/IMERG GRID_TRANSFORM."""
    return round(math.floor(lat * 10.0) / 10.0 + 0.05, 6), round(math.floor(lon * 10.0) / 10.0 + 0.05, 6)


def _finalize_rain_source(sources, key, raw, normalized, metadata, satellite, spec, at, config, rain_source):
    metadata.update(returned_latitude=raw.get("latitude"), returned_longitude=raw.get("longitude"),
                    returned_elevation_m=raw.get("elevation"), sha256=fingerprint(raw))
    if satellite:
        samples = list(normalized.values())
        metadata.update(image_statuses=raw.get("image_statuses", []),
                        source_unit="mm/h", source_interval="starting_at_timestamp",
                        source_resolution_m=spec["scale_m"],
                        returned_latitude=samples[0]["latitude"] if samples else None,
                        returned_longitude=samples[0]["longitude"] if samples else None,
                        gauge_quality_values=sorted({row["gauge_quality"] for row in samples
                                                     if row["gauge_quality"] is not None}),
                        quality_note="Satellite estimate; provisional images may be revised")
        amount, method = gee_rain.rainfall_at(normalized, at, config["rain_window_hours"])
    else:
        rain = {timestamp: row["precipitation_mm"] for timestamp, row in normalized.items()}
        amount, method = HistoricalWaterEstimator.from_series(rain, {}).rainfall_at(at, config["rain_window_hours"])
    bias_cfg = config.get("rain_bias_correction")
    amount, bias_meta = apply_bias_correction(
        amount, rain_source, bias_cfg, duration_hours=config["rain_window_hours"]
    )
    metadata.update(bias_meta)
    sources[key] = {"rainfall_mm": amount, "rain_method": method, "metadata": metadata}


def prepare_area_inputs(mapping, config, *, at, run_issued_at=None,
                        mode="historical_reconstruction", rain_source="open-meteo",
                        phu_an_csv=None, cache_dir=None,
                        data_revision="archive-v1", refresh=False, fetcher=fetch_json,
                        request_pause_s=0.2, rain_forecasts=(), tide_source=None,
                        tide_model=None, gee_project=None, gee_fetcher=None, open_meteo_models=None,
                        rain_gauge_csv=None, deduplicate_satellite_pixels=None, max_workers=1):
    at = _utc(at)
    issued = _utc(run_issued_at) if run_issued_at else datetime.now(timezone.utc)
    validate_rain_source(mode, rain_source)
    tide_source = tide_source or ("harmonic" if tide_model else "phu-an-csv")
    if tide_source not in ("harmonic", "phu-an-csv"):
        raise ValueError("Area tide source must be harmonic or phu-an-csv")
    harmonic_model = None
    if tide_source == "harmonic":
        if not tide_model or phu_an_csv:
            raise ValueError("Harmonic tide requires --tide-model and cannot be combined with --phu-an-csv")
        harmonic_model = (
            tide_model
            if isinstance(tide_model, harmonic_tide.HarmonicTideModel)
            else harmonic_tide.load_model(tide_model)
        )
        if harmonic_model.metadata.get("source_metadata", {}).get("absolute_datum_verified") is False:
            transfer = harmonic_model.metadata.get("station_transfer", {})
            if not (config.get("allow_assumed_tide_datum") is True
                    and transfer.get("schema") in ("phu-an-extrema-transfer-v1", "station-extrema-transfer-v1")
                    and harmonic_model.metadata["vertical_datum"] == "station_datum_unspecified_in_bulletin"):
                raise ValueError("Relative-datum tide cannot produce absolute flood depth; "
                                 "a verified datum alignment and local station transfer are required. "
                                 "An empirical Phu An transfer can only run as an assumed-datum scenario.")
        if harmonic_model.metadata["station"] != "Phu An":
            raise ValueError("Area identity transfer requires a Phu An harmonic model; "
                             "Nha Be/Vung Tau need a calibrated local transfer first")
    elif not phu_an_csv or tide_model:
        raise ValueError("CSV tide requires --phu-an-csv and cannot be combined with --tide-model")
    if mode == "forecast":
        if not run_issued_at:
            raise ValueError("Forecast requires --as-of")
        if issued > datetime.now(timezone.utc) or at < issued:
            raise ValueError("Forecast requires as_of <= now and valid_at >= as_of")
        if refresh:
            raise ValueError("Capture new rainfall separately before replaying a forecast")
        return prepare_forecast_inputs(mapping, config, at=at, as_of=issued,
                                       phu_an_csv=phu_an_csv, rain_paths=rain_forecasts, rain_source=rain_source,
                                       harmonic_model=harmonic_model)
    if mode != "historical_reconstruction":
        raise ValueError("Unknown M5 mode")
    if rain_forecasts:
        raise ValueError("Forecast captures cannot be used in historical reconstruction")
    if at > issued or at > datetime.now(timezone.utc):
        raise ValueError("Historical reconstruction cannot target a future time")
    if not isinstance(data_revision, str) or not data_revision.strip():
        raise ValueError("data_revision must be nonempty")
    if harmonic_model is not None:
        tide_hash = harmonic_model.source_key
        tide_level, tide_metadata = harmonic_model.tide_at(at)
    else:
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
    satellite = rain_source in gee_rain.PROVIDERS
    om_models = open_meteo_models if open_meteo_models is not None else config.get("open_meteo_models", HISTORICAL_RAIN_MODEL)
    om_models_str = ",".join(om_models) if isinstance(om_models, (list, tuple, set)) else str(om_models)
    spec = gee_rain.dataset_spec(rain_source) if satellite else None

    def count_attempt():
        stats["api_request_count"] += 1

    if rain_source == "gauge-csv":
        gauge_file = rain_gauge_csv or config.get("rain_gauge_csv")
        if not gauge_file:
            raise ValueError("rain_source='gauge-csv' requires rain_gauge_csv parameter or config")
        gauge_path = Path(gauge_file)
        if not gauge_path.exists():
            raise ValueError(f"Rain gauge CSV not found: {gauge_path}")
        gauge_bytes = gauge_path.read_bytes()
        gauge_hash = hashlib.sha256(gauge_bytes).hexdigest()
        gauge_rows = list(csv.DictReader(io.StringIO(gauge_bytes.decode("utf-8-sig"))))
        rain_series = {}
        for row in gauge_rows:
            t_str = row.get("time_utc")
            if not t_str and "time_local" in row:
                t_str = _utc(row["time_local"]).isoformat()
            if not t_str:
                raise ValueError("Gauge CSV rows must have 'time_utc' or 'time_local'")
            t = _utc(t_str)
            val = float(row["precipitation_mm"]) if row.get("precipitation_mm", "").strip() else None
            rain_series[t] = val
        estimator = HistoricalWaterEstimator.from_series(rain_series, {})
        raw_amount, method = estimator.rainfall_at(at, config["rain_window_hours"])
        bias_cfg = config.get("rain_bias_correction")
        amount, bias_meta = apply_bias_correction(
            raw_amount, rain_source, bias_cfg, duration_hours=config["rain_window_hours"]
        )
        identity = {"provider": "gauge-csv", "product": "archive", "path": str(gauge_path.resolve()),
                    "sha256": gauge_hash, "data_revision": data_revision}
        key = fingerprint(identity)
        metadata = {**identity, **bias_meta}
        sources[key] = {"rainfall_mm": amount, "rain_method": method, "metadata": metadata}
        assignments = {zone["zone_id"]: key for zone in mapping["zones"]}
    else:
        dedup_sat = (
            bool(config.get("deduplicate_satellite_pixels", False))
            if deduplicate_satellite_pixels is None
            else bool(deduplicate_satellite_pixels)
        )
        pending_fetches = []
        for zone in mapping["zones"]:
            req_lat = zone["representative_lat"]
            req_lon = zone["representative_lon"]
            if satellite and dedup_sat:
                req_lat, req_lon = _gee_pixel_center(req_lat, req_lon)
            if satellite:
                identity = {"provider": rain_source, "product": "archive", "model": spec["collection"],
                            "collection": spec["collection"], "rain_variable": spec["band"],
                            "url": spec["catalog_url"], "step_minutes": spec["step_minutes"],
                            "sampling_crs": "EPSG:4326", "sampling_transform": gee_rain.GRID_TRANSFORM,
                            "requested_latitude": req_lat,
                            "requested_longitude": req_lon,
                            "start_utc": beginning.isoformat(), "end_utc": at.isoformat(),
                            "data_revision": data_revision, "normalizer": "satellite-interval-v1"}
            else:
                url = request_url("rain", req_lat, req_lon,
                                  beginning.date(), ceiling.date(), models=om_models_str)
                identity = {"provider": "open-meteo", "product": "archive", "model": om_models_str,
                            "url": url, "data_revision": data_revision, "normalizer": "hourly-v2",
                            "rain_variable": "precipitation"}
            key = fingerprint(identity)
            metadata = {**identity, "requested_latitude": req_lat,
                        "requested_longitude": req_lon}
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
                sources[key] = None  # reserve slot to prevent duplicate scheduling across zones
                pending_fetches.append((key, identity, metadata, cached_path, req_lat, req_lon))
            else:
                normalized = gee_rain.normalize(raw, rain_source) if satellite else normalize(raw, "rain")
                _finalize_rain_source(sources, key, raw, normalized, metadata, satellite, spec,
                                      at, config, rain_source)

        def _do_fetch(item):
            key, identity, metadata, cached_path, req_lat, req_lon = item
            try:
                if satellite:
                    raw_resp = (gee_fetcher or gee_rain.fetch_rain)(
                        req_lat, req_lon, beginning, at,
                        provider=rain_source, project=gee_project, on_attempt=count_attempt)
                    normalized_resp = gee_rain.normalize(raw_resp, rain_source)
                else:
                    raw_resp = fetcher(identity["url"], on_attempt=count_attempt)
                    normalized_resp = normalize(raw_resp, "rain")
                return key, identity, metadata, cached_path, raw_resp, normalized_resp, None
            except (ValueError, OSError) as exc:
                return key, identity, metadata, cached_path, None, None, exc

        if pending_fetches:
            workers = max(1, int(max_workers))
            if workers > 1 and len(pending_fetches) > 1 and not request_pause_s:
                stats["queried_location_count"] += len(pending_fetches)
                with ThreadPoolExecutor(max_workers=min(workers, len(pending_fetches))) as pool:
                    fetched_items = list(pool.map(_do_fetch, pending_fetches))
            else:
                fetched_items = []
                for item in pending_fetches:
                    stats["queried_location_count"] += 1
                    if stats["api_request_count"] and request_pause_s:
                        time.sleep(request_pause_s)
                    fetched_items.append(_do_fetch(item))

            for key, identity, metadata, cached_path, raw_resp, normalized_resp, exc in fetched_items:
                if exc is not None:
                    sources[key] = {"rainfall_mm": None, "rain_method": "RAIN_SOURCE_UNAVAILABLE",
                                    "metadata": {**metadata, "error": str(exc)}}
                    continue
                metadata["retrieved_at"] = datetime.now(timezone.utc).isoformat()
                if cached_path:
                    atomic_json(cached_path, {"identity": identity, "response": raw_resp,
                                             "retrieved_at": metadata["retrieved_at"]})
                _finalize_rain_source(sources, key, raw_resp, normalized_resp, metadata, satellite,
                                      spec, at, config, rain_source)
    stats["rain_source_count"] = len(sources)
    return {"time_utc": at.isoformat(), "run_issued_at": issued.isoformat(), "mode": mode,
            "rain_window_hours": config["rain_window_hours"], "rain_window_start_utc": beginning.isoformat(),
            "rain_source": rain_source, "rain_model": "gauge_station_csv" if rain_source == "gauge-csv" else (spec["collection"] if satellite else om_models_str),
            "tide_source": tide_source,
            "zone_rain_sources": assignments, "rain_sources": sources,
            "tide_source_key": tide_hash, "tide_level_m": tide_level, "tide_metadata": tide_metadata,
            "metrics": stats}
