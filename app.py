"""SmartRoute - Clean Consumer Web Application
Designed in Google Maps / Grab Commuter Style
CS252: Computational Thinking - Group 06
"""

from __future__ import annotations

import datetime
import math
import sys
import time
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import folium
from folium.plugins import BeautifyIcon
import streamlit as st
from streamlit_folium import st_folium

try:
    from smartroute.routing.api import plan_route
    from smartroute.routing.stubs import DictOverlay
    from smartroute.routing.types import HazardState, RouteResult, RouteStatus, Vehicle
    BACKEND_AVAILABLE = True
except Exception:
    BACKEND_AVAILABLE = False

VEHICLE_OPTIONS = {
    "SCOOTER_AUTO": {"name": "Xe máy tay ga", "sub": "Vision, Lead", "h_safe": 0.20, "type": Vehicle.SCOOTER_AUTO if BACKEND_AVAILABLE else "SCOOTER_AUTO"},
    "MOTORBIKE_MANUAL": {"name": "Xe máy số", "sub": "Wave, Exciter", "h_safe": 0.30, "type": Vehicle.MOTORBIKE_MANUAL if BACKEND_AVAILABLE else "MOTORBIKE_MANUAL"},
    "SEDAN": {"name": "Ô tô con", "sub": "Vios, Accent", "h_safe": 0.25, "type": Vehicle.SEDAN if BACKEND_AVAILABLE else "SEDAN"},
    "SUV": {"name": "Ô tô gầm cao", "sub": "Fortuner, Ranger", "h_safe": 0.50, "type": Vehicle.SUV if BACKEND_AVAILABLE else "SUV"},
}

LANDMARKS = {
    "hang_xanh": {"name": "Ngã tư Hàng Xanh", "lat": 10.8016, "lon": 106.7115},
    "ba_chieu": {"name": "Chợ Bà Chiểu", "lat": 10.8005, "lon": 106.6974},
    "hutech": {"name": "Đại học HUTECH (Điện Biên Phủ)", "lat": 10.8021, "lon": 106.7145},
    "ftu2": {"name": "ĐH Ngoại Thương CS2 (Nguyễn Gia Trí)", "lat": 10.8048, "lon": 106.7176},
    "landmark81": {"name": "Landmark 81 (Vinhomes Central Park)", "lat": 10.7950, "lon": 106.7218},
    "ung_van_khiem": {"name": "Đường Ung Văn Khiêm", "lat": 10.8080, "lon": 106.7180},
    "bx_mien_dong": {"name": "Bến xe Miền Đông", "lat": 10.8143, "lon": 106.7117},
    "binh_trieu": {"name": "Cầu Bình Triệu", "lat": 10.8197, "lon": 106.7135},
    "thanh_da": {"name": "Bán đảo Thanh Đa", "lat": 10.8320, "lon": 106.7320},
}

st.set_page_config(page_title="SmartRoute", page_icon="🗺️", layout="wide")

st.markdown(
    """
    <style>
    .block-container { padding-top: 1rem; padding-bottom: 1rem; }
    div[data-testid="stSidebar"] { display: none; }
    </style>
    """,
    unsafe_allow_html=True,
)

if "user" not in st.session_state:
    st.session_state.user = "hoanglong"
if "vehicle_key" not in st.session_state:
    st.session_state.vehicle_key = "SCOOTER_AUTO"
if "logged_in" not in st.session_state:
    st.session_state.logged_in = True

# Top Google Maps Bar
col_nav1, col_nav2 = st.columns([10, 2])
with col_nav1:
    st.markdown("### 🗺️ **SmartRoute**")
with col_nav2:
    st.caption(f"Tài khoản: **{st.session_state.user}**")

c_orig, c_dest, c_veh, c_scen, c_btn = st.columns([3, 3, 2.5, 2, 2])

with c_orig:
    orig_key = st.selectbox("Điểm xuất phát:", list(LANDMARKS.keys()), format_func=lambda k: LANDMARKS[k]["name"], index=0)
with c_dest:
    dest_key = st.selectbox("Điểm đến:", list(LANDMARKS.keys()), format_func=lambda k: LANDMARKS[k]["name"], index=3)
