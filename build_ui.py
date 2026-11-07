import json
import sys
from pathlib import Path

ROOT = Path(r"D:\Dev\APCS\CS\CS252\CS252-Group6")
sys.path.insert(0, str(ROOT / "src"))
from smartroute.crowd_consensus.dataset import VEHICLE_CATALOG

catalog_json = json.dumps(VEHICLE_CATALOG, ensure_ascii=False)
routes_json = (ROOT / "data" / "precomputed_routes.json").read_text(encoding="utf-8")

html = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>SmartRoute - Bản Đồ Điều Hướng Đô Thị</title>
  <!-- Leaflet CSS & JS -->
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <!-- Google Fonts: Be Vietnam Pro (Chuẩn typography tiếng Việt không bao giờ lỗi font) -->
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:ital,wght@0,400;0,500;0,600;0,700;1,400&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>
    * {
      margin: 0;
      padding: 0;
      box-sizing: border-box;
      font-family: 'Be Vietnam Pro', 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
    }
    body, html {
      width: 100%;
      height: 100%;
      overflow: hidden;
      background-color: #f8fafc;
      color: #0f172a;
    }
    #map {
      width: 100%;
      height: 100%;
      z-index: 1;
    }

    /* Floating Search & Routing Panel (Google Maps Style) */
    .search-panel {
      position: absolute;
      top: 20px;
      left: 20px;
      width: 420px;
      max-width: calc(100vw - 40px);
      background: #ffffff;
      border-radius: 16px;
      box-shadow: 0 10px 30px -5px rgba(0, 0, 0, 0.12), 0 4px 6px -2px rgba(0, 0, 0, 0.05);
      z-index: 1000;
      border: 1px solid #e2e8f0;
      overflow: visible;
      transition: all 0.28s cubic-bezier(0.4, 0, 0.2, 1);
    }
    .panel-header {
      padding: 14px 18px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      border-bottom: 1px solid #f1f5f9;
    }
    .brand-title {
      font-size: 1.05rem;
      font-weight: 700;
      color: #0f172a;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .brand-logo-icon {
      width: 22px;
      height: 22px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: #2563eb;
    }
    .header-actions {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .user-avatar-btn {
      width: 32px;
      height: 32px;
      border-radius: 50%;
      background: #eff6ff;
      border: 1px solid #bfdbfe;
      color: #2563eb;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: all 0.2s;
    }
    .user-avatar-btn:hover {
      background: #dbeafe;
      transform: scale(1.05);
    }
    .btn-toggle-panel {
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      width: 28px;
      height: 28px;
      border-radius: 8px;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      color: #64748b;
      transition: all 0.2s;
    }
    .btn-toggle-panel:hover {
      background: #f1f5f9;
      color: #0f172a;
    }
    .collapsed-summary {
      display: none;
      font-size: 0.85rem;
      font-weight: 600;
      color: #2563eb;
      margin-left: 8px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      max-width: 200px;
    }

    /* Collapsed state of top search panel */
    .search-panel.collapsed {
      width: auto;
      max-width: calc(100vw - 40px);
    }
    .search-panel.collapsed .panel-header {
      border-bottom: none;
    }
    .search-panel.collapsed .collapsible-body {
      display: none;
    }
    .search-panel.collapsed .collapsed-summary {
      display: inline-block;
    }

    .collapsible-body {
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }

    /* Origin & Destination Inputs */
    .routing-inputs {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .route-visual {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: space-between;
      height: 70px;
      padding: 4px 0;
    }
    .dot-origin {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      background: #10b981;
      box-shadow: 0 0 0 3px #d1fae5;
    }
    .route-line {
      width: 2px;
      flex-grow: 1;
      background: #cbd5e1;
      margin: 4px 0;
    }
    .dot-destination {
      width: 10px;
      height: 10px;
      border-radius: 2px;
      background: #ef4444;
      box-shadow: 0 0 0 3px #fee2e2;
    }

    .input-fields {
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .input-box {
      width: 100%;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      padding: 9px 12px;
      border-radius: 10px;
      font-size: 0.88rem;
      color: #1e293b;
      outline: none;
      transition: all 0.2s;
      cursor: pointer;
    }
    .input-box:focus {
      background: #ffffff;
      border-color: #2563eb;
      box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
    }

    /* Current Vehicle Status Bar (Clean & Professional) */
    .current-vehicle-bar {
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 10px;
      padding: 9px 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      cursor: pointer;
      transition: all 0.2s;
    }
    .current-vehicle-bar:hover {
      background: #f1f5f9;
      border-color: #cbd5e1;
    }
    .current-vehicle-left {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 0.85rem;
      font-weight: 600;
      color: #1e293b;
    }
    .current-vehicle-spec {
      font-size: 0.76rem;
      color: #64748b;
      font-weight: 500;
    }
    .btn-change-veh {
      font-size: 0.78rem;
      font-weight: 600;
      color: #2563eb;
      background: #eff6ff;
      padding: 3px 8px;
      border-radius: 6px;
      border: 1px solid #bfdbfe;
      transition: all 0.15s;
    }
    .btn-change-veh:hover {
      background: #dbeafe;
    }

    /* Departure Time Selector (Clean, Typeable & Scrollable Wheel on Mobile) */
    .departure-time-bar {
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 10px;
      padding: 8px 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }
    .departure-time-label {
      display: flex;
      align-items: center;
      gap: 7px;
      font-size: 0.82rem;
      font-weight: 600;
      color: #334155;
    }
    .departure-time-controls {
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .time-input-wheel {
      background: #ffffff;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 4px 8px;
      font-size: 0.88rem;
      font-weight: 600;
      color: #1e293b;
      outline: none;
      cursor: pointer;
      transition: all 0.2s;
    }
    .time-input-wheel:focus {
      border-color: #2563eb;
      box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.15);
    }
    .btn-time-now {
      font-size: 0.74rem;
      font-weight: 600;
      color: #2563eb;
      background: #eff6ff;
      border: 1px solid #bfdbfe;
      border-radius: 6px;
      padding: 5px 8px;
      cursor: pointer;
      transition: all 0.15s;
      white-space: nowrap;
    }
    .btn-time-now:hover {
      background: #dbeafe;
    }

    /* Search Action Button */
    .btn-find-route {
      background: #2563eb;
      color: #ffffff;
      border: none;
      border-radius: 10px;
      padding: 11px 16px;
      font-size: 0.92rem;
      font-weight: 600;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      cursor: pointer;
      box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25);
      transition: all 0.2s;
    }
    .btn-find-route:hover {
      background: #1d4ed8;
      box-shadow: 0 6px 16px rgba(37, 99, 235, 0.35);
    }

    /* Floating Bottom ETA Card */
    .bottom-card {
      position: absolute;
      bottom: 24px;
      left: 20px;
      width: 420px;
      max-width: calc(100vw - 40px);
      background: #ffffff;
      border-radius: 16px;
      box-shadow: 0 10px 30px -5px rgba(0, 0, 0, 0.12), 0 4px 6px -2px rgba(0, 0, 0, 0.05);
      z-index: 1000;
      border: 1px solid #e2e8f0;
      overflow: hidden;
      transition: all 0.28s cubic-bezier(0.4, 0, 0.2, 1);
    }
    .eta-header {
      padding: 14px 18px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      background: #ffffff;
    }
    .eta-main {
      display: flex;
      align-items: baseline;
      gap: 8px;
    }
    .eta-time {
      font-size: 1.45rem;
      font-weight: 700;
      color: #059669;
    }
    .eta-distance {
      font-size: 0.9rem;
      color: #64748b;
      font-weight: 500;
    }
    .eta-right {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .status-tag {
      background: #ecfdf5;
      color: #059669;
      font-size: 0.78rem;
      font-weight: 600;
      padding: 4px 10px;
      border-radius: 20px;
      display: flex;
      align-items: center;
      gap: 5px;
      border: 1px solid #a7f3d0;
    }

    .bottom-card-body {
      padding: 0 18px 16px 18px;
    }

    /* Google Maps Route Switcher Tabs */
    .route-tabs-container {
      display: flex;
      gap: 8px;
      margin-bottom: 12px;
    }
    .route-tab {
      flex: 1;
      padding: 8px 10px;
      border-radius: 10px;
      border: 1.5px solid #e2e8f0;
      background: #f8fafc;
      cursor: pointer;
      transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
      display: flex;
      flex-direction: column;
      gap: 3px;
      text-align: left;
    }
    .route-tab:hover {
      background: #f1f5f9;
      border-color: #cbd5e1;
    }
    .route-tab.active {
      background: #eff6ff;
      border-color: #2563eb;
      box-shadow: 0 2px 8px rgba(37, 99, 235, 0.12);
    }
    .route-tab.tab-danger {
      border-color: #fecaca;
      background: #fffafa;
    }
    .route-tab.tab-danger .route-tab-title {
      color: #b91c1c;
    }
    .route-tab.tab-danger .route-tab-meta {
      color: #ef4444;
    }
    .route-tab.active.tab-danger {
      background: #fef2f2;
      border-color: #dc2626;
      box-shadow: 0 2px 8px rgba(220, 38, 38, 0.15);
    }
    .route-tab-title {
      font-size: 0.78rem;
      font-weight: 700;
      color: #1e293b;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .route-tab.active .route-tab-title {
      color: #1d4ed8;
    }
    .route-tab.active.tab-danger .route-tab-title {
      color: #b91c1c;
    }
    .route-tab-meta {
      font-size: 0.72rem;
      font-weight: 600;
      color: #64748b;
    }
    .route-tab.active .route-tab-meta {
      color: #2563eb;
    }
    .route-tab.active.tab-danger .route-tab-meta {
      color: #dc2626;
    }
      color: #dc2626;
    }

    /* Route Alert Container */
    .route-alert {
      background: #f8fafc;
      border-radius: 10px;
      padding: 10px 12px;
      display: flex;
      align-items: flex-start;
      gap: 10px;
      border-left: 4px solid #2563eb;
      font-size: 0.82rem;
      line-height: 1.45;
      color: #334155;
    }

    /* Collapsed state of bottom card */
    .bottom-card.collapsed .bottom-card-body {
      display: none;
    }
    .bottom-card.collapsed {
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
    }

    /* Modal Styling */
    .modal-backdrop {
      position: fixed;
      top: 0;
      left: 0;
      width: 100vw;
      height: 100vh;
      background: rgba(15, 23, 42, 0.6);
      backdrop-filter: blur(4px);
      z-index: 2000;
      display: none;
      align-items: center;
      justify-content: center;
      padding: 20px;
    }
    .modal-card {
      background: #ffffff;
      width: 100%;
      border-radius: 16px;
      padding: 22px;
      box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.1);
    }
    .modal-title {
      font-size: 1.18rem;
      font-weight: 700;
      color: #0f172a;
    }

    /* Modal Vehicle Picker List */
    .modal-vehicle-list {
      max-height: 250px;
      overflow-y: auto;
      border: 1px solid #e2e8f0;
      border-radius: 10px;
      background: #f8fafc;
      padding: 6px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .modal-veh-item {
      padding: 9px 12px;
      border-radius: 8px;
      background: #ffffff;
      border: 1.5px solid #e2e8f0;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: space-between;
      transition: all 0.15s;
    }
    .modal-veh-item:hover {
      background: #eff6ff;
      border-color: #93c5fd;
    }
    .modal-veh-item.selected {
      background: #eff6ff;
      border-color: #2563eb;
      box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.15);
    }
    .veh-item-left {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .veh-icon-badge {
      font-size: 1.2rem;
      flex-shrink: 0;
    }
    .veh-model-name {
      font-size: 0.88rem;
      font-weight: 600;
      color: #1e293b;
    }
    .veh-badge-hsafe {
      font-size: 0.78rem;
      font-weight: 600;
      color: #2563eb;
      background: #dbeafe;
      padding: 3px 9px;
      border-radius: 12px;
      white-space: nowrap;
    }

    @media (max-width: 640px) {
      .search-panel {
        top: 10px;
        left: 10px;
        width: calc(100vw - 20px);
      }
      .bottom-card {
        bottom: 15px;
        left: 10px;
        width: calc(100vw - 20px);
      }
    }
  </style>
</head>
<body>

  <!-- Fullscreen Leaflet Map -->
  <div id="map"></div>

  <!-- Floating Search & Routing Panel (Google Maps Style) -->
  <div class="search-panel" id="searchPanel">
    <!-- Panel Header -->
    <div class="panel-header">
      <div class="brand-title">
        <div class="brand-logo-icon">
          <svg class="icon" style="width:20px; height:20px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
        </div>
        <span>SmartRoute</span>
        <div class="collapsed-summary" id="collapsedSummary">Hàng Xanh ➔ ĐH Ngoại Thương</div>
      </div>

      <div class="header-actions">
        <!-- User Avatar Icon -->
        <button class="user-avatar-btn" onclick="openLogin()" id="avatarBtn" title="Cài đặt">
          <svg class="icon" style="width:16px; height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
        </button>

        <!-- Toggle Collapse Up/Down Button -->
        <button class="btn-toggle-panel" onclick="toggleTopPanel()" id="topToggleBtn" title="Thu gọn / Mở rộng">
          <svg class="icon" id="topChevronIcon" style="width:16px; height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="18 15 12 9 6 15"/></svg>
        </button>
      </div>
    </div>

    <!-- Collapsible Body Content -->
    <div class="collapsible-body" id="collapsibleTopBody">
      <!-- Inputs -->
      <div class="routing-inputs">
        <div class="route-visual">
          <div class="dot-origin"></div>
          <div class="route-line"></div>
          <div class="dot-destination"></div>
        </div>
        <div class="input-fields">
          <select id="originSelect" class="input-box" onchange="updateSummaryText()">
            <option value="hang_xanh" selected>Ngã tư Hàng Xanh</option>
            <option value="ba_chieu">Chợ Bà Chiểu</option>
            <option value="hutech">Đại học HUTECH (Điện Biên Phủ)</option>
            <option value="bx_mien_dong">Bến xe Miền Đông</option>
            <option value="binh_trieu">Cầu Bình Triệu</option>
          </select>
          <select id="destSelect" class="input-box" onchange="updateSummaryText()">
            <option value="ftu2" selected>ĐH Ngoại Thương CS2 (Nguyễn Gia Trí)</option>
            <option value="landmark81">Landmark 81 (Vinhomes)</option>
            <option value="ung_van_khiem">Đường Ung Văn Khiêm</option>
            <option value="thanh_da">Bán đảo Thanh Đa</option>
            <option value="hang_xanh">Ngã tư Hàng Xanh</option>
          </select>
        </div>
      </div>

      <!-- Current Vehicle Display (Configured in Profile) -->
      <div class="current-vehicle-bar" onclick="openLogin()" title="Bấm để đổi phương tiện">
        <div class="current-vehicle-left">
          <span id="currentVehIcon">🛵</span>
          <span id="currentVehName">Honda Vision</span>
          <span class="current-vehicle-spec" id="currentVehSpec">(Chịu ngập: 20 cm)</span>
        </div>
        <span class="btn-change-veh">Đổi xe</span>
      </div>

      <!-- Departure Time Selector (Native wheel/drum picker on mobile & typeable) -->
      <div class="departure-time-bar">
        <div class="departure-time-label">
          <svg class="icon" style="width:16px; height:16px; color:#2563eb;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
          <span>Khởi hành lúc:</span>
        </div>
        <div class="departure-time-controls">
          <input type="time" id="departureTimeInput" class="time-input-wheel" value="17:30" onchange="executeRouting()">
          <button type="button" class="btn-time-now" onclick="setCurrentTime()" title="Lấy theo giờ hiện tại">Bây giờ</button>
        </div>
      </div>

      <!-- Action Button -->
      <button class="btn-find-route" onclick="executeRouting()">
        <svg class="icon" style="width:16px; height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="3 11 22 2 13 21 11 13 3 11"/></svg>
        <span>Tìm Đường Nhanh & An Toàn</span>
      </button>
    </div>
  </div>

  <!-- Bottom Navigation Card (Google Maps ETA Summary) -->
  <div class="bottom-card" id="bottomCard">
    <div class="eta-header">
      <div class="eta-main">
        <div class="eta-time" id="etaTime">4 phút</div>
        <div class="eta-distance" id="etaDistance">• 1.9 km</div>
      </div>
      <div class="eta-right">
        <div class="status-tag" id="statusTag">
          <span id="statusTagText">Lộ trình an toàn</span>
        </div>
        <!-- Collapse Bottom Card Button -->
        <button class="btn-toggle-panel" onclick="toggleBottomCard()" id="bottomToggleBtn" title="Thu gọn / Mở rộng">
          <svg class="icon" id="bottomChevronIcon" style="width:16px; height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>
        </button>
      </div>
    </div>

    <div class="bottom-card-body" id="bottomCardBody">
      <!-- Google Maps Multi-Route Selector Tabs -->
      <div class="route-tabs-container" id="routeTabsContainer" style="display:none;"></div>

      <div class="route-alert" id="routeAlert">
        <div id="routeAlertText">
          Đang tính toán lộ trình tối ưu theo thời gian thực...
        </div>
      </div>
    </div>
  </div>

  <!-- User Setup Modal -->
  <div id="loginModal" class="modal-backdrop">
    <div class="modal-card" style="max-width: 440px; max-height: 90vh; display: flex; flex-direction: column;">
      <div class="modal-title" style="margin-bottom: 14px;">Cài đặt</div>
      
      <form onsubmit="handleLogin(event)" style="display:flex; flex-direction:column; gap:14px; flex:1; min-height:0;">
        <div>
          <label style="font-size:0.78rem; font-weight:600; color:#475569; display:block; margin-bottom:5px;">Tên tài khoản</label>
          <input type="text" id="usernameInput" value="hoanglong" class="input-box" required>
        </div>

        <div style="flex: 1; display:flex; flex-direction:column; min-height:0;">
          <div style="margin-bottom:6px;">
            <label style="font-size:0.78rem; font-weight:600; color:#475569; display:block;">Chọn phương tiện</label>
          </div>

          <!-- Search Filter Box inside Modal -->
          <div style="position:relative; margin-bottom:8px;">
            <input type="text" id="modalVehicleSearch" class="input-box" placeholder="Tìm tên xe: Vision, SH, Wave, Vios, VF 3, Ranger..." oninput="filterModalVehicles(this.value)" autocomplete="off">
            <button type="button" onclick="clearModalSearch()" id="clearModalSearchBtn" style="position:absolute; right:10px; top:50%; transform:translateY(-50%); background:none; border:none; font-size:16px; color:#94a3b8; cursor:pointer; display:none;">&times;</button>
          </div>

          <!-- Scrollable Vehicle List -->
          <div id="modalVehicleList" class="modal-vehicle-list"></div>
        </div>

        <div style="display:flex; gap:10px; margin-top:6px; padding-top:10px; border-top:1px solid #f1f5f9;">
          <button type="button" onclick="closeLogin()" style="flex:1; background:#f1f5f9; border:none; border-radius:8px; padding:10px; font-size:0.88rem; font-weight:600; color:#475569; cursor:pointer;">Đóng</button>
          <button type="submit" style="flex:1; background:#2563eb; border:none; border-radius:8px; padding:10px; font-size:0.88rem; font-weight:600; color:#fff; cursor:pointer;">Lưu Thiết Lập</button>
        </div>
      </form>
    </div>
  </div>

  <script>
    // Embedded Precomputed Routes
    const ROUTES = """ + routes_json + """;

    // Vehicle Catalog
    const VEHICLE_CATALOG = """ + catalog_json + """;

    const LANDMARKS = {
      "hang_xanh": { name: "Ngã tư Hàng Xanh", lat: 10.8016, lon: 106.7115 },
      "hutech": { name: "ĐH HUTECH", lat: 10.8021, lon: 106.7145 },
      "ftu2": { name: "ĐH Ngoại Thương CS2", lat: 10.8048, lon: 106.7176 },
      "landmark81": { name: "Landmark 81", lat: 10.7950, lon: 106.7218 },
      "ba_chieu": { name: "Chợ Bà Chiểu", lat: 10.8005, lon: 106.6974 },
      "ung_van_khiem": { name: "Đường Ung Văn Khiêm", lat: 10.8080, lon: 106.7180 },
      "bx_mien_dong": { name: "Bến xe Miền Đông", lat: 10.8143, lon: 106.7117 },
      "binh_trieu": { name: "Cầu Bình Triệu", lat: 10.8183, lon: 106.7134 },
      "thanh_da": { name: "Bán đảo Thanh Đa", lat: 10.8297, lon: 106.7360 }
    };

    const TIER_ICONS = {
      "SCOOTER_AUTO": "🛵",
      "MOTORBIKE_MANUAL": "🏍️",
      "SEDAN": "🚗",
      "SUV": "🚙"
    };

    let map, routeLayer, floodCircle, hazardMarker, startMarker, endMarker;
    let selectedVehicleIndex = 0;
    let activeVehicle = VEHICLE_CATALOG[0];

    function initMap() {
      map = L.map('map', {
        zoomControl: false
      }).setView([10.8080, 106.7160], 14);

      L.control.zoom({ position: 'bottomright' }).addTo(map);

      // OpenStreetMap Tiles (FOSSGIS / OpenStreetMap Foundation 100% Free & Legal)
      L.tileLayer('https://tile.openstreetmap.de/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      }).addTo(map);

      updateSummaryText();
    }

    function initVehicleCatalog() {
      const visionIdx = VEHICLE_CATALOG.findIndex(v => v.brand === "Honda" && v.model.toLowerCase().includes("vision"));
      if (visionIdx >= 0) {
        selectedVehicleIndex = visionIdx;
        activeVehicle = VEHICLE_CATALOG[visionIdx];
      }
      renderModalVehicleList(VEHICLE_CATALOG);
      updateCurrentVehicleDisplay();
    }

    function renderModalVehicleList(list) {
      const container = document.getElementById('modalVehicleList');
      if (!container) return;
      
      if (list.length === 0) {
        container.innerHTML = '<div style="padding:20px; text-align:center; color:#94a3b8; font-size:0.82rem;">Không tìm thấy dòng xe phù hợp.</div>';
        return;
      }

      container.innerHTML = list.map(v => {
        const globalIdx = VEHICLE_CATALOG.indexOf(v);
        const isSel = (globalIdx === selectedVehicleIndex);
        const icon = TIER_ICONS[v.tier] || "🛵";
        const hCm = Math.round(v.h_safe_m * 100);
        return `
          <div class="modal-veh-item ${isSel ? 'selected' : ''}" onclick="selectModalVehicle(${globalIdx})" id="modalVehItem_${globalIdx}">
            <div class="veh-item-left">
              <span class="veh-icon-badge">${icon}</span>
              <span class="veh-model-name">${v.brand} ${v.model}</span>
            </div>
            <div class="veh-badge-hsafe">Chịu ngập: ${hCm} cm</div>
          </div>
        `;
      }).join('');
    }

    function filterModalVehicles(query) {
      const q = query.toLowerCase().trim();
      const clearBtn = document.getElementById('clearModalSearchBtn');
      if (clearBtn) clearBtn.style.display = q ? 'block' : 'none';

      if (!q) {
        renderModalVehicleList(VEHICLE_CATALOG);
        return;
      }

      const filtered = VEHICLE_CATALOG.filter(v => {
        const full = (v.brand + ' ' + v.model).toLowerCase();
        return full.includes(q) || v.model.toLowerCase().includes(q) || v.brand.toLowerCase().includes(q);
      });

      renderModalVehicleList(filtered);
    }

    function clearModalSearch() {
      const inp = document.getElementById('modalVehicleSearch');
      if (inp) {
        inp.value = '';
        filterModalVehicles('');
        inp.focus();
      }
    }

    function selectModalVehicle(idx) {
      selectedVehicleIndex = idx;
      activeVehicle = VEHICLE_CATALOG[idx];
      document.querySelectorAll('.modal-veh-item').forEach(el => el.classList.remove('selected'));
      const activeEl = document.getElementById(`modalVehItem_${idx}`);
      if (activeEl) activeEl.classList.add('selected');
    }

    function updateCurrentVehicleDisplay() {
      if (!activeVehicle) return;
      const icon = TIER_ICONS[activeVehicle.tier] || "🛵";
      const hCm = Math.round(activeVehicle.h_safe_m * 100);
      document.getElementById('currentVehIcon').innerText = icon;
      document.getElementById('currentVehName').innerText = `${activeVehicle.brand} ${activeVehicle.model}`;
      document.getElementById('currentVehSpec').innerText = `(Chịu ngập: ${hCm} cm)`;
    }

    function setCurrentTime() {
      const now = new Date();
      const h = String(now.getHours()).padStart(2, '0');
      const m = String(now.getMinutes()).padStart(2, '0');
      const input = document.getElementById('departureTimeInput');
      if (input) {
        input.value = `${h}:${m}`;
        executeRouting();
      }
    }

    function handleLogin(e) {
      e.preventDefault();
      const user = document.getElementById('usernameInput').value || 'hoanglong';
      document.getElementById('avatarBtn').title = `Tài khoản: ${user}`;
      document.getElementById('loginModal').style.display = 'none';

      updateCurrentVehicleDisplay();
      executeRouting();
    }

    function openLogin() {
      document.getElementById('loginModal').style.display = 'flex';
      const searchInp = document.getElementById('modalVehicleSearch');
      if (searchInp) {
        searchInp.value = '';
        filterModalVehicles('');
      }
      setTimeout(() => {
        const activeItem = document.getElementById(`modalVehItem_${selectedVehicleIndex}`);
        if (activeItem) {
          activeItem.scrollIntoView({ block: 'center', behavior: 'smooth' });
        }
      }, 100);
    }

    function closeLogin() {
      document.getElementById('loginModal').style.display = 'none';
    }

    function toggleTopPanel() {
      const panel = document.getElementById('searchPanel');
      const icon = document.getElementById('topChevronIcon');
      panel.classList.toggle('collapsed');
      if (panel.classList.contains('collapsed')) {
        icon.innerHTML = '<polyline points="6 9 12 15 18 9"/>';
      } else {
        icon.innerHTML = '<polyline points="18 15 12 9 6 15"/>';
      }
    }

    function toggleBottomCard() {
      const card = document.getElementById('bottomCard');
      const icon = document.getElementById('bottomChevronIcon');
      card.classList.toggle('collapsed');
      if (card.classList.contains('collapsed')) {
        icon.innerHTML = '<polyline points="18 15 12 9 6 15"/>';
      } else {
        icon.innerHTML = '<polyline points="6 9 12 15 18 9"/>';
      }
    }

    function updateSummaryText() {
      const orig = document.getElementById('originSelect');
      const dest = document.getElementById('destSelect');
      const origName = orig.options[orig.selectedIndex].text.split('(')[0].trim();
      const destName = dest.options[dest.selectedIndex].text.split('(')[0].trim();
      document.getElementById('collapsedSummary').innerText = `${origName} ➔ ${destName}`;
    }

    let activeRouteLayer = null;
    let altRouteLayer = null;
    let currentRouteList = [];
    let selectedRouteIndex = 0;

    function selectActiveRoute(idx) {
      if (!currentRouteList || currentRouteList.length <= idx) return;
      selectedRouteIndex = idx;
      const r = currentRouteList[idx];

      // Update Tabs UI
      const tabs = document.querySelectorAll('.route-tab');
      tabs.forEach((tab, i) => {
        if (i === idx) {
          tab.classList.add('active');
        } else {
          tab.classList.remove('active');
        }
      });

      // Update Map Polyline styles
      if (activeRouteLayer && altRouteLayer) {
        const r0 = currentRouteList[0];
        const r1 = currentRouteList[1];

        if (idx === 0) {
          // Route 0 is active
          activeRouteLayer.setStyle({
            color: r0.hasFlood ? '#dc2626' : '#2563eb',
            weight: 6,
            opacity: 0.95
          });
          activeRouteLayer.bringToFront();

          // Route 1 is inactive
          altRouteLayer.setStyle({
            color: r1.hasFlood ? '#ef4444' : '#60a5fa',
            weight: 5,
            opacity: r1.hasFlood ? 0.85 : 0.60
          });
        } else {
          // Route 1 is active
          altRouteLayer.setStyle({
            color: r1.hasFlood ? '#dc2626' : '#2563eb',
            weight: 6,
            opacity: 0.95
          });
          altRouteLayer.bringToFront();

          // Route 0 is inactive
          activeRouteLayer.setStyle({
            color: r0.hasFlood ? '#ef4444' : '#60a5fa',
            weight: 5,
            opacity: r0.hasFlood ? 0.85 : 0.60
          });
        }
      }

      // Update ETA Time & Distance
      const etaTimeEl = document.getElementById('etaTime');
      const etaDistEl = document.getElementById('etaDistance');
      const statusTag = document.getElementById('statusTag');
      const statusTagText = document.getElementById('statusTagText');
      const alertBox = document.getElementById('routeAlert');
      const alertText = document.getElementById('routeAlertText');

      etaTimeEl.innerText = `${r.etaMinutes} phút`;
      etaDistEl.innerText = `• ${r.distKm} km`;

      if (r.hasFlood) {
        etaTimeEl.style.color = '#dc2626';
        statusTag.style.background = '#fef2f2';
        statusTag.style.color = '#dc2626';
        statusTag.style.borderColor = '#fecaca';
        statusTagText.innerText = 'Nguy cơ ngập';
        alertBox.style.borderLeftColor = '#dc2626';
        alertText.innerHTML = r.alertHtml;
      } else {
        etaTimeEl.style.color = '#059669';
        statusTag.style.background = '#ecfdf5';
        statusTag.style.color = '#059669';
        statusTag.style.borderColor = '#a7f3d0';
        statusTagText.innerText = 'Lộ trình an toàn';
        alertBox.style.borderLeftColor = '#2563eb';
        alertText.innerHTML = r.alertHtml;
      }
    }

    async function executeRouting() {
      const orig = document.getElementById('originSelect').value;
      const dest = document.getElementById('destSelect').value;
      const vehTier = activeVehicle ? activeVehicle.tier : 'SCOOTER_AUTO';
      const hSafeM = activeVehicle ? activeVehicle.h_safe_m : 0.20;
      const hSafeCm = Math.round(hSafeM * 100);
      const vehName = activeVehicle ? `${activeVehicle.brand} ${activeVehicle.model}` : 'Honda Vision';

      // Read selected departure time (e.g. "17:30")
      const timeVal = document.getElementById('departureTimeInput').value || '17:30';
      const timeParts = timeVal.split(':');
      const hour = parseInt(timeParts[0], 10);
      const minute = parseInt(timeParts[1] || '0', 10);

      // Tide prediction model: Peak tide occurs during afternoon rush (16:30 - 19:15)
      const isPeakTide = (hour >= 16 && (hour < 19 || (hour === 19 && minute <= 15)));
      const scen = isPeakTide ? 'flood' : 'dry';

      updateSummaryText();

      // Clear layers
      if (activeRouteLayer) map.removeLayer(activeRouteLayer);
      if (altRouteLayer) map.removeLayer(altRouteLayer);
      if (routeLayer) map.removeLayer(routeLayer);
      if (floodCircle) map.removeLayer(floodCircle);
      if (hazardMarker) map.removeLayer(hazardMarker);
      if (startMarker) map.removeLayer(startMarker);
      if (endMarker) map.removeLayer(endMarker);
      activeRouteLayer = null;
      altRouteLayer = null;

      const pA = LANDMARKS[orig];
      const pB = LANDMARKS[dest];

      // Origin Marker (A - Green pin)
      const startIcon = L.divIcon({
        className: 'custom-pin',
        html: '<div style="width:24px; height:24px; background:#10b981; border:3px solid #fff; border-radius:50%; box-shadow:0 3px 8px rgba(0,0,0,0.3); display:flex; align-items:center; justify-content:center; color:#fff; font-size:11px; font-weight:700;">A</div>',
        iconSize: [24, 24],
        iconAnchor: [12, 12]
      });
      startMarker = L.marker([pA.lat, pA.lon], { icon: startIcon }).addTo(map);

      // Destination Marker (B - Red pin)
      const endIcon = L.divIcon({
        className: 'custom-pin',
        html: '<div style="width:24px; height:24px; background:#ef4444; border:3px solid #fff; border-radius:50%; box-shadow:0 3px 8px rgba(0,0,0,0.3); display:flex; align-items:center; justify-content:center; color:#fff; font-size:11px; font-weight:700;">B</div>',
        iconSize: [24, 24],
        iconAnchor: [12, 12]
      });
      endMarker = L.marker([pB.lat, pB.lon], { icon: endIcon }).addTo(map);

      // Try Fetching Live Server Backend
      let data = null;
      try {
        const resp = await fetch(`/api/route?orig=${orig}&dest=${dest}&veh=${vehTier}&time=${timeVal}`);
        if (resp.ok) {
          data = await resp.json();
        }
      } catch (e) {
        console.log('Server API offline, using embedded precomputed routing:', e);
      }

      const isFlooded = (scen === 'flood');
      let floodDepthCm = 32;

      if (data && data.flood_depth_cm) {
        floodDepthCm = data.flood_depth_cm;
      }

      const isBlocked = isFlooded && (hSafeM < (floodDepthCm / 100));

      if (isFlooded) {
        const fLat = 10.8059, fLon = 106.7160;
        const color = isBlocked ? '#ef4444' : '#f59e0b';

        floodCircle = L.circle([fLat, fLon], {
          radius: 125,
          color: color,
          fillColor: color,
          fillOpacity: 0.25,
          weight: 2
        }).addTo(map);

        const hazardIcon = L.divIcon({
          className: 'hazard-badge',
          html: `<div style="background:${color}; color:#fff; padding:4px 8px; border-radius:12px; font-size:11px; font-weight:700; box-shadow:0 2px 6px rgba(0,0,0,0.25); white-space:nowrap;">Ngập ${floodDepthCm} cm</div>`,
          iconAnchor: [35, 12]
        });
        hazardMarker = L.marker([fLat, fLon], { icon: hazardIcon }).addTo(map);
      }

      // Retrieve both Safe and Direct Route Data from precomputed dictionary
      const safeKey = `${orig}_${dest}_${vehTier}_flood`;
      const directKey = `${orig}_${dest}_${vehTier}_dry`;
      
      const safeRoute = ROUTES[safeKey] || ROUTES[`${orig}_${dest}_SCOOTER_AUTO_flood`];
      const directRoute = ROUTES[directKey] || ROUTES[`${orig}_${dest}_SCOOTER_AUTO_dry`];

      currentRouteList = [];
      const hasDetour = safeRoute && directRoute && (safeRoute.distance_m !== directRoute.distance_m);

      if (isFlooded && isBlocked && hasDetour) {
        // Route 0: Recommended Safe Route (Bypass via Dien Bien Phu)
        const dur0 = safeRoute.total_time_s || 320;
        const dist0 = safeRoute.distance_m || 2900;
        currentRouteList.push({
          title: 'Né ngập (Đề xuất)',
          etaMinutes: Math.max(1, Math.round(dur0 / 60)),
          distKm: (dist0 / 1000).toFixed(1),
          coords: safeRoute.coords,
          hasFlood: false,
          alertHtml: `<b>Đã tự động chuyển hướng né ngập:</b> Dự báo thời điểm <b>${timeVal}</b> trùng đỉnh triều, trục Ung Văn Khiêm ngập ${floodDepthCm} cm vượt mức chịu ngập của ${vehName} (${hSafeCm} cm). Tuyến đường đã được điều chỉnh sang đường Điện Biên Phủ thông thoáng.`
        });

        // Route 1: Alternative Direct Route (Passes Ung Van Khiem Flood)
        const dur1 = directRoute.total_time_s || 180;
        const dist1 = directRoute.distance_m || 1700;
        currentRouteList.push({
          title: 'Qua Ung Văn Khiêm',
          etaMinutes: Math.max(1, Math.round(dur1 / 60)),
          distKm: (dist1 / 1000).toFixed(1),
          coords: directRoute.coords,
          hasFlood: true,
          alertHtml: `<b>Cảnh báo ngập nước:</b> Tuyến đường này đi qua trục Ung Văn Khiêm đang ngập sâu ${floodDepthCm} cm. Với phương tiện ${vehName} (chịu ngập ${hSafeCm} cm), nước sẽ tràn vào cổ hút/ống xả gây chết máy hoặc thủy kích. Khuyến cáo nên đi Tuyến 1 né ngập.`
        });
      } else if (hasDetour) {
        // Dry scenario or High Vehicle (SUV)
        const dur0 = directRoute.total_time_s || 180;
        const dist0 = directRoute.distance_m || 1700;
        const dur1 = safeRoute.total_time_s || 320;
        const dist1 = safeRoute.distance_m || 2900;

        currentRouteList.push({
          title: 'Tuyến nhanh nhất',
          etaMinutes: Math.max(1, Math.round(dur0 / 60)),
          distKm: (dist0 / 1000).toFixed(1),
          coords: directRoute.coords,
          hasFlood: isFlooded,
          alertHtml: isFlooded
            ? `<b>Lưu thông an toàn:</b> Phương tiện ${vehName} (chịu ngập ${hSafeCm} cm) đủ điều kiện di chuyển an toàn qua điểm ngập ${floodDepthCm} cm tại thời điểm <b>${timeVal}</b>.`
            : `<b>Tuyến đường nhanh nhất:</b> Dự báo tại thời điểm <b>${timeVal}</b> đường thông thoáng, không phát hiện điểm ngập nước trên toàn tuyến.`
        });

        currentRouteList.push({
          title: 'Tuyến qua Điện Biên Phủ',
          etaMinutes: Math.max(1, Math.round(dur1 / 60)),
          distKm: (dist1 / 1000).toFixed(1),
          coords: safeRoute.coords,
          hasFlood: false,
          alertHtml: `<b>Tuyến đường thay thế:</b> Lộ trình chạy qua hành lang Điện Biên Phủ thông thoáng, lưu thông thuận tiện.`
        });
      } else {
        // Fallback single route
        let coords = [];
        let dur = 180;
        let dist = 1700;
        if (data && data.coords && data.coords.length > 0) {
          coords = data.coords;
          dur = data.total_time_s || 180;
          dist = data.distance_m || 1700;
        } else if (directRoute && directRoute.coords) {
          coords = directRoute.coords;
          dur = directRoute.total_time_s || 180;
          dist = directRoute.distance_m || 1700;
        } else {
          coords = [[pA.lat, pA.lon], [pB.lat, pB.lon]];
        }
        currentRouteList.push({
          title: 'Tuyến đường tối ưu',
          etaMinutes: Math.max(1, Math.round(dur / 60)),
          distKm: (dist / 1000).toFixed(1),
          coords: coords,
          hasFlood: false,
          alertHtml: `<b>Tuyến đường tối ưu:</b> Đường thông thoáng, không phát hiện điểm ngập nước trên toàn tuyến.`
        });
      }

      // Render Alternative Polyline (Route 1) if exists
      if (currentRouteList.length > 1) {
        const r1 = currentRouteList[1];
        // Đường nguy hiểm -> AUTO MÀU ĐỎ; Đường thay thế bình thường -> Xanh biển nhạt mờ mờ
        const initialAltColor = r1.hasFlood ? '#ef4444' : '#60a5fa';
        const initialAltOpacity = r1.hasFlood ? 0.85 : 0.60;

        altRouteLayer = L.polyline(r1.coords, {
          color: initialAltColor,
          weight: 5,
          opacity: initialAltOpacity,
          lineCap: 'round',
          lineJoin: 'round'
        }).addTo(map);

        altRouteLayer.on('mouseover', function() {
          if (selectedRouteIndex !== 1) {
            this.setStyle({
              color: r1.hasFlood ? '#dc2626' : '#2563eb',
              weight: 6,
              opacity: 0.95
            });
          }
        });
        altRouteLayer.on('mouseout', function() {
          if (selectedRouteIndex !== 1) {
            this.setStyle({
              color: initialAltColor,
              weight: 5,
              opacity: initialAltOpacity
            });
          }
        });
        altRouteLayer.on('click', function() {
          selectActiveRoute(1);
        });
      }

      // Render Primary Polyline (Route 0 - on top)
      const r0 = currentRouteList[0];
      const initialPrimaryColor = r0.hasFlood ? '#dc2626' : '#2563eb';

      activeRouteLayer = L.polyline(r0.coords, {
        color: initialPrimaryColor,
        weight: 6,
        opacity: 0.95,
        lineCap: 'round',
        lineJoin: 'round'
      }).addTo(map);

      activeRouteLayer.on('click', function() {
        selectActiveRoute(0);
      });

      // Fit map bounds to show both routes
      const groupLayers = [activeRouteLayer];
      if (altRouteLayer) groupLayers.push(altRouteLayer);
      map.fitBounds(new L.featureGroup(groupLayers).getBounds(), { padding: [60, 60] });

      // Render Google Maps Style Route Selector Tabs (Clean text, no emojis)
      const tabsContainer = document.getElementById('routeTabsContainer');
      if (currentRouteList.length > 1) {
        tabsContainer.style.display = 'flex';
        tabsContainer.innerHTML = currentRouteList.map((r, i) => `
          <div class="route-tab ${i === 0 ? 'active' : ''} ${r.hasFlood ? 'tab-danger' : ''}" id="routeTab${i}" onclick="selectActiveRoute(${i})">
            <div class="route-tab-title">${r.title}</div>
            <div class="route-tab-meta">${r.etaMinutes} phút • ${r.distKm} km ${r.hasFlood ? '• Ngập 32 cm' : ''}</div>
          </div>
        `).join('');
      } else {
        tabsContainer.style.display = 'none';
        tabsContainer.innerHTML = '';
      }

      // Set initial active route (Route 0 - Recommended)
      selectActiveRoute(0);
    }

    window.onload = function() {
      initMap();
      initVehicleCatalog();
      executeRouting();
    };
  </script>
</body>
</html>
"""

targets = [
    ROOT / "smartroute_demo.html",
    ROOT / "index.html",
    ROOT.parent / "smartroute_demo.html",
    ROOT.parent / "index.html",
    ROOT.parent / "CS252-25125024" / "25125024_W04" / "src" / "smartroute_demo.html",
    ROOT.parent / "CS252-25125024" / "25125024_W04" / "src" / "index.html",
]

for t in targets:
    if t.parent.exists():
        t.write_text(html, encoding="utf-8")
        print(f"Written: {t}")

for t in targets:
    if t.exists():
        content = t.read_text(encoding="utf-8")
        assert chr(65533) not in content, f"Error in {t}"

print("All targets successfully generated and verified with 0 corruption!")
