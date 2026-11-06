"""Tomorrow.io hourly liquid-rain forecasts from the Timelines API."""

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .area_config import atomic_json, fingerprint
from .open_meteo import DataError
from .open_meteo import normalize as normalize_hourly
from .water_depth import _number, _utc

TIMELINES_URL = "https://api.tomorrow.io/v4/timelines"


def fetch_json(params, *, api_key=None, timeout=30, attempts=3, opener=urlopen, sleep=time.sleep):
    """Keep credentials in the transport only and redact provider error responses."""
    key = api_key if api_key is not None else os.environ.get("TOMORROW_API_KEY", "")
    if not isinstance(key, str) or not key.strip():
        raise DataError("Set TOMORROW_API_KEY before downloading Tomorrow.io forecasts")
    if timeout <= 0 or attempts < 1:
        raise ValueError("Timeout and attempts must be positive")
    url = TIMELINES_URL + "?" + urlencode({"apikey": key.strip()})
    request = Request(url, data=json.dumps(params, allow_nan=False).encode("utf-8"),
                      headers={"Content-Type": "application/json", "Accept": "application/json",
                               "User-Agent": "CS252-Group6/0.1"}, method="POST")
    for attempt in range(attempts):
        try:
            with opener(request, timeout=timeout) as response:
                data = json.load(response)
            if not isinstance(data, dict) or data.get("code") or data.get("error"):
                raise DataError("Tomorrow.io returned an invalid response or API error")
            return data
        except HTTPError as exc:
            status = exc.code
            retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
            exc.close()
            if status not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise DataError(f"Tomorrow.io HTTP {status}; check API key, plan and quota") from None
            delay = min(float(retry_after), 60) if retry_after.isdigit() else 2 ** attempt
        except (URLError, TimeoutError, ConnectionError):
            if attempt == attempts - 1:
                raise DataError("Tomorrow.io network request failed") from None
            delay = 2 ** attempt
        except (json.JSONDecodeError, UnicodeError):
            raise DataError("Tomorrow.io returned invalid JSON") from None
        sleep(delay)


def normalize(data):
    """rainAccumulation is mm over the preceding hour at each timestamp.

    https://docs.tomorrow.io/reference/data-layers-core
    The request always specifies metric units and a one-hour timestep.
    """
    try:
        timelines = data["data"]["timelines"]
        if len(timelines) != 1 or timelines[0]["timestep"] != "1h":
            raise DataError("Expected one Tomorrow.io hourly timeline")
        intervals = timelines[0]["intervals"]
        times, amounts = [], []
        for interval in intervals:
            times.append(_utc(interval["startTime"]).isoformat())
            # A missing field is unavailable, even if intensity/probability exists.
            amounts.append(interval["values"].get("rainAccumulation"))
    except (KeyError, TypeError, AttributeError) as exc:
        raise DataError("Invalid Tomorrow.io timeline structure") from exc
    return normalize_hourly({
        "utc_offset_seconds": 0, "hourly_units": {"precipitation": "mm"},
        "hourly": {"time": times, "precipitation": amounts},
    }, "forecast")


def capture_rain(latitude, longitude, directory, *, api_key=None, fetcher=None):
    _number("latitude", latitude)
    _number("longitude", longitude)
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Latitude/longitude out of range")
    hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    # Stay inside the six-hour recent-history allowance even between whole hours.
    params = {"location": [latitude, longitude], "fields": ["rainAccumulation"],
              "timesteps": ["1h"], "units": "metric", "timezone": "UTC",
              "startTime": (hour - timedelta(hours=5)).isoformat(),
              "endTime": (hour + timedelta(hours=72)).isoformat()}
    raw = (fetcher or fetch_json)(params, api_key=api_key)
    available_at = datetime.now(timezone.utc).isoformat()
    rows = normalize(raw)
    if not any(row["precipitation_mm"] is not None for row in rows.values()):
        raise DataError("Tomorrow.io returned no rainAccumulation values; check field access")
    record = {
        "provider": "tomorrow-io", "product": "forecast", "model": "tomorrow_timelines",
        "available_at": available_at, "url": TIMELINES_URL, "request": params,
        "rain_variable": "rainAccumulation", "rain_unit": "mm",
        "rain_interval": "preceding_hour", "requested_latitude": latitude,
        "requested_longitude": longitude, "response_sha256": fingerprint(raw), "response": raw,
    }
    path = Path(directory) / f"{fingerprint(record)}.json"
    atomic_json(path, record)
    return path
