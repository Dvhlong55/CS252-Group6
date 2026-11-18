"""SmartRoute M4 Hazard Parser & M6 Delta Overlay - Live Interactive Showcase
Author: Lê Quang Nguyên Phúc (MSSV: 25125070)
Course: CS252 - Computational Thinking (Group 06)
Pilot Area: Bình Thạnh District, Ho Chi Minh City
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import streamlit as st
import streamlit.components.v1 as components
import folium

from smartroute.hazard_parser.models import HazardType, SeverityLevel, ParsedHazardReport
from smartroute.hazard_parser.llm_extractor import LLMHazardParser, parse_hazard_input
from smartroute.hazard_parser.street_resolver import BinhThanhStreetResolver
from smartroute.hazard_parser.spatial_matcher import SpatialHazardMatcher
from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay, PhysicsFloodLoader
from smartroute.hazard_parser.consensus_adapter import ConsensusBridge

# Page configuration
st.set_page_config(
    page_title="M4 & M6 Live Demo · Lê Quang Nguyên Phúc (25125070)",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Styling for modern presentation
st.markdown("""
<style>
    .main-title {
        font-size: 2.2rem;
        font-weight: 800;
        background: linear-gradient(120deg, #1d4ed8, #0ea5e9);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0px;
    }
    .sub-title {
        color: #64748b;
        font-size: 1.05rem;
        font-weight: 500;
        margin-bottom: 20px;
    }
    .metric-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 14px 18px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.04);
        margin-bottom: 12px;
    }
    .badge-pending {
        background-color: #fef3c7;
        color: #d97706;
        padding: 4px 10px;
        border-radius: 20px;
        font-size: 0.82rem;
        font-weight: 700;
        border: 1px solid #fde68a;
    }
    .badge-verified {
        background-color: #dcfce7;
        color: #15803d;
        padding: 4px 10px;
        border-radius: 20px;
        font-size: 0.82rem;
        font-weight: 700;
        border: 1px solid #bbf7d0;
    }
    .badge-closed {
        background-color: #fee2e2;
        color: #b91c1c;
        padding: 4px 10px;
        border-radius: 20px;
        font-size: 0.82rem;
        font-weight: 700;
        border: 1px solid #fecaca;
    }
    .badge-ignored {
        background-color: #f1f5f9;
        color: #475569;
        padding: 4px 10px;
        border-radius: 20px;
        font-size: 0.82rem;
        font-weight: 700;
        border: 1px solid #cbd5e1;
    }
