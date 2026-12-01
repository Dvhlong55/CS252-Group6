"""Date-indexed hydrology scenario bundled with the Bình Thạnh demo."""

from functools import lru_cache
import math
from typing import Any

from .area_config import DEFAULT_AREA_ID, load_area_config, resolve_area_config_path
from .water_depth import calculate_h_water

_FALLBACK_DRAINAGE_MODEL: dict[str, Any] = {
    "enabled": True,
    "method": "tide_rain_regime",
    "smooth_transition": True,
    "low_tide_capacity_mm_h": 27.5,
    "heavy_rain_threshold_mm_h": 70.0,
    "heavy_rain_saturation_mm_h": 80.0,
    "heavy_rain_capacity_mm_h": 22.5,
    "tide_choke_threshold_m": 1.32,
    "tide_full_block_m": 1.60,
    "high_tide_max_capacity_mm_h": 10.0,
    "high_tide_min_capacity_mm_h": 0.0,
    "tide_choke_full_freeboard_m": 0.5,
    "tide_choke_max_freeboard_m": 1.5,
}


@lru_cache(maxsize=8)
def load_demo_drainage_model(area_id: str = DEFAULT_AREA_ID) -> dict[str, Any]:
    """Load the dynamic tide/rain C_drain model from the area M2 config."""
    try:
        cfg_path = resolve_area_config_path(area_id, road_source="m2")
        cfg = load_area_config(cfg_path)
        model = cfg.get("drainage_model")
        if isinstance(model, dict) and model.get("enabled", False):
            return dict(model)
    except Exception:
        pass
    return dict(_FALLBACK_DRAINAGE_MODEL)


HYDROLOGY_BASINS = [
    {
        "id": "hydro_uvk",
        "name": "Ung Văn Khiêm (Đoạn D2 – Tân Cảng)",
        "lat": 10.8059,
        "lon": 106.7160,
        "radius_m": 125,
        "z_fabdem_m": 1.92,
        "z_eff_hondau_m": 1.40,
        "drainage_mm_h": 28.0,
    },
    {
        "id": "hydro_nhc",
        "name": "Nguyễn Hữu Cảnh (Hầm chui – Cầu Sài Gòn)",
        "lat": 10.7915,
        "lon": 106.7175,
        "radius_m": 110,
        "z_fabdem_m": 0.95,
        "z_eff_hondau_m": 1.37,
        "drainage_mm_h": 25.0,
    },
    {
        "id": "hydro_ntt",
        "name": "Ngô Tất Tố (Ven rạch Văn Thánh)",
        "lat": 10.7938,
        "lon": 106.7128,
        "radius_m": 100,
        "z_fabdem_m": 2.06,
        "z_eff_hondau_m": 1.42,
        "drainage_mm_h": 28.0,
    },
    {
        "id": "hydro_rxt",
        "name": "Rạch Xuyên Tâm – Bùi Đình Túy",
        "lat": 10.8065,
        "lon": 106.7045,
        "radius_m": 100,
        "z_fabdem_m": 1.85,
        "z_eff_hondau_m": 1.44,
        "drainage_mm_h": 26.0,
    },
    {
        "id": "hydro_nxi",
        "name": "Nguyễn Xí (Đoạn giao Rạch Lăng)",
        "lat": 10.8125,
        "lon": 106.7075,
        "radius_m": 95,
        "z_fabdem_m": 1.95,
        "z_eff_hondau_m": 1.42,
        "drainage_mm_h": 27.0,
    },
]