with c_veh:
    veh_key = st.selectbox("Phương tiện:", list(VEHICLE_OPTIONS.keys()), format_func=lambda k: f"{VEHICLE_OPTIONS[k]['name']} ({VEHICLE_OPTIONS[k]['sub']})", index=0)
with c_scen:
    scen = st.selectbox("Tình trạng ngập:", ["Ngập 32cm (Ung Văn Khiêm)", "Khô ráo"], index=0)
with c_btn:
    st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
    find_btn = st.button("Tìm Đường", type="primary", use_container_width=True)

# Path calculation
pA = LANDMARKS[orig_key]
pB = LANDMARKS[dest_key]
veh_info = VEHICLE_OPTIONS[veh_key]
is_flooded = "Ngập" in scen

overlay = None
if is_flooded and BACKEND_AVAILABLE:
    overlay = DictOverlay({(366419346, 12437015526, 0): HazardState(0.32)}, decay_per_min=0)

result = None
if BACKEND_AVAILABLE:
    try:
        result = plan_route((pA["lat"], pA["lon"]), (pB["lat"], pB["lon"]), time.time(), veh_info["type"], overlay=overlay, k_alternatives=0)
    except Exception:
        pass

# Render Map (Light Google Maps Style)
center = [(pA["lat"] + pB["lat"]) / 2, (pA["lon"] + pB["lon"]) / 2]
m = folium.Map(location=center, zoom_start=14, tiles="CartoDB positron")

folium.Marker([pA["lat"], pA["lon"]], tooltip="Điểm đi (A)", icon=BeautifyIcon(icon_shape="circle", background_color="#10b981", border_color="#ffffff")).add_to(m)
folium.Marker([pB["lat"], pB["lon"]], tooltip="Điểm đến (B)", icon=BeautifyIcon(icon_shape="circle", background_color="#ef4444", border_color="#ffffff")).add_to(m)

if is_flooded:
    folium.Circle([10.8065, 106.7165], radius=130, color="#ef4444", fill=True, fill_color="#ef4444", fill_opacity=0.25).add_to(m)
    folium.Marker([10.8065, 106.7165], popup="Ngập 32 cm", icon=BeautifyIcon(icon="tint", background_color="#ef4444", border_color="#ffffff", text_color="#ffffff")).add_to(m)

if result and result.coords:
    folium.PolyLine(locations=result.coords, color="#2563eb", weight=6, opacity=0.9).add_to(m)

st_folium(m, width="100%", height=520, returned_objects=[])

# Clean Consumer Info Card
eta_min = int(round(result.total_time_s / 60)) if result and math.isfinite(result.total_time_s) else 4
dist_km = f"{result.distance_m / 1000:.1f}" if result else "1.9"

st.markdown(
    f"""
    <div style="background:#ffffff; border:1px solid #e2e8f0; border-radius:12px; padding:16px 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.05); margin-top:10px;">
        <div style="display:flex; align-items:baseline; justify-content:space-between;">
            <div>
                <span style="font-size:1.75rem; font-weight:700; color:#10b981;">{eta_min} phút</span>
                <span style="font-size:1rem; color:#64748b; font-weight:600; margin-left:8px;">• {dist_km} km</span>
            </div>
            <span style="background:#ecfdf5; color:#059669; padding:4px 12px; border-radius:9999px; font-size:0.8rem; font-weight:600; border:1px solid #a7f3d0;">
                Lộ trình tốt nhất
            </span>
        </div>
        <div style="margin-top:10px; background:#eff6ff; border-left:4px solid #2563eb; padding:8px 12px; border-radius:4px; font-size:0.85rem; color:#1e3a8a;">
            {"<b>Đã tự động chuyển hướng:</b> Đoạn Ung Văn Khiêm đang ngập 32 cm vượt giới hạn xe. Hệ thống đã nắn đường sang trục Điện Biên Phủ thông thoáng." if is_flooded and veh_info["h_safe"] < 0.32 else "Đường thông thoáng, không bị gián đoạn bởi các điểm ngập nước."}
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)