</style>
""", unsafe_allow_html=True)

# Initialize Session State
if "initialized" not in st.session_state:
    st.session_state.extractor = LLMHazardParser()
    st.session_state.resolver = BinhThanhStreetResolver()
    st.session_state.matcher = SpatialHazardMatcher(resolver=st.session_state.resolver)
    st.session_state.overlay = InMemoryDeltaOverlay(default_decay_lambda_per_s=0.0003, default_ttl_s=3600.0)
    st.session_state.bridge = ConsensusBridge(overlay=st.session_state.overlay)
    st.session_state.reports_history = []
    st.session_state.time_offset_min = 0
    st.session_state.safety_hold = False
    st.session_state.t0 = time.time()
    st.session_state.initialized = True

extractor = st.session_state.extractor
resolver = st.session_state.resolver
overlay = st.session_state.overlay
bridge = st.session_state.bridge

# --- SIDEBAR: DEMO CONTROLS & ARCHITECTURE ---
with st.sidebar:
    st.markdown("### ⚙️ **Bảng Điều Khiển Mô Phỏng**")
    st.caption("Module M4 (NLP Hazard) & Module M6 (Delta Overlay)")
    
    st.markdown("---")
    st.markdown("#### ⏱️ **Tiến Trình Thời Gian & Tiêu Thoát (M6)**")
    decay_mins = st.slider(
        "Mô phỏng thời gian trôi qua (+ phút):",
        min_value=0,
        max_value=90,
        value=st.session_state.time_offset_min,
        step=5,
        help="Công thức suy giảm mũ: H(t) = H_peak * exp(-lambda * delta_t)"
    )
    st.session_state.time_offset_min = decay_mins
    simulated_now = st.session_state.t0 + (decay_mins * 60)

    st.markdown("#### 🌊 **Khóa An Toàn Thủy Văn (Safety Hold)**")
    safety_hold_toggle = st.toggle(
        "Trạm thủy văn Phú An ≥ 1.60 m (Báo động 3)",
        value=st.session_state.safety_hold,
        help="Khi triều cường sông Sài Gòn dâng cao, van ngăn triều đóng, nước không thể tiêu thoát. Suy giảm mũ bị đóng băng ở mức ngập đỉnh!"
    )
    st.session_state.safety_hold = safety_hold_toggle
    if safety_hold_toggle:
        overlay.evaluate_environmental_triggers(river_stage_m=1.65, rainfall_rate_mm_h=0.0)
    else:
        overlay.evaluate_environmental_triggers(river_stage_m=1.30, rainfall_rate_mm_h=0.0)

    st.markdown("---")
    col_sb1, col_sb2 = st.columns(2)
    with col_sb1:
        if st.button("🧹 Dọn RAM O(1)", use_container_width=True, help="Kích hoạt purge_stale() giải phóng bộ nhớ"):
            purged = overlay.purge_stale(current_time=simulated_now)
            st.toast(f"Đã giải phóng {purged} điểm ngập đã tiêu thoát / hết hạn khỏi bộ nhớ!", icon="🧹")
            st.rerun()
    with col_sb2:
        if st.button("🔄 Đặt lại demo", use_container_width=True):
            st.session_state.overlay = InMemoryDeltaOverlay(default_decay_lambda_per_s=0.0003, default_ttl_s=3600.0)
            st.session_state.bridge = ConsensusBridge(overlay=st.session_state.overlay)
            st.session_state.reports_history = []
            st.session_state.time_offset_min = 0
            st.session_state.safety_hold = False
            st.session_state.t0 = time.time()
            st.rerun()

    st.markdown("---")
    st.markdown("""
    **Thông tin tác giả:**
    - Sinh viên: **Lê Quang Nguyên Phúc**
    - MSSV: **25125070**
    - Nhóm: **CS252 - Group 06**
    - Nhánh: `feat/llm-hazard-parser`
    """)

# --- HEADER SECTION ---
st.markdown('<div class="main-title">🌊 SmartRoute · AI Hazard Intelligence & Delta Overlay</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">Hệ thống Tiếp nhận Tin báo Giao thông bằng LLM (M4) & Bảng băm Phủ Sự cố Động Không khóa (M6)</div>', unsafe_allow_html=True)

# Top Metrics Row
active_hazards = overlay.all_active_hazards(now=simulated_now)
m_col1, m_col2, m_col3, m_col4 = st.columns(4)
with m_col1:
    st.metric("Tổng tin báo đã phân tích", len(st.session_state.reports_history))
with m_col2:
    verified_count = sum(1 for r in st.session_state.reports_history if r.get("verified"))
    st.metric("Sự cố đạt đồng thuận (N ≥ 2)", verified_count)
with m_col3:
    st.metric("Điểm ngập active trong Delta Overlay", len(active_hazards))
with m_col4:
    hold_status = "ĐANG KÍCH HOẠT (Đóng băng)" if overlay.safety_hold_active else "BÌNH THƯỜNG (Tiêu thoát)"
    st.metric("Trạng thái Triều cường Phú An", hold_status)

st.markdown("---")

# Main Content Layout: Two Columns
col_left, col_right = st.columns([5, 5])

# === LEFT COLUMN: INGESTION & CONSENSUS (M4) ===
with col_left:
    st.markdown("### 📢 **1. Tiếp Nhận Tin Báo Cộng Đồng (M4)**")
    
    # Preset quick buttons for live presentation
    st.caption("Bấm nhanh các kịch bản mẫu để demo trước hội đồng:")
    btn_c1, btn_c2 = st.columns(2)
    btn_c3, btn_c4 = st.columns(2)
    
    quick_input = None
    with btn_c1:
        if st.button("🌊 Câu 1: Ngập trước HUTECH", use_container_width=True):
            quick_input = "Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe"
    with btn_c2:
        if st.button("✅ Đồng thuận D2 (N ≥ 2)", use_container_width=True):
            quick_input = "Đường D2 đoạn gần Hutech ngập 30cm xe chết máy"
    with btn_c3:
        if st.button("🕳️ Câu 2: Ổ gà Ung Văn Khiêm", use_container_width=True):
            quick_input = "Ung Văn Khiêm có ổ gà to ở làn xe máy"
    with btn_c4:
        if st.button("🚫 Câu 3: Tin rác / Thiếu địa chỉ", use_container_width=True):
            quick_input = "Trời mưa to quá"

    # Freeform Text Input
    user_text = st.text_input(
        "Hoặc nhập bất kỳ câu tiếng Việt đời thường nào:",
        value=quick_input or "",
        placeholder="Ví dụ: Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe"
    )

    if st.button("🚀 Xử lý & Bơm vào Pipeline", type="primary", use_container_width=True):
        if user_text.strip():
            # Process via M4 LLM Parser & Week 08 parse_hazard_input API
            t_report = simulated_now
            api_json = parse_hazard_input(user_text)
            parsed = extractor.parse(user_text, timestamp=t_report, offline_only=True)

            is_spam = (
                not api_json.get("is_valid")
                or parsed.confidence == 0.0
                or parsed.latitude is None
            )

            if is_spam:
                verified = False
            else:
                # Ensure geocoding resolved
                res_loc = resolver.resolve(parsed.street_name)
                if res_loc:
                    parsed.latitude = res_loc.latitude
                    parsed.longitude = res_loc.longitude
                    parsed.edge_ids = list(res_loc.candidate_edge_ids)
                # Ingest valid report through Consensus Bridge
                verified, _ = bridge.ingest_report(parsed)

            # Save to session history
            st.session_state.reports_history.append({
                "raw": user_text,
                "parsed": parsed,
                "api_json": api_json,
                "ignored": is_spam,
                "verified": verified,
                "time": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
                "time_s": t_report
            })
            st.rerun()

    # Detailed Inspection Card of latest report
    if st.session_state.reports_history:
        latest = st.session_state.reports_history[-1]
        p = latest["parsed"]
        is_ignored = latest.get("ignored", False)

        if is_ignored:
            status_html = '<span class="badge-ignored">⚫ TIN RÁC — TỰ ĐỘNG BỎ QUA</span>'
        elif latest["verified"]:
            status_html = '<span class="badge-verified">🟢 ĐÃ XÁC MINH & GHI VÀO OVERLAY (N ≥ 2)</span>'
        else:
            status_html = '<span class="badge-pending">🟡 ĐANG CHỜ ĐỒNG THUẬN (N < 2)</span>'

        coords_text = (
            f"({p.latitude:.5f}, {p.longitude:.5f})"
            if p.latitude is not None and p.longitude is not None
            else "Không có (Tin rác / Tự động bỏ qua)"
        )

        st.markdown(f"""
        <div class="metric-card">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <span style="font-weight:700; color:#1e293b; font-size:1rem;">Kết quả Bóc tách LLM gần nhất</span>
                {status_html}
            </div>
            <div style="font-size:0.88rem; color:#475569; line-height:1.6;">
                <b>Văn bản gốc:</b> <i>"{latest['raw']}"</i><br>
                <b>Trục đường chuẩn hóa:</b> <code>{p.street_name}</code> — <b>Tọa độ:</b> {coords_text}<br>
                <b>Loại sự cố:</b> <code>{p.hazard_type.value}</code> | <b>Mức độ:</b> <code>{p.severity.value}</code><br>
                <b>Mực nước bóc tách:</b> <b style="color:#2563eb;">{p.depth_m:.2f} m</b> (<code>{int(round(p.depth_m * 100))} cm</code>)<br>
                <b>Độ tin cậy:</b> <b>{p.confidence * 100:.0f}%</b> | <b>Cạnh OSMnx:</b> <code>{p.edge_ids[:3]}</code>
            </div>
        </div>
        """, unsafe_allow_html=True)

        if "api_json" in latest:
            with st.expander("🔍 Xem JSON trả về từ parse_hazard_input()", expanded=True):
                st.json(latest["api_json"])

    # Ingestion Feed History
    st.markdown("#### 📜 **Lịch Sử Tin Báo & Trạng Thái Đồng Thuận**")
    if not st.session_state.reports_history:
        st.info("Chưa có tin báo nào. Hãy bấm một nút kịch bản mẫu ở trên để xem quá trình xử lý!")
    else:
        for idx, item in enumerate(reversed(st.session_state.reports_history), 1):
            label_state = (
                "⚫ Bỏ qua (Tin rác)"
                if item.get("ignored")
                else ("🟢 Đạt đồng thuận (N ≥ 2)" if item["verified"] else "🟡 Chờ tin xác thực lân cận")
            )
            with st.expander(f"Tin #{len(st.session_state.reports_history) - idx + 1}: {item['parsed'].street_name} - {item['time']}", expanded=(idx == 1)):
                st.write(f"**Nội dung:** {item['raw']}")
                st.write(f"**Độ sâu:** {item['parsed'].depth_m} m | **Trạng thái:** {label_state}")

# === RIGHT COLUMN: OVERLAY PHYSICS & INTERACTIVE MAP (M6) ===
with col_right:
    st.markdown("### 🗺️ **2. Bản Đồ Trực Quan & Delta Overlay (M6)**")

    # Map Rendering using Folium
    center_lat, center_lon = 10.8016, 106.7160
    fmap = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=14,
        tiles="OpenStreetMap"
    )

    # If no hazards yet, show a friendly default pin on Binh Thanh center
    if not active_hazards:
        folium.Marker(
            location=[10.8016, 106.7115],
            popup="<b>Ngã tư Hàng Xanh</b><br>Khu vực thử nghiệm Bình Thạnh<br>Trạng thái: Khô ráo",
            tooltip="Bình Thạnh Pilot Area (Đang theo dõi)",
            icon=folium.Icon(color="blue", icon="info-sign")
        ).add_to(fmap)
    else:
        # Draw active hazards on map
        for h in active_hazards:
            street = getattr(h, "street_name", "Điểm sự cố")
            loc = resolver.resolve(street)
            lat, lon = (loc.latitude, loc.longitude) if loc else (10.8016, 106.7115)

            depth = getattr(h, "depth_m", 0.3)
            h_type = getattr(h, "hazard_type", "FLOOD")
            flags = getattr(h, "flags", set())
            is_closed = "CLOSED" in flags

            # Choose color
            if is_closed:
                color = "#ef4444"
            elif h_type == "POTHOLE" or depth >= 0.25:
                color = "#f59e0b"
            else:
                color = "#3b82f6"

            # Draw radius circle
            folium.Circle(
                location=[lat, lon],
                radius=100,
                color=color,
                fill=True,
                fill_color=color,
                fill_opacity=0.35,
                weight=2
            ).add_to(fmap)

            # Draw standard clean marker
            if is_closed:
                status_label = "CẤM XE (CLOSED)"
            elif h_type == "POTHOLE":
                status_label = "Ổ gà nguy hiểm (POTHOLE)"
            else:
                status_label = f"Ngập {depth:.2f} m"
            folium.Marker(
                location=[lat, lon],
                popup=f"<b>{street}</b><br>Loại: {h_type}<br>Mực nước: {depth:.2f} m<br>Trạng thái: {status_label}",
                tooltip=f"{street}: {status_label}",
                icon=folium.Icon(
                    color="red" if is_closed else "orange",
                    icon="warning-sign" if h_type == "POTHOLE" else "tint",
                )
            ).add_to(fmap)

    # Direct Reliable Native HTML Rendering
    components.html(fmap._repr_html_(), height=420)

    # Dynamic Delta Overlay Table
    st.markdown("#### ⚡ **Bảng Băm In-Memory Delta Overlay Đang Hoạt Động**")
    if not active_hazards:
        st.success("🟢 Tất cả các tuyến đường hiện đang KHÔ RÁO và THÔNG SUỐT (Chưa có điểm ngập nào đạt đồng thuận).")
    else:
        table_data = []
        for h in active_hazards:
            street = getattr(h, "street_name", "Không rõ")
            depth = getattr(h, "depth_m", 0.0)
            flags = ",".join(sorted(list(getattr(h, "flags", []))))
            is_closed = "CLOSED" in flags
            table_data.append({
                "Tuyến đường": street,
                "Loại sự cố": getattr(h, "hazard_type", "FLOOD"),
                "Mực nước H(t)": f"{depth:.3f} m",
                "Mức độ": getattr(h, "severity", "HIGH"),
                "Cờ an toàn": "🔴 CẤM XE (CLOSED)" if is_closed else "🟡 LƯU THÔNG CẨN THẬN",
                "Tiêu thoát": "Đóng băng (Triều cao)" if overlay.safety_hold_active else "Đang tiêu thoát mũ"
            })
        st.dataframe(table_data, use_container_width=True)

# Footer Explanation for Graders
st.markdown("---")
with st.expander("🎓 **Giải thích Kỹ Thuật cho Buổi Demo (Computational Thinking & Architecture)**", expanded=True):
    st.markdown("""
    1. **M4 - LLM Extraction & Spatial Snapping:**
       - Bóc tách tự động các tin báo tiếng Việt đời thường, nhận diện các đơn vị đo lường linh hoạt (`cm`, `m`, `phân`, `lút bánh xe` = 50cm, `nửa bánh` = 30cm).
       - Giải quyết nhập nhằng không gian: Thuật toán ưu tiên đường trục chính (+60m) và phạt đường hẻm phụ (-25m) để tránh gán nhầm vị trí ngập vào hẻm nhánh.
    2. **M4 - Spatio-Temporal Quorum Filter (Tích hợp Trung Duy):**
       - Lọc nhiễu tin ảo bằng quy tắc $N \\ge 2$ trong bán kính 50m và cửa sổ 5 phút. Tin đơn lẻ nằm ở trạng thái chờ; tin xác thực thứ 2 xuất hiện sẽ kích hoạt cam kết vào bộ nhớ.
    3. **M6 - In-Memory Delta Overlay & Vật Lý Tiêu Thoát:**
       - Tách biệt hoàn toàn với cache đồ thị tĩnh OSMnx, đảm bảo tra cứu $O(1)$ phi khóa (lock-free read) cho bộ định tuyến Dijkstra / $A^*$.
       - Mô hình suy giảm mũ thực tế: $H(t) = H_{\\text{peak}} \\cdot e^{-\\lambda \\Delta t}$. Tự động mở đường lũy tiến khi nước rút dưới ngưỡng an toàn và xóa hoàn toàn khỏi bộ nhớ RAM khi $H(t) < 0.05\\text{ m}$.
       - Khóa an toàn thủy văn (Safety Hold): Khi trạm đo triều Phú An $\\ge 1.60\\text{ m}$, quá trình tiêu thoát tự động đóng băng tại mức đỉnh để bảo vệ tính mạng người đi đường.
    """)