CITYWIDE_HYDROLOGY_BASINS = [
    *HYDROLOGY_BASINS,
    {
        "id": "hydro_htp_q7",
        "name": "Huỳnh Tấn Phát (Quận 7 – Cầu Phú Mỹ)",
        "district": "Quận 7",
        "tide_station_id": "nha_be",
        "lat": 10.7320,
        "lon": 106.7370,
        "radius_m": 160,
        "z_fabdem_m": 1.55,
        "z_eff_hondau_m": 1.28,
        "drainage_mm_h": 24.0,
    },
    {
        "id": "hydro_td_thaodien",
        "name": "Quốc Hương – Thảo Điền (TP. Thủ Đức)",
        "district": "TP. Thủ Đức",
        "tide_station_id": "phu_an",
        "lat": 10.8058,
        "lon": 106.7335,
        "radius_m": 140,
        "z_fabdem_m": 1.68,
        "z_eff_hondau_m": 1.35,
        "drainage_mm_h": 25.0,
    },
    {
        "id": "hydro_td_vvn",
        "name": "Võ Văn Ngân – Chợ Thủ Đức (TP. Thủ Đức)",
        "district": "TP. Thủ Đức",
        "tide_station_id": "phu_an",
        "basin_connected": False,
        "lat": 10.8508,
        "lon": 106.7576,
        "radius_m": 140,
        "z_fabdem_m": 4.20,
        "z_eff_hondau_m": 3.30,
        "drainage_mm_h": 22.0,
    },
    {
        "id": "hydro_q8_pth",
        "name": "Phạm Thế Hiển – Bến Bình Đông (Quận 8)",
        "district": "Quận 8",
        "tide_station_id": "nha_be",
        "lat": 10.7435,
        "lon": 106.6630,
        "radius_m": 145,
        "z_fabdem_m": 1.62,
        "z_eff_hondau_m": 1.32,
        "drainage_mm_h": 24.0,
    },
    {
        "id": "hydro_nb_lvl",
        "name": "Lê Văn Lương – Cầu Long Kiểng (Nhà Bè)",
        "district": "Huyện Nhà Bè",
        "tide_station_id": "nha_be",
        "lat": 10.6920,
        "lon": 106.7060,
        "radius_m": 165,
        "z_fabdem_m": 1.48,
        "z_eff_hondau_m": 1.25,
        "drainage_mm_h": 22.0,
    },
    {
        "id": "hydro_gv_phi",
        "name": "Phan Huy Ích – Nguyễn Văn Quá (Gò Vấp / Q.12)",
        "district": "Gò Vấp - Quận 12",
        "tide_station_id": "thu_dau_mot",
        "basin_connected": False,
        "lat": 10.8365,
        "lon": 106.6335,
        "radius_m": 150,
        "z_fabdem_m": 4.80,
        "z_eff_hondau_m": 3.90,
        "drainage_mm_h": 23.0,
    },
    {
        "id": "hydro_tb_ac",
        "name": "Âu Cơ – Bàu Cát (Tân Bình / Tân Phú)",
        "district": "Tân Bình - Tân Phú",
        "tide_station_id": "phu_an",
        "basin_connected": False,
        "lat": 10.7855,
        "lon": 106.6445,
        "radius_m": 135,
        "z_fabdem_m": 3.90,
        "z_eff_hondau_m": 3.00,
        "drainage_mm_h": 24.0,
    },
]


