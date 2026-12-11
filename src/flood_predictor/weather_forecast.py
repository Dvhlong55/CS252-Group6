"""7-day 3-hour interval weather forecast for Binh Thanh backed by Open-Meteo + Phu An tide."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import math
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from .area_config import atomic_json, fingerprint, load_area_config, read_json, resolve_area_config_path
from .open_meteo import DataError, FORECAST_URL, fetch_json

VN_TZ = timezone(timedelta(hours=7))
_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WEATHER_FORECAST_DIR = _REPO_ROOT / "data/flood/weather_forecasts"
DEFAULT_TIDE_MODEL_PATH = _REPO_ROOT / "data/flood/phu_an_2022/calibrated/model.json"
BINH_THANH_DEFAULT_LOCATION: tuple[float, float] = (10.8118, 106.7160)

HOURLY_VARIABLES: tuple[str, ...] = (
    "temperature_2m",
    "apparent_temperature",
    "relative_humidity_2m",
    "precipitation",
    "precipitation_probability",
    "weather_code",
    "wind_speed_10m",
    "cloud_cover",
    "uv_index",
    "is_day",
)

DAILY_VARIABLES: tuple[str, ...] = (
    "weather_code",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "precipitation_probability_max",
    "wind_speed_10m_max",
    "sunrise",
    "sunset",
)

CURRENT_VARIABLES: tuple[str, ...] = (
    "temperature_2m",
    "apparent_temperature",
    "relative_humidity_2m",
    "precipitation",
    "weather_code",
    "wind_speed_10m",
    "is_day",
)

# WMO weather interpretation codes -> severity (higher wins in 3h aggregation), icon key, VI/EN labels.
WMO_WEATHER_MAP: dict[int, tuple[int, str, str, str]] = {
    0: (0, "clear", "Trời quang", "Clear sky"),
    1: (1, "mainly_clear", "Ít mây", "Mainly clear"),
    2: (2, "partly_cloudy", "Có mây rải rác", "Partly cloudy"),
    3: (3, "overcast", "Nhiều mây", "Overcast"),
    45: (4, "fog", "Sương mù", "Fog"),
    48: (5, "fog", "Sương mù dày", "Depositing rime fog"),
    51: (10, "drizzle", "Mưa phùn nhẹ", "Light drizzle"),
    53: (11, "drizzle", "Mưa phùn vừa", "Moderate drizzle"),
    55: (12, "drizzle", "Mưa phùn dày", "Dense drizzle"),
    56: (13, "drizzle", "Mưa phùn lạnh", "Light freezing drizzle"),
    57: (14, "drizzle", "Mưa phùn lạnh dày", "Dense freezing drizzle"),
    61: (20, "rain_light", "Mưa nhẹ", "Slight rain"),
    63: (30, "rain_mod", "Mưa vừa", "Moderate rain"),
    65: (40, "rain_heavy", "Mưa to", "Heavy rain"),
    66: (25, "rain_light", "Mưa lạnh nhẹ", "Light freezing rain"),
    67: (41, "rain_heavy", "Mưa lạnh to", "Heavy freezing rain"),
    71: (20, "rain_light", "Tuyết nhẹ", "Slight snow"),
    73: (30, "rain_mod", "Tuyết vừa", "Moderate snow"),
    75: (40, "rain_heavy", "Tuyết dày", "Heavy snow"),
    77: (22, "rain_light", "Hạt tuyết", "Snow grains"),
    80: (24, "rain_light", "Mưa rào nhẹ", "Slight rain showers"),
    81: (34, "rain_mod", "Mưa rào vừa", "Moderate rain showers"),
    82: (45, "rain_heavy", "Mưa rào rất to", "Violent rain showers"),
    85: (24, "rain_light", "Mưa tuyết nhẹ", "Slight snow showers"),
    86: (40, "rain_heavy", "Mưa tuyết dày", "Heavy snow showers"),
    95: (50, "thunderstorm", "Mưa dông", "Thunderstorm"),
    96: (55, "thunderstorm", "Mưa dông kèm mưa đá", "Thunderstorm with hail"),
    99: (60, "thunderstorm", "Mưa dông mạnh kèm đá", "Severe thunderstorm"),
}

_WEEKDAY_VI = ("Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật")
_WEEKDAY_VI_SHORT = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")
_WEEKDAY_EN = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _finite_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _safe_int(val: Any) -> int | None:
    num = _finite_float(val)
    return int(round(num)) if num is not None else None


def _round_opt(val: float | None, digits: int = 1) -> float | None:
    if val is None or not math.isfinite(val):
        return None
    return round(val, digits)


def load_binh_thanh_location(config_path: str | Path | None = None) -> tuple[float, float]:
    """Resolve Binh Thanh representative forecast coordinate from configs/areas/binh_thanh_m2.json."""
    try:
        path = Path(config_path) if config_path is not None else resolve_area_config_path("binh_thanh", road_source="m2")
        cfg = load_area_config(path)
        loc = cfg.get("forecast_location")
        if isinstance(loc, dict):
            lat = _finite_float(loc.get("latitude"))
            lon = _finite_float(loc.get("longitude"))
            if lat is not None and lon is not None and -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
                return (lat, lon)
    except Exception:
        pass
    return BINH_THANH_DEFAULT_LOCATION


def resolve_wmo_weather(code: int | None, *, is_day: bool = True) -> dict[str, Any]:
    """Map numeric WMO weather code to icon key, severity, and VI/EN labels."""
    if code is None:
        return {
            "weather_code": None,
            "severity": -1,
            "icon": "partly_cloudy_day" if is_day else "partly_cloudy_night",
            "label_vi": "Chưa có dữ liệu",
            "label_en": "Unavailable",
        }
    sev, base_icon, label_vi, label_en = WMO_WEATHER_MAP.get(
        int(code), (2, "partly_cloudy", "Có mây", "Cloudy")
    )
    if base_icon in ("clear", "mainly_clear", "partly_cloudy"):
        icon = f"{base_icon}_{'day' if is_day else 'night'}"
    else:
        icon = base_icon
    return {
        "weather_code": int(code),
        "severity": sev,
        "icon": icon,
        "label_vi": label_vi,
        "label_en": label_en,
    }


def classify_flood_risk(
    rain_3h_mm: float | None,
    max_hourly_rain_mm: float | None,
    tide_m: float | None,
) -> str:
    """Classify local Binh Thanh flood risk from combined 3h rainfall & Phu An tide level.

    Thresholds align with configs/areas/binh_thanh_m2.json:
    - tide_choke_threshold_m = 1.32 m (drainage begins choking)
    - tide_full_block_m = 1.60 m (Alert Level III, gravity drainage blocked)
    - low_tide_capacity_mm_h = 27.5 mm/h
    """
    r3 = rain_3h_mm if (rain_3h_mm is not None and math.isfinite(rain_3h_mm)) else 0.0
    r1 = max_hourly_rain_mm if (max_hourly_rain_mm is not None and math.isfinite(max_hourly_rain_mm)) else 0.0
    tide = tide_m if (tide_m is not None and math.isfinite(tide_m)) else None

    if r3 >= 35.0 or r1 >= 25.0:
        return "HIGH"
    if tide is not None:
        if tide >= 1.68:
            return "HIGH"
        if tide >= 1.60 and (r3 >= 2.0 or r1 >= 1.5):
            return "HIGH"
        if tide >= 1.45 and (r3 >= 15.0 or r1 >= 10.0):
            return "HIGH"
        if tide >= 1.50:
            return "MODERATE"
        if tide >= 1.32 and (r3 >= 5.0 or r1 >= 3.0):
            return "MODERATE"
    if r3 >= 12.0 or r1 >= 8.0:
        return "MODERATE"
    return "LOW"


def weather_forecast_url(
    latitude: float,
    longitude: float,
    *,
    forecast_days: int = 7,
    tz_name: str = "Asia/Ho_Chi_Minh",
) -> str:
    """Build an Open-Meteo 7-day forecast URL with hourly, daily, and current variables."""
    if not (-90.0 <= float(latitude) <= 90.0 and -180.0 <= float(longitude) <= 180.0):
        raise ValueError("Latitude/longitude out of range")
    days_int = int(forecast_days)
    if days_int < 1 or days_int > 16:
        raise ValueError("forecast_days must be between 1 and 16")
    params = {
        "latitude": f"{float(latitude):.4f}",
        "longitude": f"{float(longitude):.4f}",
        "hourly": ",".join(HOURLY_VARIABLES),
        "daily": ",".join(DAILY_VARIABLES),
        "current": ",".join(CURRENT_VARIABLES),
        "precipitation_unit": "mm",
        "wind_speed_unit": "kmh",
        "temperature_unit": "celsius",
        "timezone": tz_name,
        "forecast_days": days_int,
    }
    return FORECAST_URL + "?" + urlencode(params)


def _parse_local_iso(ts_str: str) -> datetime:
    dt = datetime.fromisoformat(ts_str)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=VN_TZ)
    return dt.astimezone(VN_TZ)


def _predict_tides_for_datetimes(tide_model: Any, dts_local: list[datetime]) -> list[float | None]:
    if tide_model is None or not dts_local:
        return [None] * len(dts_local)
    try:
        utc_times = [dt.astimezone(timezone.utc) for dt in dts_local]
        preds = tide_model.predict(utc_times)
        out: list[float | None] = []
        for val in preds:
            num = _finite_float(val)
            out.append(round(num, 2) if num is not None else None)
        return out
    except Exception:
        return [None] * len(dts_local)


def aggregate_weather_forecast(
    raw_payload: dict[str, Any],
    *,
    days: int = 7,
    step_hours: int = 3,
    tide_model: Any = None,
    now_vn: datetime | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    freshness: str = "LIVE",
    fetched_at: datetime | None = None,
    fallback_reason: str | None = None,
) -> dict[str, Any]:
    """Normalize an Open-Meteo forecast JSON into a 7-day, 3-hour (or 1-hour) structured response."""
    if not isinstance(raw_payload, dict):
        raise DataError("Expected JSON object from Open-Meteo")
    if step_hours not in (1, 3):
        raise ValueError("step_hours must be 1 or 3")
    if days < 1 or days > 7:
        raise ValueError("days must be between 1 and 7")

    hourly = raw_payload.get("hourly")
    if not isinstance(hourly, dict):
        raise DataError("Missing hourly block in Open-Meteo response")
    raw_times = hourly.get("time")
    if not isinstance(raw_times, list) or not raw_times:
        raise DataError("Missing or empty hourly.time in Open-Meteo response")

    n_hours = len(raw_times)
    parsed_dts: list[datetime] = []
    for raw_t in raw_times:
        try:
            parsed_dts.append(_parse_local_iso(str(raw_t)))
        except (TypeError, ValueError) as exc:
            raise DataError(f"Invalid hourly timestamp: {raw_t!r}") from exc

    def _series(name: str) -> list[Any]:
        arr = hourly.get(name)
        if isinstance(arr, list) and len(arr) == n_hours:
            return arr
        return [None] * n_hours

    s_temp = _series("temperature_2m")
    s_app = _series("apparent_temperature")
    s_hum = _series("relative_humidity_2m")
    s_precip = _series("precipitation")
    s_prob = _series("precipitation_probability")
    s_wmo = _series("weather_code")
    s_wind = _series("wind_speed_10m")
    s_cloud = _series("cloud_cover")
    s_uv = _series("uv_index")
    s_is_day = _series("is_day")

    # Batch-predict Phu An tide for all hourly timestamps in one fast call
    hourly_tides = _predict_tides_for_datetimes(tide_model, parsed_dts)

    # Index daily summary if provided
    daily_raw = raw_payload.get("daily") if isinstance(raw_payload.get("daily"), dict) else {}
    daily_by_date: dict[str, dict[str, Any]] = {}
    daily_times = daily_raw.get("time") if isinstance(daily_raw.get("time"), list) else []
    for idx, d_str in enumerate(daily_times):
        key = str(d_str)[:10]
        entry: dict[str, Any] = {}
        for var in DAILY_VARIABLES:
            arr = daily_raw.get(var)
            if isinstance(arr, list) and idx < len(arr):
                entry[var] = arr[idx]
        daily_by_date[key] = entry

    now_local = (now_vn.astimezone(VN_TZ) if (now_vn and now_vn.tzinfo) else (now_vn.replace(tzinfo=VN_TZ) if now_vn else datetime.now(VN_TZ)))
    today_date = now_local.date()
    current_slot_hour = (now_local.hour // step_hours) * step_hours

    # Group hourly indices by (date_str, slot_start_hour)
    grouped: dict[str, dict[int, list[int]]] = {}
    ordered_dates: list[str] = []
    for idx, dt in enumerate(parsed_dts):
        d_key = dt.date().isoformat()
        if d_key not in grouped:
            grouped[d_key] = {}
            ordered_dates.append(d_key)
        slot_h = (dt.hour // step_hours) * step_hours
        grouped[d_key].setdefault(slot_h, []).append(idx)

    selected_dates = ordered_dates[:days]
    risk_rank = {"LOW": 0, "MODERATE": 1, "HIGH": 2}

    days_out: list[dict[str, Any]] = []
    for d_key in selected_dates:
        d_obj = date.fromisoformat(d_key)
        wd = d_obj.weekday()
        slot_map = grouped[d_key]
        slots_out: list[dict[str, Any]] = []

        day_temps: list[float] = []
        day_rains: list[float] = []
        day_probs: list[int] = []
        day_tides: list[float] = []
        day_worst_wmo: tuple[int, int] | None = None  # (severity, code)
        day_risk = "LOW"

        for slot_h in range(0, 24, step_hours):
            indices = slot_map.get(slot_h, [])
            if not indices:
                continue

            temps = [v for v in (_finite_float(s_temp[i]) for i in indices) if v is not None]
            apps = [v for v in (_finite_float(s_app[i]) for i in indices) if v is not None]
            hums = [v for v in (_finite_float(s_hum[i]) for i in indices) if v is not None]
            rains = [max(0.0, v) for v in (_finite_float(s_precip[i]) for i in indices) if v is not None]
            probs = [max(0, min(100, v)) for v in (_safe_int(s_prob[i]) for i in indices) if v is not None]
            winds = [max(0.0, v) for v in (_finite_float(s_wind[i]) for i in indices) if v is not None]
            clouds = [max(0.0, min(100.0, v)) for v in (_finite_float(s_cloud[i]) for i in indices) if v is not None]
            uvs = [max(0.0, v) for v in (_finite_float(s_uv[i]) for i in indices) if v is not None]
            tides = [hourly_tides[i] for i in indices if hourly_tides[i] is not None]

            # Choose representative day/night flag for the 3h block
            day_flags = [_safe_int(s_is_day[i]) for i in indices if _safe_int(s_is_day[i]) is not None]
            if day_flags:
                is_day_slot = sum(day_flags) >= (len(day_flags) / 2.0)
            else:
                is_day_slot = 6 <= slot_h < 18

            # Choose worst (most severe) WMO code within the 3-hour block
            best_wmo_code: int | None = None
            best_wmo_sev = -1
            for i in indices:
                c = _safe_int(s_wmo[i])
                if c is None:
                    continue
                sev = WMO_WEATHER_MAP.get(c, (2, "", "", ""))[0]
                if sev > best_wmo_sev:
                    best_wmo_sev = sev
                    best_wmo_code = c

            wmo_info = resolve_wmo_weather(best_wmo_code, is_day=is_day_slot)
            if best_wmo_code is not None:
                if day_worst_wmo is None or best_wmo_sev > day_worst_wmo[0]:
                    day_worst_wmo = (best_wmo_sev, best_wmo_code)

            temp_avg = _round_opt(sum(temps) / len(temps), 1) if temps else None
            app_avg = _round_opt(sum(apps) / len(apps), 1) if apps else None
            hum_avg = int(round(sum(hums) / len(hums))) if hums else None
            rain_sum = _round_opt(sum(rains), 1) if rains else None
            rain_max_1h = _round_opt(max(rains), 1) if rains else None
            prob_max = max(probs) if probs else None
            wind_avg = _round_opt(sum(winds) / len(winds), 1) if winds else None
            cloud_avg = int(round(sum(clouds) / len(clouds))) if clouds else None
            uv_max = _round_opt(max(uvs), 1) if uvs else None
            tide_max = _round_opt(max(tides), 2) if tides else None

            slot_risk = classify_flood_risk(rain_sum, rain_max_1h, tide_max)
            if risk_rank[slot_risk] > risk_rank[day_risk]:
                day_risk = slot_risk

            day_temps.extend(temps)
            if rain_sum is not None:
                day_rains.append(rain_sum)
            if prob_max is not None:
                day_probs.append(prob_max)
            if tide_max is not None:
                day_tides.append(tide_max)

            end_h = slot_h + step_hours
            time_start = f"{slot_h:02d}:00"
            time_end = "24:00" if end_h == 24 else f"{end_h:02d}:00"

            slots_out.append(
                {
                    "time_start": time_start,
                    "time_end": time_end,
                    "datetime_local": f"{d_key}T{time_start}",
                    "hour_start": slot_h,
                    "is_current_slot": bool(d_obj == today_date and slot_h == current_slot_hour),
                    "is_day": bool(is_day_slot),
                    "temperature_c": temp_avg,
                    "temp_min_c": _round_opt(min(temps), 1) if temps else None,
                    "temp_max_c": _round_opt(max(temps), 1) if temps else None,
                    "apparent_temperature_c": app_avg,
                    "humidity_pct": hum_avg,
                    "precipitation_mm": rain_sum,
                    "max_hourly_rain_mm": rain_max_1h,
                    "precipitation_probability_pct": prob_max,
                    "wind_speed_kmh": wind_avg,
                    "cloud_cover_pct": cloud_avg,
                    "uv_index": uv_max,
                    "weather_code": wmo_info["weather_code"],
                    "icon": wmo_info["icon"],
                    "label_vi": wmo_info["label_vi"],
                    "label_en": wmo_info["label_en"],
                    "tide_phu_an_m": tide_max,
                    "flood_risk": slot_risk,
                }
            )

        d_raw = daily_by_date.get(d_key, {})
        daily_wmo_code = _safe_int(d_raw.get("weather_code"))
        if daily_wmo_code is None and day_worst_wmo is not None:
            daily_wmo_code = day_worst_wmo[1]
        day_wmo_info = resolve_wmo_weather(daily_wmo_code, is_day=True)

        t_min = _round_opt(_finite_float(d_raw.get("temperature_2m_min")), 1)
        if t_min is None and day_temps:
            t_min = _round_opt(min(day_temps), 1)
        t_max = _round_opt(_finite_float(d_raw.get("temperature_2m_max")), 1)
        if t_max is None and day_temps:
            t_max = _round_opt(max(day_temps), 1)

        precip_total = _round_opt(_finite_float(d_raw.get("precipitation_sum")), 1)
        if precip_total is None and day_rains:
            precip_total = _round_opt(sum(day_rains), 1)
        prob_day_max = _safe_int(d_raw.get("precipitation_probability_max"))
        if prob_day_max is None and day_probs:
            prob_day_max = max(day_probs)
        wind_day_max = _round_opt(_finite_float(d_raw.get("wind_speed_10m_max")), 1)

        sunrise_raw = d_raw.get("sunrise")
        sunset_raw = d_raw.get("sunset")
        sunrise_hhmm = str(sunrise_raw)[11:16] if isinstance(sunrise_raw, str) and len(sunrise_raw) >= 16 else None
        sunset_hhmm = str(sunset_raw)[11:16] if isinstance(sunset_raw, str) and len(sunset_raw) >= 16 else None

        days_out.append(
            {
                "date": d_key,
                "date_label": d_obj.strftime("%d/%m"),
                "weekday_vi": _WEEKDAY_VI[wd],
                "weekday_short_vi": _WEEKDAY_VI_SHORT[wd],
                "weekday_en": _WEEKDAY_EN[wd],
                "is_today": bool(d_obj == today_date),
                "weather_code": day_wmo_info["weather_code"],
                "icon": day_wmo_info["icon"],
                "label_vi": day_wmo_info["label_vi"],
                "label_en": day_wmo_info["label_en"],
                "temp_min_c": t_min,
                "temp_max_c": t_max,
                "precipitation_sum_mm": precip_total,
                "precipitation_probability_max_pct": prob_day_max,
                "wind_speed_max_kmh": wind_day_max,
                "sunrise": sunrise_hhmm,
                "sunset": sunset_hhmm,
                "max_tide_m": _round_opt(max(day_tides), 2) if day_tides else None,
                "flood_risk": day_risk,
                "slot_count": len(slots_out),
                "slots": slots_out,
            }
        )

    # Current snapshot from Open-Meteo `current` block, falling back to current slot
    cur_raw = raw_payload.get("current") if isinstance(raw_payload.get("current"), dict) else {}
    cur_dt_str = str(cur_raw.get("time") or "")
    try:
        cur_dt = _parse_local_iso(cur_dt_str) if cur_dt_str else now_local
    except ValueError:
        cur_dt = now_local
    cur_tide_list = _predict_tides_for_datetimes(tide_model, [cur_dt])
    cur_tide = cur_tide_list[0] if cur_tide_list else None

    if cur_raw and _finite_float(cur_raw.get("temperature_2m")) is not None:
        cur_is_day = (_safe_int(cur_raw.get("is_day")) != 0) if cur_raw.get("is_day") is not None else (6 <= cur_dt.hour < 18)
        cur_wmo = resolve_wmo_weather(_safe_int(cur_raw.get("weather_code")), is_day=cur_is_day)
        cur_precip = _round_opt(_finite_float(cur_raw.get("precipitation")), 1)
        current_out = {
            "time_local": cur_dt.strftime("%Y-%m-%dT%H:%M"),
            "is_day": bool(cur_is_day),
            "temperature_c": _round_opt(_finite_float(cur_raw.get("temperature_2m")), 1),
            "apparent_temperature_c": _round_opt(_finite_float(cur_raw.get("apparent_temperature")), 1),
            "humidity_pct": _safe_int(cur_raw.get("relative_humidity_2m")),
            "wind_speed_kmh": _round_opt(_finite_float(cur_raw.get("wind_speed_10m")), 1),
            "precipitation_mm": cur_precip,
            "weather_code": cur_wmo["weather_code"],
            "icon": cur_wmo["icon"],
            "label_vi": cur_wmo["label_vi"],
            "label_en": cur_wmo["label_en"],
            "tide_phu_an_m": cur_tide,
            "flood_risk": classify_flood_risk(cur_precip, cur_precip, cur_tide),
        }
    else:
        # Derive current from matching active slot (or first available slot)
        active_slot = None
        for d_item in days_out:
            for sl in d_item["slots"]:
                if sl["is_current_slot"]:
                    active_slot = sl
                    break
            if active_slot is not None:
                break
        if active_slot is None and days_out and days_out[0]["slots"]:
            active_slot = days_out[0]["slots"][0]
        if active_slot is not None:
            current_out = {
                "time_local": active_slot["datetime_local"],
                "is_day": active_slot["is_day"],
                "temperature_c": active_slot["temperature_c"],
                "apparent_temperature_c": active_slot["apparent_temperature_c"],
                "humidity_pct": active_slot["humidity_pct"],
                "wind_speed_kmh": active_slot["wind_speed_kmh"],
                "precipitation_mm": active_slot["precipitation_mm"],
                "weather_code": active_slot["weather_code"],
                "icon": active_slot["icon"],
                "label_vi": active_slot["label_vi"],
                "label_en": active_slot["label_en"],
                "tide_phu_an_m": cur_tide if cur_tide is not None else active_slot["tide_phu_an_m"],
                "flood_risk": active_slot["flood_risk"],
            }
        else:
            current_out = None

    fetched_vn = (
        fetched_at.astimezone(VN_TZ)
        if (fetched_at is not None and fetched_at.tzinfo is not None)
        else (fetched_at.replace(tzinfo=timezone.utc).astimezone(VN_TZ) if fetched_at is not None else now_local)
    )

    eff_lat = latitude if latitude is not None else _finite_float(raw_payload.get("latitude"))
    eff_lon = longitude if longitude is not None else _finite_float(raw_payload.get("longitude"))

    out: dict[str, Any] = {
        "status": "OK",
        "area": {
            "id": "binh_thanh",
            "name_vi": "Quận Bình Thạnh, TP.HCM",
            "name_en": "Binh Thanh District, HCMC",
        },
        "location": {
            "latitude": round(float(eff_lat), 4) if eff_lat is not None else BINH_THANH_DEFAULT_LOCATION[0],
            "longitude": round(float(eff_lon), 4) if eff_lon is not None else BINH_THANH_DEFAULT_LOCATION[1],
        },
        "timezone": "Asia/Ho_Chi_Minh",
        "provider": "open-meteo",
        "freshness": freshness,
        "stale": freshness == "STALE",
        "fetched_at_vn": fetched_vn.isoformat(timespec="seconds"),
        "days_count": len(days_out),
        "step_hours": step_hours,
        "current": current_out,
        "days": days_out,
    }
    if fallback_reason:
        out["fallback_reason"] = fallback_reason
    return out


def _cache_file_path(directory: str | Path, latitude: float, longitude: float) -> Path:
    lat_key = f"{float(latitude):.4f}".replace(".", "_").replace("-", "m")
    lon_key = f"{float(longitude):.4f}".replace(".", "_").replace("-", "m")
    return Path(directory) / f"binh_thanh_7d_{lat_key}_{lon_key}.json"


def _read_valid_cache(path: Path) -> tuple[dict[str, Any], datetime] | None:
    if not path.is_file():
        return None
    try:
        record = read_json(path)
        if not isinstance(record, dict) or record.get("provider") != "open-meteo":
            return None
        raw = record.get("response")
        if not isinstance(raw, dict):
            return None
        if fingerprint(raw) != record.get("response_sha256"):
            return None
        fetched_at = datetime.fromisoformat(str(record["fetched_at_utc"]))
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=timezone.utc)
        return raw, fetched_at.astimezone(timezone.utc)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def fetch_or_cached_weather_forecast(
    *,
    latitude: float | None = None,
    longitude: float | None = None,
    days: int = 7,
    step_hours: int = 3,
    cache_dir: str | Path = DEFAULT_WEATHER_FORECAST_DIR,
    cache_ttl_minutes: float = 30.0,
    force_refresh: bool = False,
    allow_live_network: bool = True,
    allow_stale_fallback: bool = True,
    timeout: float = 6.0,
    tide_model: Any = None,
    fetcher: Any = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Return a 7-day 3h Binh Thanh forecast from TTL cache or live Open-Meteo API."""
    if days < 1 or days > 7:
        raise ValueError("days must be between 1 and 7")
    if step_hours not in (1, 3):
        raise ValueError("step_hours must be 1 or 3")

    if latitude is None or longitude is None:
        def_lat, def_lon = load_binh_thanh_location()
        lat = def_lat if latitude is None else float(latitude)
        lon = def_lon if longitude is None else float(longitude)
    else:
        lat, lon = float(latitude), float(longitude)

    current_utc = (
        now_utc.astimezone(timezone.utc)
        if (now_utc is not None and now_utc.tzinfo is not None)
        else (now_utc.replace(tzinfo=timezone.utc) if now_utc is not None else datetime.now(timezone.utc))
    )
    now_vn = current_utc.astimezone(VN_TZ)

    cache_path = _cache_file_path(cache_dir, lat, lon)
    cached = _read_valid_cache(cache_path)
    if cached is not None and not force_refresh:
        cached_raw, cached_at = cached
        age_s = (current_utc - cached_at).total_seconds()
        if age_s <= max(0.0, float(cache_ttl_minutes)) * 60.0:
            return aggregate_weather_forecast(
                cached_raw,
                days=days,
                step_hours=step_hours,
                tide_model=tide_model,
                now_vn=now_vn,
                latitude=lat,
                longitude=lon,
                freshness="CACHED",
                fetched_at=cached_at,
            )

    if not allow_live_network and fetcher is None:
        if allow_stale_fallback and cached is not None:
            cached_raw, cached_at = cached
            return aggregate_weather_forecast(
                cached_raw,
                days=days,
                step_hours=step_hours,
                tide_model=tide_model,
                now_vn=now_vn,
                latitude=lat,
                longitude=lon,
                freshness="STALE",
                fetched_at=cached_at,
                fallback_reason="live_network_disabled",
            )
        return {
            "status": "UNAVAILABLE",
            "area": {
                "id": "binh_thanh",
                "name_vi": "Quận Bình Thạnh, TP.HCM",
                "name_en": "Binh Thanh District, HCMC",
            },
            "location": {"latitude": round(lat, 4), "longitude": round(lon, 4)},
            "timezone": "Asia/Ho_Chi_Minh",
            "provider": "open-meteo",
            "freshness": "UNAVAILABLE",
            "stale": True,
            "fetched_at_vn": now_vn.isoformat(timespec="seconds"),
            "days_count": 0,
            "step_hours": step_hours,
            "current": None,
            "days": [],
            "error": "live_network_disabled",
        }

    url = weather_forecast_url(lat, lon, forecast_days=7, tz_name="Asia/Ho_Chi_Minh")
    try:
        raw = fetcher(url) if fetcher is not None else fetch_json(url, timeout=timeout, attempts=2)
        result = aggregate_weather_forecast(
            raw,
            days=days,
            step_hours=step_hours,
            tide_model=tide_model,
            now_vn=now_vn,
            latitude=lat,
            longitude=lon,
            freshness="LIVE",
            fetched_at=current_utc,
        )
        # Persist validated raw response to disk cache for fast reuse & stale fallback
        try:
            record = {
                "provider": "open-meteo",
                "product": "weather_forecast_7d",
                "fetched_at_utc": current_utc.isoformat(),
                "requested_latitude": lat,
                "requested_longitude": lon,
                "url": url,
                "response_sha256": fingerprint(raw),
                "response": raw,
            }
            atomic_json(cache_path, record, compact=True)
        except OSError:
            pass
        return result
    except (DataError, ValueError, OSError) as exc:
        if allow_stale_fallback and cached is not None:
            cached_raw, cached_at = cached
            return aggregate_weather_forecast(
                cached_raw,
                days=days,
                step_hours=step_hours,
                tide_model=tide_model,
                now_vn=now_vn,
                latitude=lat,
                longitude=lon,
                freshness="STALE",
                fetched_at=cached_at,
                fallback_reason=str(exc),
            )
        return {
            "status": "UNAVAILABLE",
            "area": {
                "id": "binh_thanh",
                "name_vi": "Quận Bình Thạnh, TP.HCM",
                "name_en": "Binh Thanh District, HCMC",
            },
            "location": {"latitude": round(lat, 4), "longitude": round(lon, 4)},
            "timezone": "Asia/Ho_Chi_Minh",
            "provider": "open-meteo",
            "freshness": "UNAVAILABLE",
            "stale": True,
            "fetched_at_vn": now_vn.isoformat(timespec="seconds"),
            "days_count": 0,
            "step_hours": step_hours,
            "current": None,
            "days": [],
            "error": str(exc),
        }
