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


_SUPPORTED_TIMESTEPS = {"1h": 60, "15m": 15, "5m": 5}


def normalize(data, *, expected_timestep="1h"):
    """Normalize Tomorrow.io rainAccumulation timeline (1h default, or 15m/5m nowcast).

    https://docs.tomorrow.io/reference/data-layers-core
    For ``1h``, enforces exact hourly timestamps. For ``15m`` or ``5m`` nowcasts,
    aggregates complete sub-hourly buckets to hourly totals (missing any sub-step
    keeps that hour as ``None``) and preserves sub-hourly rates when requested.
    """
    if expected_timestep not in _SUPPORTED_TIMESTEPS:
        raise ValueError(f"Unsupported Tomorrow.io timestep: {expected_timestep}")
    step_minutes = _SUPPORTED_TIMESTEPS[expected_timestep]
    try:
        timelines = data["data"]["timelines"]
        if len(timelines) != 1 or timelines[0]["timestep"] != expected_timestep:
            if expected_timestep == "1h":
                raise DataError("Expected one Tomorrow.io hourly timeline")
            raise DataError(f"Expected one Tomorrow.io {expected_timestep} timeline")
        intervals = timelines[0]["intervals"]
        times, amounts = [], []
        for interval in intervals:
            times.append(_utc(interval["startTime"]).isoformat())
            # A missing field is unavailable, even if intensity/probability exists.
            amounts.append(interval["values"].get("rainAccumulation"))
    except (KeyError, TypeError, AttributeError) as exc:
        raise DataError("Invalid Tomorrow.io timeline structure") from exc
    if expected_timestep == "1h":
        return normalize_hourly({
            "utc_offset_seconds": 0, "hourly_units": {"precipitation": "mm"},
            "hourly": {"time": times, "precipitation": amounts},
        }, "forecast")
    # Sub-hourly nowcast (15m / 5m): validate cadence and aggregate complete hours.
    seen = set()
    by_hour: dict[datetime, list[float | None]] = {}
    slots_per_hour = 60 // step_minutes
    for raw_t, amt in zip(times, amounts):
        ts = _utc(raw_t)
        if ts.second or ts.microsecond or ts.minute % step_minutes:
            raise DataError(f"Expected timestamps on the {expected_timestep} grid")
        if ts in seen:
            raise DataError("Duplicate sub-hourly timestamp")
        seen.add(ts)
        if amt is not None:
            if isinstance(amt, bool) or not isinstance(amt, (int, float)) or amt < 0:
                raise DataError("Invalid rainAccumulation value")
            amt = float(amt)
        # Timestamps mark interval end: minute 00 belongs to current hour end;
        # minutes 15/30/45 belong to the next whole hour end.
        hour_end = ts if ts.minute == 0 else (ts.replace(minute=0) + timedelta(hours=1))
        by_hour.setdefault(hour_end, []).append(amt)
    rows = {}
    for hour_end in sorted(by_hour):
        vals = by_hour[hour_end]
        if len(vals) == slots_per_hour and all(v is not None for v in vals):
            rows[hour_end] = {"precipitation_mm": round(sum(vals), 6)}
        else:
            rows[hour_end] = {"precipitation_mm": None}
    return rows


def capture_rain(latitude, longitude, directory, *, api_key=None, fetcher=None, timestep="1h"):
    _number("latitude", latitude)
    _number("longitude", longitude)
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Latitude/longitude out of range")
    if timestep not in _SUPPORTED_TIMESTEPS:
        raise ValueError(f"Unsupported Tomorrow.io timestep: {timestep}")
    hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    horizon_hours = 72 if timestep == "1h" else 6
    # Stay inside the six-hour recent-history allowance even between whole hours.
    params = {"location": [latitude, longitude], "fields": ["rainAccumulation"],
              "timesteps": [timestep], "units": "metric", "timezone": "UTC",
              "startTime": (hour - timedelta(hours=5)).isoformat(),
              "endTime": (hour + timedelta(hours=horizon_hours)).isoformat()}
    raw = (fetcher or fetch_json)(params, api_key=api_key)
    available_at = datetime.now(timezone.utc).isoformat()
    rows = normalize(raw, expected_timestep=timestep)
    if not any(row["precipitation_mm"] is not None for row in rows.values()):
        raise DataError("Tomorrow.io returned no rainAccumulation values; check field access")
    record = {
        "provider": "tomorrow-io", "product": "forecast", "model": "tomorrow_timelines",
        "timestep": timestep,
        "available_at": available_at, "url": TIMELINES_URL, "request": params,
        "rain_variable": "rainAccumulation", "rain_unit": "mm",
        "rain_interval": "preceding_hour", "requested_latitude": latitude,
        "requested_longitude": longitude, "response_sha256": fingerprint(raw), "response": raw,
    }
    path = Path(directory) / f"{fingerprint(record)}.json"
    atomic_json(path, record)
    return path
