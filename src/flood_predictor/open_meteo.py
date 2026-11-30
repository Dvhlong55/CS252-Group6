"""Small Open-Meteo client. Uses only the Python standard library."""

import json
import math
import time
from datetime import date, datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

RAIN_URL = "https://archive-api.open-meteo.com/v1/archive"
HISTORICAL_RAIN_MODEL = "ecmwf_ifs"
ENSEMBLE_RAIN_MODELS = ("ecmwf_ifs", "icon_seamless", "jma_seamless")
MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


class DataError(ValueError):
    """Provider response cannot be interpreted using the declared schema."""


def date_chunks(start: date, end: date, days: int = 31):
    """Inclusive, non-overlapping windows."""
    if start > end or days < 1:
        raise ValueError("Invalid date range or chunk size")
    while start <= end:
        stop = min(start + timedelta(days=days - 1), end)
        yield start, stop
        start = stop + timedelta(days=1)


def request_url(source, latitude, longitude, start, end, *, models=None):
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Latitude/longitude out of range")
    params = dict(latitude=latitude, longitude=longitude,
                  start_date=start.isoformat(), end_date=end.isoformat(),
                  timezone="GMT", timeformat="iso8601")
    if source == "rain":
        endpoint = RAIN_URL
        model_val = models if models is not None else HISTORICAL_RAIN_MODEL
        if isinstance(model_val, (list, tuple, set)):
            model_str = ",".join(model_val)
        else:
            model_str = str(model_val)
        params.update(hourly="precipitation,rain", precipitation_unit="mm",
                      models=model_str)
    elif source == "marine":
        endpoint = MARINE_URL
        params.update(hourly="sea_level_height_msl", length_unit="metric",
                      cell_selection="sea")
    else:
        raise ValueError(f"Unknown source: {source}")
    return endpoint + "?" + urlencode(params)


def precipitation_forecast_url(latitude, longitude, *, models=None):
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Latitude/longitude out of range")
    params = {
        "latitude": latitude, "longitude": longitude, "hourly": "precipitation",
        "precipitation_unit": "mm", "timezone": "GMT", "past_days": 1,
        "forecast_days": 3,
    }
    if models is not None:
        params["models"] = ",".join(models) if isinstance(models, (list, tuple, set)) else str(models)
    return FORECAST_URL + "?" + urlencode(params)


def multi_location_forecast_url(locations, *, models=None):
    """Build a single batched Open-Meteo forecast URL for multiple ``(lat, lon)`` points."""
    if not locations:
        raise ValueError("locations must be non-empty")
    lats, lons = [], []
    for item in locations:
        if len(item) == 3:
            _, lat, lon = item
        else:
            lat, lon = item
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("Latitude/longitude out of range")
        lats.append(f"{float(lat):.6f}")
        lons.append(f"{float(lon):.6f}")
    params = {
        "latitude": ",".join(lats),
        "longitude": ",".join(lons),
        "hourly": "precipitation",
        "precipitation_unit": "mm",
        "timezone": "GMT",
        "past_days": 1,
        "forecast_days": 3,
    }
    if models is not None:
        params["models"] = ",".join(models) if isinstance(models, (list, tuple, set)) else str(models)
    return FORECAST_URL + "?" + urlencode(params)


def fetch_multi_json(url, *, timeout=30, attempts=3, opener=urlopen, sleep=time.sleep, on_attempt=None):
    """Fetch a single- or multi-location Open-Meteo JSON response as a list of dicts."""
    if timeout <= 0 or attempts < 1:
        raise ValueError("Timeout and attempts must be positive")
    for attempt in range(attempts):
        try:
            request = Request(url, headers={"User-Agent": "CS252-Group6/0.1"})
            if on_attempt:
                on_attempt()
            with opener(request, timeout=timeout) as response:
                data = json.load(response)
            if isinstance(data, dict):
                if data.get("error"):
                    raise DataError(str(data.get("reason", "Open-Meteo error")))
                return [data]
            if isinstance(data, list) and data and all(isinstance(item, dict) for item in data):
                for item in data:
                    if item.get("error"):
                        raise DataError(str(item.get("reason", "Open-Meteo error")))
                return data
            raise DataError("Expected a JSON object or non-empty list of location objects")
        except HTTPError as exc:
            reason = exc.read().decode("utf-8", errors="replace")[:1000]
            if exc.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise DataError(f"HTTP {exc.code}: {reason}") from exc
            retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
            wait = min(float(retry_after), 60) if retry_after.isdigit() else 2 ** attempt
        except (URLError, TimeoutError, ConnectionError) as exc:
            if attempt == attempts - 1:
                raise DataError(f"Network request failed: {exc}") from exc
            wait = 2 ** attempt
        sleep(wait)


def normalize_multi(data, source="forecast"):
    """Normalize a list of Open-Meteo location payloads into per-location UTC dicts."""
    items = [data] if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
        raise DataError("Expected non-empty multi-location response")
    return [normalize(item, source) for item in items]


