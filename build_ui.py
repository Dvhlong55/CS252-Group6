import json
from pathlib import Path

ROOT = Path(r"D:\Dev\APCS\CS\CS252\CS252-Group6")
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
      position: absolute;
      top: 0;
      left: 0;
      z-index: 1;
    }

    .icon {
      display: inline-block;
      width: 18px;
      height: 18px;
      stroke-width: 2;
      stroke: currentColor;
      fill: none;
      stroke-linecap: round;
      stroke-linejoin: round;
      vertical-align: middle;
    }

    /* Floating Search Panel (Google Maps Style) */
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
      overflow: hidden;
      border: 1px solid #e2e8f0;
      transition: all 0.28s cubic-bezier(0.4, 0, 0.2, 1);
    }

    .panel-header {
      padding: 12px 16px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      border-bottom: 1px solid #f1f5f9;
      background: #ffffff;
    }
    .brand-title {
      font-size: 0.98rem;
      font-weight: 700;
      color: #0f172a;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .brand-logo-icon {
      width: 28px;
      height: 28px;
      background: #eff6ff;
      color: #2563eb;
      border-radius: 8px;
      display: flex;
      align-items: center;
      justify-content: center;
    }

    .header-actions {
      display: flex;
      align-items: center;
      gap: 8px;
    }

    /* User Avatar Icon Button */
    .user-avatar-btn {
      width: 32px;
      height: 32px;
      border-radius: 50%;
      background: #f1f5f9;
      border: 1px solid #e2e8f0;
      color: #475569;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: all 0.2s;
    }
    .user-avatar-btn:hover {
      background: #e2e8f0;
      color: #1e293b;
    }

    /* Collapse Toggle Button */
    .btn-toggle-panel {
      width: 32px;
      height: 32px;
      border-radius: 8px;
      background: transparent;
      border: 1px solid transparent;
      color: #64748b;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: all 0.2s;
    }
    .btn-toggle-panel:hover {
      background: #f1f5f9;
      color: #0f172a;
      border-color: #e2e8f0;
    }

    .collapsed-summary {
      display: none;
      font-size: 0.85rem;
      font-weight: 600;
      color: #2563eb;
      margin-left: 6px;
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

    /* Grab-style Vehicle Tabs */
    .vehicle-selector {
      background: #f8fafc;
      padding: 4px;
      border-radius: 12px;
      border: 1px solid #f1f5f9;
    }
    .vehicle-tabs {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 4px;
    }
    .vehicle-tab {
      background: transparent;
      border: none;
      padding: 8px 4px;
      border-radius: 8px;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 5px;
      font-size: 0.76rem;
      font-weight: 600;
      color: #64748b;
      transition: all 0.2s;
    }
    .vehicle-tab:hover {
      background: #ffffff;
      color: #0f172a;
    }
    .vehicle-tab.active {
      background: #ffffff;
      color: #2563eb;
      box-shadow: 0 2px 6px rgba(0, 0, 0, 0.06);
    }

    /* Departure time & condition */
    .panel-meta {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 2px;
      font-size: 0.8rem;
      color: #64748b;
    }
    .time-indicator {
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .scenario-select {
      background: #f1f5f9;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      padding: 4px 8px;
      font-size: 0.78rem;
      color: #334155;
      font-weight: 500;
      outline: none;
      cursor: pointer;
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
      max-width: 420px;
      border-radius: 16px;
      padding: 24px;
      box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.1);
    }
    .modal-title {
      font-size: 1.15rem;
      font-weight: 700;
      color: #0f172a;
      margin-bottom: 4px;
    }
    .modal-desc {
      font-size: 0.82rem;
      color: #64748b;
      margin-bottom: 20px;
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
          <svg class="icon" viewBox="0 0 24 24"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
        </div>
        <span>SmartRoute</span>
        <div class="collapsed-summary" id="collapsedSummary">Hàng Xanh ➔ ĐH Ngoại Thương</div>
      </div>

      <div class="header-actions">
        <!-- User Avatar Icon -->
        <button class="user-avatar-btn" onclick="openLogin()" id="avatarBtn" title="Tài khoản cá nhân">
          <svg class="icon" style="width:16px; height:16px;" viewBox="0 0 24 24"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
        </button>

        <!-- Toggle Collapse Up/Down Button -->
        <button class="btn-toggle-panel" onclick="toggleTopPanel()" id="topToggleBtn" title="Thu gọn / Mở rộng">
          <svg class="icon" id="topChevronIcon" style="width:16px; height:16px;" viewBox="0 0 24 24"><polyline points="18 15 12 9 6 15"/></svg>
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

      <!-- Vehicle Selector (Grab style Tabs) -->
      <div class="vehicle-selector">
        <div class="vehicle-tabs">
          <button type="button" class="vehicle-tab active" onclick="selectVehicle('SCOOTER_AUTO', this)">
            <svg class="icon" viewBox="0 0 24 24"><circle cx="6" cy="17" r="3"/><circle cx="18" cy="17" r="3"/><path d="M9 17h6M12 7h3l3 6M9 7l-2 5"/></svg>
            <span>Tay ga</span>
          </button>
          <button type="button" class="vehicle-tab" onclick="selectVehicle('MOTORBIKE_MANUAL', this)">
            <svg class="icon" viewBox="0 0 24 24"><circle cx="6" cy="17" r="3"/><circle cx="18" cy="17" r="3"/><path d="M9 17l3-7 4 7M15 10h4"/></svg>
            <span>Xe số</span>
          </button>
          <button type="button" class="vehicle-tab" onclick="selectVehicle('SEDAN', this)">
            <svg class="icon" viewBox="0 0 24 24"><rect x="3" y="11" width="18" height="7" rx="2"/><circle cx="7" cy="18" r="2"/><circle cx="17" cy="18" r="2"/><path d="M5 11l2-5h10l2 5"/></svg>
            <span>Ô tô con</span>
          </button>
          <button type="button" class="vehicle-tab" onclick="selectVehicle('SUV', this)">
            <svg class="icon" viewBox="0 0 24 24"><rect x="2" y="10" width="20" height="8" rx="2"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="18" r="2.5"/><path d="M4 10l2-6h12l2 6"/></svg>
            <span>Gầm cao</span>
          </button>
        </div>
      </div>

      <!-- Meta: Realtime departure & Weather condition -->
      <div class="panel-meta">
        <div class="time-indicator">
          <svg class="icon" style="width:14px; height:14px;" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
          <span id="clockDisplay">Khởi hành: Bây giờ</span>
        </div>
        <select id="scenarioSelect" class="scenario-select" onchange="executeRouting()">
          <option value="flood" selected>Triều dâng Ung Văn Khiêm</option>
          <option value="dry">Khô ráo (Không ngập)</option>
        </select>
      </div>

      <!-- Action Button -->
      <button class="btn-find-route" onclick="executeRouting()">
        <svg class="icon" viewBox="0 0 24 24"><polygon points="3 11 22 2 13 21 11 13 3 11"/></svg>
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
          <svg class="icon" style="width:12px; height:12px;" viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12"/></svg>
          <span id="statusTagText">Lộ trình an toàn</span>
        </div>
        <!-- Collapse Bottom Card Button -->
        <button class="btn-toggle-panel" onclick="toggleBottomCard()" id="bottomToggleBtn" title="Thu gọn / Mở rộng">
          <svg class="icon" id="bottomChevronIcon" style="width:16px; height:16px;" viewBox="0 0 24 24"><polyline points="6 9 12 15 18 9"/></svg>
        </button>
      </div>
    </div>

    <div class="bottom-card-body" id="bottomCardBody">
      <div class="route-alert" id="routeAlert">
        <svg class="icon" style="width:18px; height:18px; flex-shrink: 0;" viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
        <div id="routeAlertText">
          Đang tính toán lộ trình tối ưu theo thời gian thực...
        </div>
      </div>
    </div>
  </div>

  <!-- User Setup Modal -->
  <div id="loginModal" class="modal-backdrop">
    <div class="modal-card">
      <div class="modal-title">Hồ Sơ Điều Hướng</div>
      <div class="modal-desc">Thiết lập tên và loại xe để tự động áp dụng khoảng sáng gầm an toàn</div>
      
      <form onsubmit="handleLogin(event)" style="display:flex; flex-direction:column; gap:14px;">
        <div>
          <label style="font-size:0.75rem; font-weight:600; color:#64748b; text-transform:uppercase; display:block; margin-bottom:4px;">Tên tài khoản / Biệt danh:</label>
          <input type="text" id="usernameInput" value="hoanglong" class="input-box" required>
        </div>

        <div>
          <label style="font-size:0.75rem; font-weight:600; color:#64748b; text-transform:uppercase; display:block; margin-bottom:4px;">Phương tiện di chuyển:</label>
          <select id="vehicleInputModal" class="input-box" onchange="updateModalNotice(this.value)">
            <option value="SCOOTER_AUTO" selected>Honda Vision / Lead (Gầm 20 cm)</option>
            <option value="MOTORBIKE_MANUAL">Honda Wave / Exciter (Gầm 30 cm)</option>
            <option value="SEDAN">Toyota Vios / Accent (Gầm 25 cm)</option>
            <option value="SUV">Toyota Fortuner / Ranger (Gầm 50 cm)</option>
          </select>
        </div>

        <div id="vehicleNoticeModal" style="background:#f8fafc; border:1px solid #e2e8f0; border-left:4px solid #2563eb; padding:10px 12px; border-radius:8px; font-size:0.8rem; color:#475569;">
          <b>Khoảng sáng an toàn:</b> 20 cm (0.20 m)<br>
          Cổ hút gió và bugi đặt thấp. Tự động chuyển hướng né các điểm ngập vượt quá 20 cm.
        </div>

        <div style="display:flex; gap:10px; margin-top:8px;">
          <button type="button" onclick="closeLogin()" style="flex:1; background:#f1f5f9; border:none; border-radius:8px; padding:10px; font-size:0.88rem; font-weight:600; color:#475569; cursor:pointer;">Đóng</button>
          <button type="submit" style="flex:1; background:#2563eb; border:none; border-radius:8px; padding:10px; font-size:0.88rem; font-weight:600; color:#fff; cursor:pointer;">Lưu Thiết Lập</button>
        </div>
      </form>
    </div>
  </div>

  <script>
    // Embedded Precomputed Routes
    const ROUTES = """ + routes_json + """;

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

    const VEHICLE_CONFIG = {
      "SCOOTER_AUTO": { label: "Xe tay ga", h_safe: 0.20, h_cm: 20 },
      "MOTORBIKE_MANUAL": { label: "Xe số", h_safe: 0.30, h_cm: 30 },
      "SEDAN": { label: "Ô tô con", h_safe: 0.25, h_cm: 25 },
      "SUV": { label: "Ô tô gầm cao", h_safe: 0.50, h_cm: 50 }
    };

    let map, routeLayer, floodCircle, hazardMarker, startMarker, endMarker;
    let selectedVehicle = "SCOOTER_AUTO";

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

    /* Toggle Top Search Panel */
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

    /* Toggle Bottom ETA Card */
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

    function handleLogin(e) {
      e.preventDefault();
      const user = document.getElementById('usernameInput').value || 'hoanglong';
      selectedVehicle = document.getElementById('vehicleInputModal').value;
      
      document.getElementById('avatarBtn').title = `Tài khoản: ${user}`;
      document.getElementById('loginModal').style.display = 'none';

      // Update tabs
      const tabs = document.querySelectorAll('.vehicle-tab');
      tabs.forEach(t => t.classList.remove('active'));
      const activeIdx = ['SCOOTER_AUTO', 'MOTORBIKE_MANUAL', 'SEDAN', 'SUV'].indexOf(selectedVehicle);
      if (activeIdx >= 0) tabs[activeIdx].classList.add('active');

      executeRouting();
    }

    function openLogin() {
      document.getElementById('loginModal').style.display = 'flex';
    }

    function closeLogin() {
      document.getElementById('loginModal').style.display = 'none';
    }

    function updateModalNotice(veh) {
      const cfg = VEHICLE_CONFIG[veh];
      const box = document.getElementById('vehicleNoticeModal');
      box.innerHTML = `<b>Khoảng sáng an toàn:</b> ${cfg.h_cm} cm (${cfg.h_safe.toFixed(2)} m)<br>Tự động tính toán né tránh khi mực nước ngập vượt quá giới hạn an toàn.`;
    }

    function selectVehicle(vehKey, btn) {
      selectedVehicle = vehKey;
      document.querySelectorAll('.vehicle-tab').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      executeRouting();
    }

    async function executeRouting() {
      const orig = document.getElementById('originSelect').value;
      const dest = document.getElementById('destSelect').value;
      const scen = document.getElementById('scenarioSelect').value;
      const veh = selectedVehicle;

      updateSummaryText();

      // Clear layers
      if (routeLayer) map.removeLayer(routeLayer);
      if (floodCircle) map.removeLayer(floodCircle);
      if (hazardMarker) map.removeLayer(hazardMarker);
      if (startMarker) map.removeLayer(startMarker);
      if (endMarker) map.removeLayer(endMarker);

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
        const resp = await fetch(`/api/route?orig=${orig}&dest=${dest}&veh=${veh}&scen=${scen}`);
        if (resp.ok) {
          data = await resp.json();
        }
      } catch (e) {
        console.log('Server API offline, using embedded precomputed routing:', e);
      }

      const isFlooded = (scen === 'flood');
      const vehCfg = VEHICLE_CONFIG[veh];
      let floodDepthCm = 32;

      if (data && data.flood_depth_cm) {
        floodDepthCm = data.flood_depth_cm;
      }

      const isBlocked = isFlooded && (vehCfg.h_safe < (floodDepthCm / 100));

      if (isFlooded) {
        const fLat = 10.8065, fLon = 106.7165;
        const color = isBlocked ? '#ef4444' : '#f59e0b';

        floodCircle = L.circle([fLat, fLon], {
          radius: 130,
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

      // Retrieve Coords & Metrics
      let coords = [];
      let etaMinutes = 4;
      let distKm = 1.9;

      if (data && data.coords && data.coords.length > 0) {
        coords = data.coords;
        etaMinutes = data.eta_minutes || Math.round(data.total_time_s / 60);
        distKm = (data.distance_m / 1000).toFixed(1);
      } else {
        const key = `${orig}_${dest}_${veh}_${scen}`;
        const fallback = ROUTES[key];
        if (fallback && fallback.coords && fallback.coords.length > 0) {
          coords = fallback.coords;
          etaMinutes = Math.round(fallback.total_time_s / 60);
          distKm = (fallback.distance_m / 1000).toFixed(1);
        } else {
          coords = [
            [pA.lat, pA.lon],
            [(pA.lat + pB.lat)/2 + 0.001, (pA.lon + pB.lon)/2 - 0.001],
            [pB.lat, pB.lon]
          ];
        }
      }

      // Render Route Polyline
      routeLayer = L.polyline(coords, {
        color: '#2563eb',
        weight: 6,
        opacity: 0.9,
        lineCap: 'round',
        lineJoin: 'round'
      }).addTo(map);

      map.fitBounds(routeLayer.getBounds(), { padding: [60, 60] });

      // Update Bottom Card
      document.getElementById('etaTime').innerText = `${etaMinutes} phút`;
      document.getElementById('etaDistance').innerText = `• ${distKm} km`;

      const alertText = document.getElementById('routeAlertText');

      if (isFlooded) {
        if (isBlocked) {
          alertText.innerHTML = `<b>Đã tự động chuyển hướng né ngập:</b> Trục Ung Văn Khiêm đang ngập ${floodDepthCm} cm vượt giới hạn an toàn gầm (${vehCfg.h_cm} cm). Tuyến đường đã được điều chỉnh sang đường Điện Biên Phủ thông thoáng.`;
        } else {
          alertText.innerHTML = `<b>Lưu thông an toàn:</b> ${vehCfg.label} gầm cao (chịu được ${vehCfg.h_cm} cm) đủ điều kiện di chuyển qua đoạn nước ngập ${floodDepthCm} cm mà không lo chết máy.`;
        }
      } else {
        alertText.innerHTML = `<b>Tuyến đường nhanh nhất:</b> Giao thông thông thoáng, không phát hiện sự cố hay điểm ngập nước trên toàn tuyến.`;
      }
    }

    window.onload = function() {
      initMap();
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
]

for t in targets:
    t.write_text(html, encoding="utf-8")
    print(f"Written: {t}")

for t in targets:
    content = t.read_text(encoding="utf-8")
    assert chr(65533) not in content, f"Error in {t}"

print("All files updated with 0 corruption!")