def compute_hydrology_snapshot(
    date_str: str = "",
    time_str: str = "17:30",
    *,
    area_id: str = DEFAULT_AREA_ID,
) -> dict[str, Any]:
    """Deterministic presentation scenario using modeled tide/rain and the M5 water-depth model."""
    from datetime import date as dt_date, datetime as dt_datetime, timedelta as dt_timedelta, timezone as dt_timezone
    today_vn = dt_datetime.now(dt_timezone(dt_timedelta(hours=7))).date()
    eff_date = date_str.strip() if date_str and date_str.strip() else today_vn.isoformat()
    try:
        parts_d = [int(x) for x in eff_date.split("-")]
        d_obj = dt_date(parts_d[0], parts_d[1], parts_d[2])
    except Exception:
        d_obj = today_vn
        eff_date = today_vn.isoformat()

    h, m = 17, 30
    if time_str and ":" in time_str:
        try:
            tp = time_str.split(":")
            h = int(tp[0])
            m = int(tp[1]) if len(tp) > 1 else 0
        except Exception:
            pass

    hour_float = h + m / 60.0
    ref_date = dt_date(2026, 11, 21)
    delta_days = (d_obj - ref_date).days
    # Semi-monthly spring-neap cycle (14.765-day synodic half-month anchored to Nov 6 & Nov 21 peak tides)
    spring_env = 0.5 * (1.0 + math.cos(2.0 * math.pi * delta_days / 14.765))
    peak_tide_day = 1.24 + 0.48 * spring_env  # 1.72 m on spring tide peak, 1.24 m on neap tide

    # Semi-diurnal tidal curve at Phú An (evening peak ~17:30, morning sub-peak ~05:30)
    is_evening_peak = (h >= 16 and (h < 19 or (h == 19 and m <= 15)))
    is_morning_peak = (5 <= h <= 6)
    if is_evening_peak:
        phase = 1.0 - 0.08 * abs(hour_float - 17.5) / 1.75
        tide_m = round(peak_tide_day * max(0.92, min(1.02, phase)), 2)
    elif is_morning_peak:
        tide_m = round(peak_tide_day - 0.14, 2)
    else:
        diurnal = math.cos(2.0 * math.pi * (hour_float - 17.5) / 12.42)
        tide_m = round(0.45 + 0.55 * max(-0.8, diurnal) * (0.6 + 0.4 * spring_env), 2)

    # Afternoon convective rainfall window (mm/h) modulated by spring-tide moisture cycle
    if is_evening_peak and spring_env >= 0.45:
        rain_mm = round(25.0 + 10.0 * spring_env, 1)
    else:
        rain_mm = 0.0

    if tide_m >= 1.60:
        alarm = "BĐ III (>=1.60m)"
    elif tide_m >= 1.50:
        alarm = "BĐ II (>=1.50m)"
    elif tide_m >= 1.40:
        alarm = "BĐ I (>=1.40m)"
    else:
        alarm = "An toàn (<1.40m)"

    drainage_model = load_demo_drainage_model(area_id)
    basins = (
        CITYWIDE_HYDROLOGY_BASINS
        if str(area_id).lower() in ("hcmc", "tphcm", "citywide")
        else HYDROLOGY_BASINS
    )
    zones_out = []
    for b in basins:
        res = calculate_h_water(
            road_elevation_m=b["z_eff_hondau_m"],
            tide_level_m=tide_m,
            rainfall_mm=rain_mm,
            duration_hours=1.0,
            drainage_capacity_mm_h=b["drainage_mm_h"],
            basin_connected=bool(b.get("basin_connected", True)),
            tide_to_road_offset_m=0.0,
            drainage_model=drainage_model,
        )
        raw_m = res.h_water_m or 0.0
        depth_cm = int(math.floor(raw_m * 100.0 + 0.5))
        depth_m = round(depth_cm / 100.0, 2)
        zones_out.append({
            "id": b["id"],
            "name": b["name"],
            "lat": b["lat"],
            "lon": b["lon"],
            "radius_m": b["radius_m"],
            "z_fabdem_m": b["z_fabdem_m"],
            "z_eff_hondau_m": b["z_eff_hondau_m"],
            "tide_m": tide_m,
            "rain_mm": rain_mm,
            "base_drainage_mm_h": b["drainage_mm_h"],
            "effective_drainage_mm_h": round(res.drainage_capacity_mm_h, 2),
            "tidal_depth_cm": int(math.floor((res.tidal_depth_m or 0.0) * 100.0 + 0.5)),
            "rain_ponding_cm": int(math.floor((res.rain_ponding_m or 0.0) * 100.0 + 0.5)),
            "depth_cm": depth_cm,
            "depth_m": depth_m,
        })

    primary_cm = zones_out[0]["depth_cm"] if zones_out else 0
    max_cm = max((z["depth_cm"] for z in zones_out), default=0)
    active_count = sum(1 for z in zones_out if z["depth_cm"] >= 5)
    return {
        "date": eff_date,
        "source": "demo_model_c_drain_v2",
        "area_id": area_id,
        "time": f"{h:02d}:{m:02d}",
        "tide_phu_an_m": tide_m,
        "tide_alarm": alarm,
        "rainfall_mm": rain_mm,
        "drainage_model": drainage_model.get("method", "tide_rain_regime"),
        "effective_drainage_mm_h": zones_out[0]["effective_drainage_mm_h"] if zones_out else None,
        "dem_dataset": "FABDEM V1-2 (NASA/EGM2008)",
        "datum_offset_m": -0.89,
        "primary_depth_cm": primary_cm,
        "primary_depth_m": round(primary_cm / 100.0, 2),
        "max_flood_depth_cm": max_cm,
        "active_zone_count": active_count,
        "zones": zones_out,
    }
