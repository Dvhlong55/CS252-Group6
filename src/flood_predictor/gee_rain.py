"""Observed satellite rain from Earth Engine, preserving each source interval.

Rates are mm/hour, including IMERG's half-hourly samples. Image timestamps mark
the beginning of an interval; they are not Open-Meteo hourly accumulation ends.
The optional Earth Engine dependency is loaded only when a download is requested.
"""

from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path

from .open_meteo import DataError


DATASETS = {
    "gee-gsmap": {
        "collection": "JAXA/GPM_L3/GSMaP/v8/operational",
        "band": "hourlyPrecipRateGC", "step_minutes": 60, "scale_m": 11132,
        "catalog_url": "https://developers.google.com/earth-engine/datasets/catalog/JAXA_GPM_L3_GSMaP_v8_operational",
    },
    "gee-imerg": {
        "collection": "NASA/GPM_L3/IMERG_V07",
        "band": "precipitation", "step_minutes": 30, "scale_m": 11132,
        "catalog_url": "https://developers.google.com/earth-engine/datasets/catalog/NASA_GPM_L3_IMERG_V07",
    },
    "gee-imerg-final": {
        "collection": "NASA/GPM_L3/IMERG_V07",
        "band": "precipitation", "step_minutes": 30, "scale_m": 11132,
        "catalog_url": "https://developers.google.com/earth-engine/datasets/catalog/NASA_GPM_L3_IMERG_V07",
    },
}
PROVIDERS = tuple(DATASETS)
# Both products have a regular 0.1-degree grid. An explicit transform avoids
# turning a rounded nominal resolution in metres into a shifted sampling grid.
GRID_TRANSFORM = [0.1, 0, -180, 0, -0.1, 90]
PROJECT_CONFIG = Path(__file__).resolve().parents[2] / "configs" / "earth_engine.local.json"


def resolve_project(project=None):
    """Explicit argument, environment, then repository-local project setting."""
    if project is None:
        project = os.environ.get("GEE_PROJECT")
    if project is None and PROJECT_CONFIG.exists():
        settings = json.loads(PROJECT_CONFIG.read_text(encoding="utf-8-sig"))
        if not isinstance(settings, dict):
            raise DataError("Earth Engine local settings must be a JSON object")
        project = settings.get("project_id")
    if not isinstance(project, str) or not project.strip():
        raise DataError("Set GEE_PROJECT or pass --gee-project with an Earth Engine enabled Cloud project")
    return project.strip()


def _utc(value):
    value = datetime.fromisoformat(value) if isinstance(value, str) else value
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamps must include a timezone")
    return value.astimezone(timezone.utc)


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise DataError(f"{name} must be a finite number")
    return value


def dataset_spec(provider):
    try:
        return dict(DATASETS[provider])
    except (KeyError, TypeError):
        raise ValueError(f"Unsupported GEE rainfall provider: {provider}") from None


def _bounds(start, end, step_minutes):
    start, end = _utc(start), _utc(end)
    if start >= end:
        raise ValueError("Rain interval requires start < end")
    step = step_minutes * 60
    floor = datetime.fromtimestamp(math.floor(start.timestamp() / step) * step, timezone.utc)
    return start, end, floor


def fetch_rain(latitude, longitude, start, end, *, provider="gee-gsmap", project=None,
               ee_module=None, on_attempt=None, chunk_days=31):
    """Download a point's rates for [start, end), retaining missing samples.

    Requests include the source interval containing ``start``. Up to 31 days
    are evaluated per data request; status and quality information are retained.
    ``on_attempt`` counts data evaluations, not credential discovery/API setup.
    Existing credentials are used; interactive authentication is never launched.
    The collection may contain provisional estimates and is not a rain forecast.
    """
    spec = dataset_spec(provider)
    _number(latitude, "latitude")
    _number(longitude, "longitude")
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Latitude/longitude out of range")
    start, end, cursor = _bounds(start, end, spec["step_minutes"])
    if end > datetime.now(timezone.utc):
        raise ValueError("GEE satellite rainfall is observed data; future rainfall is unavailable")
    if isinstance(chunk_days, bool) or not isinstance(chunk_days, int) or not 1 <= chunk_days <= 31:
        raise ValueError("chunk_days must be an integer from 1 to 31")
    project = resolve_project(project)
    if ee_module is None:
        try:
            import ee as ee_module
        except ImportError:
            raise DataError("Install earthengine-api before downloading GEE rainfall") from None
    try:
        ee_module.Initialize(project=project.strip())
    except Exception:
        raise DataError("Earth Engine initialization failed; run earthengine authenticate and verify project access") from None

    bands = [spec["band"]]
    if provider == "gee-gsmap":
        bands.append("gaugeQualityInfo")
    region = None
    statuses = set()
    chunks = []
    while cursor < end:
        stop = min(cursor + timedelta(days=chunk_days), end)
        try:
            collection = (ee_module.ImageCollection(spec["collection"])
                          .filterDate(cursor.isoformat(), stop.isoformat())
                          .sort("system:time_start"))
            request = ee_module.Dictionary({
                "region": ee_module.Algorithms.If(
                    collection.size().gt(0),
                    collection.select(bands).getRegion(
                        geometry=ee_module.Geometry.Point([longitude, latitude]),
                        crs="EPSG:4326", crsTransform=GRID_TRANSFORM),
                    []),
                "image_statuses": collection.aggregate_array("status").distinct(),
            })
            if on_attempt:
                on_attempt()
            raw = request.getInfo()
        except Exception:
            raise DataError("Earth Engine rainfall query failed; check credentials, project quota and dataset access") from None
        if not isinstance(raw, dict) or not isinstance(raw.get("region"), list):
            raise DataError("Invalid Earth Engine region response")
        chunk_region = raw["region"]
        # Empty collections can produce an empty table or only a table header.
        if chunk_region:
            if region is None:
                region = chunk_region
            elif chunk_region[0] != region[0]:
                raise DataError("Earth Engine region headers changed between chunks")
            else:
                region.extend(chunk_region[1:])
        chunk_statuses = raw.get("image_statuses", [])
        if not isinstance(chunk_statuses, list) or any(not isinstance(s, str) for s in chunk_statuses):
            raise DataError("Invalid Earth Engine product status metadata")
        statuses.update(chunk_statuses)
        chunks.append({"start_utc": cursor.isoformat(), "end_utc": stop.isoformat(),
                       "image_statuses": chunk_statuses})
        cursor = stop
    response = {
        "schema_version": 1, "provider": provider, "product": "satellite_observation",
        **spec, "unit": "mm/h", "interval": "starting_at_timestamp",
        "requested_latitude": latitude, "requested_longitude": longitude,
        "start_utc": start.isoformat(), "end_utc": end.isoformat(),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "sampling_crs": "EPSG:4326", "sampling_transform": GRID_TRANSFORM,
        "image_statuses": sorted(statuses), "chunks": chunks,
        "region": region or [["id", "longitude", "latitude", "time", *bands]],
    }
    normalize(response, provider)
    return response


