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


def request_url(source, latitude, longitude, start, end):
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Latitude/longitude out of range")
    params = dict(latitude=latitude, longitude=longitude,
                  start_date=start.isoformat(), end_date=end.isoformat(),
                  timezone="GMT", timeformat="iso8601")
    if source == "rain":
        endpoint = RAIN_URL
        params.update(hourly="precipitation,rain", precipitation_unit="mm",
                      models=HISTORICAL_RAIN_MODEL)
    elif source == "marine":
        endpoint = MARINE_URL
        params.update(hourly="sea_level_height_msl", length_unit="metric",
                      cell_selection="sea")
    else:
        raise ValueError(f"Unknown source: {source}")
    return endpoint + "?" + urlencode(params)


def precipitation_forecast_url(latitude, longitude):
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Latitude/longitude out of range")
    return FORECAST_URL + "?" + urlencode({
        "latitude": latitude, "longitude": longitude, "hourly": "precipitation",
        "precipitation_unit": "mm", "timezone": "GMT", "past_days": 1,
        "forecast_days": 3,
    })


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
    """Map hourly data to UTC keys. Missing is None, never zero."""
    specs = {
        "rain": {"precipitation": ("precipitation_mm", "mm"), "rain": ("rain_mm", "mm")},
        "forecast": {"precipitation": ("precipitation_mm", "mm")},
        "marine": {"sea_level_height_msl": ("sea_level_height_msl_m", "m")},
    }[source]
    if data.get("utc_offset_seconds") != 0:
        raise DataError("Expected UTC response (utc_offset_seconds=0)")
    hourly, units = data.get("hourly", {}), data.get("hourly_units", {})
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        raise DataError("Missing/empty hourly.time")
    for variable, (_, expected_unit) in specs.items():
        if units.get(variable) != expected_unit:
            raise DataError(f"Unexpected unit for {variable}: {units.get(variable)}")
        if not isinstance(hourly.get(variable), list) or len(hourly[variable]) != len(times):
            raise DataError(f"Length mismatch for {variable}")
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
        row = {}
        for variable, (column, _) in specs.items():
            number = hourly[variable][index]
            if number is not None:
                if isinstance(number, bool) or not isinstance(number, (float, int)) or not math.isfinite(number):
                    raise DataError(f"Invalid value for {variable}")
                if source in ("rain", "forecast") and number < 0:
                    raise DataError("Negative precipitation")
            row[column] = number
        rows[timestamp] = row
    return rows