def fetch_json(url, *, timeout=30, attempts=3, opener=urlopen, sleep=time.sleep, on_attempt=None):
    """Retry transient failures only; keep provider errors useful to the caller."""
    if timeout <= 0 or attempts < 1:
        raise ValueError("Timeout and attempts must be positive")
    for attempt in range(attempts):
        try:
            request = Request(url, headers={"User-Agent": "CS252-Group6/0.1"})
            if on_attempt:
                on_attempt()
            with opener(request, timeout=timeout) as response:
                data = json.load(response)
            if not isinstance(data, dict):
                raise DataError("Expected a single-location JSON object")
            if data.get("error"):
                raise DataError(str(data.get("reason", "Open-Meteo error")))
            return data
        except HTTPError as exc:
            reason = exc.read().decode("utf-8", errors="replace")[:1000]
            if exc.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise DataError(f"HTTP {exc.code}: {reason}") from exc
            # Bound Retry-After to avoid an unexpectedly long unattended pause.
            retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
            wait = min(float(retry_after), 60) if retry_after.isdigit() else 2 ** attempt
        except (URLError, TimeoutError, ConnectionError) as exc:
            if attempt == attempts - 1:
                raise DataError(f"Network request failed: {exc}") from exc
            wait = 2 ** attempt
        sleep(wait)


def normalize(data, source):
    """Map hourly data to UTC keys. Missing is None, never zero.

    When multiple model variables are present for precipitation/rain, takes
    the ensemble maximum across non-null values for each hour.
    """
    if source not in ("rain", "forecast", "marine"):
        raise ValueError(f"Unknown source: {source}")
    if data.get("utc_offset_seconds") != 0:
        raise DataError("Expected UTC response (utc_offset_seconds=0)")
    hourly, units = data.get("hourly", {}), data.get("hourly_units", {})
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        raise DataError("Missing/empty hourly.time")

    if source in ("rain", "forecast"):
        precip_keys = [k for k in hourly if k == "precipitation" or k.startswith("precipitation_")]
        if not precip_keys:
            raise DataError("Missing precipitation in hourly response")
        for k in precip_keys:
            if units.get(k) != "mm":
                raise DataError(f"Unexpected unit for {k}: {units.get(k)}")
            if not isinstance(hourly.get(k), list) or len(hourly[k]) != len(times):
                raise DataError(f"Length mismatch for {k}")

        rain_keys = []
        if source == "rain":
            rain_keys = [k for k in hourly if k == "rain" or k.startswith("rain_")]
            if not rain_keys:
                raise DataError("Missing rain in hourly response")
            for k in rain_keys:
                if units.get(k) != "mm":
                    raise DataError(f"Unexpected unit for {k}: {units.get(k)}")
                if not isinstance(hourly.get(k), list) or len(hourly[k]) != len(times):
                    raise DataError(f"Length mismatch for {k}")
    else:  # marine
        if units.get("sea_level_height_msl") != "m":
            raise DataError(f"Unexpected unit for sea_level_height_msl: {units.get('sea_level_height_msl')}")
        if not isinstance(hourly.get("sea_level_height_msl"), list) or len(hourly["sea_level_height_msl"]) != len(times):
            raise DataError("Length mismatch for sea_level_height_msl")

    rows = {}
    for index, value in enumerate(times):
        timestamp = datetime.fromisoformat(value)
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        timestamp = timestamp.astimezone(timezone.utc)
        if timestamp.minute or timestamp.second or timestamp.microsecond:
            raise DataError("Expected timestamps on the hourly grid")
        if timestamp in rows:
            raise DataError("Duplicate hourly timestamp")

        if source in ("rain", "forecast"):
            p_nums = []
            for k in precip_keys:
                num = hourly[k][index]
                if num is not None:
                    if isinstance(num, bool) or not isinstance(num, (float, int)) or not math.isfinite(num):
                        raise DataError(f"Invalid value for {k}")
                    if num < 0:
                        raise DataError("Negative precipitation")
                    p_nums.append(float(num))
            p_val = max(p_nums) if p_nums else None

            row = {"precipitation_mm": p_val}
            if source == "rain":
                r_nums = []
                for k in rain_keys:
                    num = hourly[k][index]
                    if num is not None:
                        if isinstance(num, bool) or not isinstance(num, (float, int)) or not math.isfinite(num):
                            raise DataError(f"Invalid value for {k}")
                        if num < 0:
                            raise DataError("Negative precipitation")
                        r_nums.append(float(num))
                row["rain_mm"] = max(r_nums) if r_nums else None
        else:
            number = hourly["sea_level_height_msl"][index]
            if number is not None:
                if isinstance(number, bool) or not isinstance(number, (float, int)) or not math.isfinite(number):
                    raise DataError("Invalid value for sea_level_height_msl")
            row = {"sea_level_height_msl_m": number}

        rows[timestamp] = row
    return rows