def normalize(response, provider=None):
    """Validate getRegion rows and return rates indexed by interval start UTC.

    A null sample remains missing. Invalid/negative rates and duplicate source
    times are rejected instead of silently selecting a revision or adding it.
    """
    if not isinstance(response, dict):
        raise DataError("Expected a GEE rainfall response object")
    provider = provider or response.get("provider")
    spec = dataset_spec(provider)
    for name in ("collection", "band", "step_minutes"):
        if response.get(name) != spec[name]:
            raise DataError(f"GEE rainfall {name} does not match the selected provider")
    if response.get("provider") != provider or response.get("unit") != "mm/h":
        raise DataError("Unexpected GEE rainfall provider or unit")
    if response.get("interval") != "starting_at_timestamp":
        raise DataError("Expected source intervals beginning at the image timestamp")
    table = response.get("region")
    if not isinstance(table, list) or not table or not isinstance(table[0], list):
        raise DataError("Missing Earth Engine region table header")
    header = table[0]
    if (not all(isinstance(name, str) for name in header) or len(set(header)) != len(header)
            or not {"id", "longitude", "latitude", "time", spec["band"]} <= set(header)):
        raise DataError("Invalid Earth Engine region table header")
    step = timedelta(minutes=spec["step_minutes"])
    rows = {}
    for values in table[1:]:
        if not isinstance(values, list) or len(values) != len(header):
            raise DataError("Invalid Earth Engine region row length")
        values = dict(zip(header, values))
        milliseconds = _number(values["time"], "image timestamp")
        if milliseconds % (spec["step_minutes"] * 60000):
            raise DataError("Image timestamp does not match the source cadence")
        try:
            timestamp = datetime.fromtimestamp(milliseconds / 1000, timezone.utc)
        except (ValueError, OverflowError, OSError):
            raise DataError("Invalid image timestamp") from None
        if timestamp in rows:
            raise DataError("Duplicate GEE rainfall interval")
        rate = values[spec["band"]]
        if rate is not None and _number(rate, "precipitation rate") < 0:
            raise DataError("Negative precipitation rate")
        quality = values.get("gaugeQualityInfo")
        if quality is not None and _number(quality, "gauge quality") < 0:
            raise DataError("Negative gauge quality")
        latitude = _number(values["latitude"], "returned latitude")
        longitude = _number(values["longitude"], "returned longitude")
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise DataError("Returned latitude/longitude out of range")
        rows[timestamp] = {
            "interval_end": timestamp + step, "precipitation_rate_mm_h": rate,
            "precipitation_mm": None if rate is None else rate * spec["step_minutes"] / 60,
            "image_id": values["id"], "latitude": latitude, "longitude": longitude,
            "gauge_quality": quality,
        }
    return dict(sorted(rows.items()))


def rainfall_at(rows, at, duration_hours=1):
    """Integrate rates over [at-duration, at), requiring full non-null coverage.

    Partial source intervals assume a constant rate within that interval. This
    does not create independent minute-resolution observations from hourly data.
    """
    at = _utc(at)
    _number(duration_hours, "duration_hours")
    if duration_hours <= 0:
        raise ValueError("duration_hours must be positive")
    beginning = at - timedelta(hours=duration_hours)
    cursor, amount, partial = beginning, 0.0, False
    for start, row in sorted(rows.items()):
        start, end = _utc(start), _utc(row["interval_end"])
        if end <= start:
            raise DataError("Invalid precipitation interval")
        if end <= beginning or start >= at:
            continue
        left, right = max(start, beginning), min(end, at)
        if left > cursor:
            return None, "MISSING_RAIN_INTERVAL"
        if left < cursor:
            raise DataError("Overlapping precipitation intervals")
        rate = row["precipitation_rate_mm_h"]
        if rate is None:
            return None, "MISSING_RAIN_INTERVAL"
        if _number(rate, "precipitation rate") < 0:
            raise DataError("Negative precipitation rate")
        amount += rate * (right - left).total_seconds() / 3600
        partial |= left != start or right != end
        cursor = right
    if cursor < at:
        return None, "MISSING_RAIN_INTERVAL"
    return amount, "uniform_within_source_interval" if partial else "satellite_interval_total"
