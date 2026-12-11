"""Unit and FastAPI integration tests for Binh Thanh 7-day, 3-hour weather forecast."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from flood_predictor.open_meteo import DataError  # noqa: E402
from flood_predictor.weather_forecast import (  # noqa: E402
    VN_TZ,
    aggregate_weather_forecast,
    classify_flood_risk,
    fetch_or_cached_weather_forecast,
    resolve_wmo_weather,
    weather_forecast_url,
)
from smartroute.db import Database  # noqa: E402
from smartroute.web import RuntimeResources, WebSettings, create_app  # noqa: E402


def _make_open_meteo_7d_payload(start_date_str: str = "2026-12-08") -> dict:
    """Build a realistic 7-day (168-hour) Open-Meteo payload in Asia/Ho_Chi_Minh."""
    start = datetime.fromisoformat(f"{start_date_str}T00:00:00").replace(tzinfo=VN_TZ)
    times = []
    temps = []
    apps = []
    hums = []
    precips = []
    probs = []
    wmos = []
    winds = []
    clouds = []
    uvs = []
    is_days = []

    for h in range(7 * 24):
        dt = start + timedelta(hours=h)
        hour_of_day = dt.hour
        day_idx = h // 24
        times.append(dt.strftime("%Y-%m-%dT%H:%M"))
        # Diurnal HCMC temp curve (25..34 C)
        temp = 26.0 + 7.0 * max(0.0, 1.0 - abs(hour_of_day - 14) / 8.0)
        temps.append(round(temp, 1))
        apps.append(round(temp + 3.2, 1))
        hums.append(85 if hour_of_day < 6 else 65)
        # Put a strong rain burst at day 0 16:00 (inside 15:00-18:00 block)
        if day_idx == 0 and hour_of_day == 16:
            precips.append(18.5)
            probs.append(85)
            wmos.append(95)  # Thunderstorm
        elif day_idx == 0 and hour_of_day == 15:
            precips.append(4.0)
            probs.append(60)
            wmos.append(61)
        elif day_idx == 0 and hour_of_day == 17:
            precips.append(2.5)
            probs.append(50)
            wmos.append(80)
        else:
            precips.append(0.0)
            probs.append(10)
            wmos.append(1 if 6 <= hour_of_day < 18 else 0)
        winds.append(10.5)
        clouds.append(35)
        uvs.append(8.5 if 11 <= hour_of_day <= 14 else 0.0)
        is_days.append(1 if 6 <= hour_of_day < 18 else 0)

    daily_dates = [(start + timedelta(days=d)).strftime("%Y-%m-%d") for d in range(7)]
    return {
        "latitude": 10.8118,
        "longitude": 106.7160,
        "timezone": "Asia/Ho_Chi_Minh",
        "current": {
            "time": f"{start_date_str}T14:00",
            "temperature_2m": 33.0,
            "apparent_temperature": 36.2,
            "relative_humidity_2m": 64,
            "precipitation": 0.0,
            "weather_code": 2,
            "wind_speed_10m": 11.4,
            "is_day": 1,
        },
        "hourly": {
            "time": times,
            "temperature_2m": temps,
            "apparent_temperature": apps,
            "relative_humidity_2m": hums,
            "precipitation": precips,
            "precipitation_probability": probs,
            "weather_code": wmos,
            "wind_speed_10m": winds,
            "cloud_cover": clouds,
            "uv_index": uvs,
            "is_day": is_days,
        },
        "daily": {
            "time": daily_dates,
            "weather_code": [95, 2, 1, 80, 3, 1, 2],
            "temperature_2m_max": [33.5, 34.0, 33.8, 32.5, 33.0, 34.2, 33.9],
            "temperature_2m_min": [25.2, 25.0, 24.8, 24.5, 25.1, 25.4, 25.0],
            "precipitation_sum": [25.0, 0.0, 0.0, 5.2, 1.0, 0.0, 0.0],
            "precipitation_probability_max": [85, 20, 15, 65, 35, 10, 25],
            "wind_speed_10m_max": [18.0, 14.0, 12.5, 16.0, 13.0, 11.5, 14.2],
            "sunrise": [f"{d}T05:54" for d in daily_dates],
            "sunset": [f"{d}T17:32" for d in daily_dates],
        },
    }


class _StubTideModel:
    def __init__(self, level_m: float = 1.55) -> None:
        self.level_m = level_m

    def predict(self, times):
        return [self.level_m for _ in times]


def test_weather_forecast_url_validation():
    url = weather_forecast_url(10.8118, 106.7160, forecast_days=7)
    assert "api.open-meteo.com/v1/forecast" in url
    assert "forecast_days=7" in url
    assert "Asia%2FHo_Chi_Minh" in url
    assert "weather_code" in url

    with pytest.raises(ValueError):
        weather_forecast_url(95.0, 106.7)
    with pytest.raises(ValueError):
        weather_forecast_url(10.8, 106.7, forecast_days=20)


def test_wmo_mapping_and_flood_risk():
    storm = resolve_wmo_weather(95, is_day=True)
    assert storm["icon"] == "thunderstorm"
    assert storm["label_vi"] == "Mưa dông"
    assert storm["label_en"] == "Thunderstorm"

    clear_night = resolve_wmo_weather(0, is_day=False)
    assert clear_night["icon"] == "clear_night"

    assert classify_flood_risk(0.0, 0.0, 1.10) == "LOW"
    assert classify_flood_risk(14.0, 8.5, 1.20) == "MODERATE"
    assert classify_flood_risk(3.0, 2.0, 1.62) == "HIGH"
    assert classify_flood_risk(40.0, 28.0, 1.00) == "HIGH"


def test_aggregate_7_days_3h_slots_and_rain_summation():
    raw = _make_open_meteo_7d_payload("2026-12-08")
    now_vn = datetime(2026, 12, 8, 14, 15, tzinfo=VN_TZ)
    res = aggregate_weather_forecast(
        raw,
        days=7,
        step_hours=3,
        tide_model=_StubTideModel(1.52),
        now_vn=now_vn,
    )

    # Strict JSON check (no NaN / Infinity)
    serialized = json.dumps(res, allow_nan=False)
    assert serialized

    assert res["status"] == "OK"
    assert res["days_count"] == 7
    assert res["step_hours"] == 3
    assert len(res["days"]) == 7

    for day in res["days"]:
        assert day["slot_count"] == 8
        assert [s["time_start"] for s in day["slots"]] == [
            "00:00", "03:00", "06:00", "09:00", "12:00", "15:00", "18:00", "21:00"
        ]

    today = res["days"][0]
    assert today["is_today"] is True
    # 14:15 belongs to 12:00-15:00 slot (index 4)
    assert today["slots"][4]["is_current_slot"] is True
    assert sum(1 for s in today["slots"] if s["is_current_slot"]) == 1

    # 15:00-18:00 slot (index 5) aggregates rain 4.0 + 18.5 + 2.5 = 25.0 mm, max prob 85%, worst WMO 95
    rain_slot = today["slots"][5]
    assert rain_slot["time_start"] == "15:00"
    assert rain_slot["time_end"] == "18:00"
    assert rain_slot["precipitation_mm"] == 25.0
    assert rain_slot["max_hourly_rain_mm"] == 18.5
    assert rain_slot["precipitation_probability_pct"] == 85
    assert rain_slot["weather_code"] == 95
    assert rain_slot["icon"] == "thunderstorm"
    assert rain_slot["tide_phu_an_m"] == 1.52
    assert rain_slot["flood_risk"] == "HIGH"


def test_cache_ttl_and_stale_fallback(tmp_path: Path):
    raw = _make_open_meteo_7d_payload("2026-12-08")
    calls = {"count": 0}

    def ok_fetcher(_url: str) -> dict:
        calls["count"] += 1
        return raw

    t0 = datetime(2026, 12, 8, 7, 0, tzinfo=timezone.utc)
    first = fetch_or_cached_weather_forecast(
        cache_dir=tmp_path,
        cache_ttl_minutes=30.0,
        fetcher=ok_fetcher,
        now_utc=t0,
    )
    assert first["status"] == "OK"
    assert first["freshness"] == "LIVE"
    assert calls["count"] == 1

    # Within TTL -> cache hit, no extra network call
    second = fetch_or_cached_weather_forecast(
        cache_dir=tmp_path,
        cache_ttl_minutes=30.0,
        fetcher=ok_fetcher,
        now_utc=t0 + timedelta(minutes=10),
    )
    assert second["freshness"] == "CACHED"
    assert calls["count"] == 1

    # Expired TTL + failing network -> stale fallback
    def failing_fetcher(_url: str) -> dict:
        calls["count"] += 1
        raise DataError("Network timeout")

    third = fetch_or_cached_weather_forecast(
        cache_dir=tmp_path,
        cache_ttl_minutes=30.0,
        fetcher=failing_fetcher,
        now_utc=t0 + timedelta(minutes=45),
    )
    assert third["status"] == "OK"
    assert third["freshness"] == "STALE"
    assert third["stale"] is True
    assert calls["count"] == 2

    # Fresh directory + allow_live_network=False -> honest UNAVAILABLE
    offline_dir = tmp_path / "empty_offline"
    offline = fetch_or_cached_weather_forecast(
        cache_dir=offline_dir,
        allow_live_network=False,
        now_utc=t0,
    )
    assert offline["status"] == "UNAVAILABLE"
    assert offline["days"] == []


def test_fastapi_weather_forecast_endpoints(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "weather_api.db"
    settings = WebSettings(
        env="production",
        enable_dev_mode=False,
        db_path=db_file,
        allow_live_network=True,
    )
    db = Database(db_file)
    resources = RuntimeResources(settings, db=db)

    raw = _make_open_meteo_7d_payload("2026-12-08")
    monkeypatch.setattr(
        "smartroute.web.services._DEFAULT_WEATHER_FORECAST_DIR",
        tmp_path / "wx_cache",
    )
    monkeypatch.setattr(
        "flood_predictor.weather_forecast.fetch_json",
        lambda url, **kwargs: raw,
    )

    app = create_app(settings=settings, resources=resources)
    client = TestClient(app)

    for path in ("/api/v1/weather/forecast", "/api/weather_forecast"):
        resp = client.get(path)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "OK"
        assert data["area"]["id"] == "binh_thanh"
        assert data["days_count"] == 7
        assert data["step_hours"] == 3
        assert len(data["days"]) == 7
        assert len(data["days"][0]["slots"]) == 8

    # Validation checks
    bad_step = client.get("/api/v1/weather/forecast?step_hours=2")
    assert bad_step.status_code == 400
    bad_area = client.get("/api/v1/weather/forecast?area=unknown_city")
    assert bad_area.status_code == 400
    bad_days = client.get("/api/v1/weather/forecast?days=10")
    assert bad_days.status_code == 422
