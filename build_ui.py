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
  <title>SmartRoute - Bản Đồ Điều Hướng & Cảnh Báo Ngập Đô Thị</title>
  <!-- Leaflet CSS & JS -->
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <!-- Google Fonts: Be Vietnam Pro -->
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

    /* Floating Search & Routing Panel */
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

    /* Collapsed State of Search Panel */
    .search-panel.collapsed {
      width: 360px;
      border-radius: 14px;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.08);
    }
    .search-panel.collapsed .collapsible-body {
      display: none;
    }
    .search-panel.collapsed .brand-title {
      display: none;
    }
    .search-panel.collapsed .collapsed-summary {
      display: block;
    }
    .collapsed-summary {
      display: none;
      font-size: 0.88rem;
      font-weight: 600;
      color: #1e293b;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      flex: 1;
      margin-right: 10px;
    }

    /* Routing Form Layout */
    .collapsible-body {
      padding: 16px 18px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .routing-inputs {
      position: relative;
      display: flex;
      gap: 12px;
      align-items: stretch;
    }
    .route-visual {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: space-between;
      padding: 8px 0;
      width: 16px;
      flex-shrink: 0;
    }
    .dot-origin {
      width: 12px;
      height: 12px;
      border-radius: 50%;
      background: #2563eb;
      border: 2.5px solid #ffffff;
      box-shadow: 0 0 0 1.5px #2563eb;
    }
    .route-line {
      flex: 1;
      width: 2px;
      background: #cbd5e1;
      margin: 4px 0;
      border-left: 2px dashed #94a3b8;
    }
    .dot-destination {
      width: 12px;
      height: 12px;
      border-radius: 2px;
      background: #ef4444;
      border: 2px solid #ffffff;
      box-shadow: 0 0 0 1.5px #ef4444;
    }
    .input-fields {
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .input-box {
      width: 100%;
      padding: 9px 12px;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      font-size: 0.88rem;
      color: #1e293b;
      background: #f8fafc;
      outline: none;
      transition: all 0.2s;
    }
    .input-box:focus {
      background: #ffffff;
      border-color: #2563eb;
      box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12);
    }

    /* Current Vehicle Display Bar */
    .current-vehicle-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 9px 12px;
      background: #f8fafc;
      border: 1px dashed #cbd5e1;
      border-radius: 8px;
      cursor: pointer;
      transition: all 0.2s;
    }
    .current-vehicle-bar:hover {
      background: #eff6ff;
      border-color: #93c5fd;
    }
    .current-vehicle-left {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 0.88rem;
      font-weight: 600;
      color: #1e293b;
    }
    .current-vehicle-spec {
      font-size: 0.78rem;
      color: #2563eb;
      font-weight: 500;
    }
    .btn-change-veh {
      font-size: 0.78rem;
      color: #64748b;
      text-decoration: underline;
    }

    /* Departure Time Selector */
    .departure-time-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 9px 12px;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
    }
    .departure-time-label {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 0.85rem;
      font-weight: 600;
      color: #334155;
    }
    .departure-time-controls {
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .time-input-wheel {
      padding: 4px 8px;
      border: 1.5px solid #cbd5e1;
      border-radius: 6px;
      font-size: 0.88rem;
      font-weight: 700;
      color: #1e293b;
      background: #ffffff;
      outline: none;
      cursor: pointer;
    }
    .time-input-wheel:focus {
      border-color: #2563eb;
      box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.15);
    }
    .btn-time-now {
      padding: 4px 8px;
      background: #eff6ff;
      border: 1px solid #bfdbfe;
      border-radius: 6px;
      color: #2563eb;
      font-size: 0.76rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.2s;
    }
    .btn-time-now:hover {
      background: #dbeafe;
    }

    /* Action Button */
    .btn-find-route {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      width: 100%;
      padding: 11px;
      background: #2563eb;
      color: #ffffff;
      border: none;
      border-radius: 10px;
      font-size: 0.92rem;
      font-weight: 600;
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

    /* Navigation Actions Bar (Simulate & Vibration Mode) */
    .nav-actions-bar {
      display: flex;
      gap: 8px;
      margin-top: 10px;
    }
    .btn-simulate-drive {
      flex: 1.4;
      background: #059669;
      color: #ffffff;
      border: none;
      border-radius: 9px;
      padding: 10px 12px;
      font-size: 0.84rem;
      font-weight: 600;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      transition: all 0.2s;
      box-shadow: 0 3px 10px rgba(5, 150, 105, 0.25);
    }
    .btn-simulate-drive:hover {
      background: #047857;
    }
    .btn-simulate-drive.running {
      background: #dc2626;
      box-shadow: 0 3px 12px rgba(220, 38, 38, 0.35);
      animation: pulseBtn 1s infinite alternate;
    }
    @keyframes pulseBtn {
      from { transform: scale(1); }
      to { transform: scale(1.02); }
    }
    .btn-open-report {
      flex: 1;
      background: #f8fafc;
      color: #1e293b;
      border: 1.5px solid #cbd5e1;
      border-radius: 9px;
      padding: 10px 8px;
      font-size: 0.82rem;
      font-weight: 600;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 5px;
      transition: all 0.2s;
    }
    .btn-open-report:hover {
      background: #eff6ff;
      border-color: #2563eb;
      color: #2563eb;
    }

    /* Floating Action Button (FAB) for Instant Hazard Report */
    .fab-report-hazard {
      position: absolute;
      bottom: 24px;
      right: 20px;
      z-index: 1000;
      background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
      color: #ffffff;
      border: none;
      border-radius: 28px;
      padding: 12px 18px;
      display: flex;
      align-items: center;
      gap: 8px;
      cursor: pointer;
      box-shadow: 0 8px 24px rgba(220, 38, 38, 0.38);
      font-size: 0.9rem;
      font-weight: 700;
      transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
    }
    .fab-report-hazard:hover {
      transform: translateY(-2px) scale(1.04);
      box-shadow: 0 12px 28px rgba(220, 38, 38, 0.48);
    }

    /* Floating Haptic & Danger Alert Banner */
    .haptic-alert-banner {
      position: fixed;
      top: 20px;
      left: 50%;
      transform: translateX(-50%);
      z-index: 2500;
      background: #dc2626;
      color: #ffffff;
      padding: 12px 18px;
      border-radius: 14px;
      box-shadow: 0 12px 36px rgba(220, 38, 38, 0.45);
      display: flex;
      align-items: center;
      gap: 12px;
      max-width: 92vw;
      width: 440px;
      animation: alertBannerPulse 0.9s infinite alternate;
    }
    @keyframes alertBannerPulse {
      from { transform: translateX(-50%) scale(1); box-shadow: 0 8px 25px rgba(220, 38, 38, 0.4); }
      to { transform: translateX(-50%) scale(1.02); box-shadow: 0 14px 35px rgba(220, 38, 38, 0.7); }
    }
    .alert-pulse-icon {
      font-size: 1.5rem;
      flex-shrink: 0;
      animation: iconShake 0.6s infinite;
    }
    @keyframes iconShake {
      0%, 100% { transform: rotate(0deg); }
      25% { transform: rotate(-10deg); }
      75% { transform: rotate(10deg); }
    }
    .alert-banner-text {
      flex: 1;
    }
    .alert-banner-title {
      font-size: 0.9rem;
      font-weight: 800;
      letter-spacing: 0.3px;
    }
    .alert-banner-sub {
      font-size: 0.78rem;
      opacity: 0.92;
      margin-top: 2px;
      line-height: 1.35;
    }
    .btn-close-alert {
      background: rgba(255, 255, 255, 0.2);
      border: none;
      color: #fff;
      width: 26px;
      height: 26px;
      border-radius: 50%;
      cursor: pointer;
      font-size: 14px;
      display: flex;
      align-items: center;
      justify-content: center;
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
      padding: 16px;
    }
    .modal-card {
      background: #ffffff;
      width: 100%;
      border-radius: 16px;
      padding: 22px;
      box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.1);
    }
    .modal-title {
      font-size: 1.15rem;
      font-weight: 700;
      color: #0f172a;
    }
    .btn-close-modal {
      background: #f1f5f9;
      border: none;
      width: 28px;
      height: 28px;
      border-radius: 50%;
      cursor: pointer;
      color: #64748b;
      font-weight: 700;
      display: flex;
      align-items: center;
      justify-content: center;
    }

    /* Mic Section (Big Red Round Mic Button) */
    .mic-section {
      text-align: center;
      padding: 12px 0 8px 0;
    }
    .btn-big-red-mic {
      width: 72px;
      height: 72px;
      border-radius: 50%;
      background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
      border: 4px solid #fee2e2;
      color: #ffffff;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      margin: 0 auto;
      box-shadow: 0 8px 24px rgba(239, 68, 68, 0.35);
      transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
      position: relative;
    }
    .btn-big-red-mic:hover {
      transform: scale(1.06);
      box-shadow: 0 12px 28px rgba(239, 68, 68, 0.45);
    }
    .btn-big-red-mic.listening {
      background: linear-gradient(135deg, #dc2626 0%, #991b1b 100%);
      border-color: #fca5a5;
      animation: micRipplePulse 1.2s infinite;
    }
    @keyframes micRipplePulse {
      0% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.6); }
      70% { box-shadow: 0 0 0 20px rgba(239, 68, 68, 0); }
      100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }
    }
    .mic-status {
      font-size: 0.8rem;
      font-weight: 600;
      color: #475569;
      margin-top: 8px;
    }

    /* GPS Status Box */
    .gps-status-card {
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 10px;
      padding: 9px 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin: 8px 0 12px 0;
    }
    .gps-left {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .gps-icon {
      font-size: 1.15rem;
    }
    .gps-title {
      font-size: 0.74rem;
      color: #64748b;
      font-weight: 600;
    }
    .gps-coords {
      font-size: 0.82rem;
      font-weight: 700;
      color: #1e293b;
    }
    .btn-refresh-gps {
      background: #eff6ff;
      border: 1px solid #bfdbfe;
      border-radius: 6px;
      color: #2563eb;
      font-size: 0.74rem;
      font-weight: 600;
      padding: 4px 8px;
      cursor: pointer;
    }

    /* Quick Selection Chips */
    .chip-section {
      margin-bottom: 10px;
    }
    .chip-label {
      font-size: 0.76rem;
      font-weight: 700;
      color: #475569;
      margin-bottom: 6px;
      text-transform: uppercase;
      letter-spacing: 0.3px;
    }
    .chip-row {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .chip {
      padding: 6px 11px;
      border-radius: 20px;
      border: 1.5px solid #cbd5e1;
      background: #f8fafc;
      color: #334155;
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s;
    }
    .chip:hover {
      background: #f1f5f9;
      border-color: #94a3b8;
    }
    .chip.active {
      background: #eff6ff;
      border-color: #2563eb;
      color: #2563eb;
      box-shadow: 0 2px 6px rgba(37, 99, 235, 0.15);
    }

    /* Badges */
    .badge-ai {
      background: #eff6ff;
      color: #2563eb;
      border: 1px solid #bfdbfe;
      font-size: 0.7rem;
      font-weight: 700;
      padding: 2px 7px;
      border-radius: 10px;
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
      .fab-report-hazard {
        bottom: 85px;
        right: 15px;
        padding: 10px 14px;
        font-size: 0.84rem;
      }
    }
  </style>
</head>
<body>

  <!-- Fullscreen Leaflet Map -->
  <div id="map"></div>

  <!-- Floating Search & Routing Panel -->
  <div class="search-panel" id="searchPanel">
    <div class="panel-header">
      <div class="brand-title">
        <div class="brand-logo-icon">
          <svg class="icon" style="width:20px; height:20px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
        </div>
        <span>SmartRoute</span>
      </div>
      <div class="collapsed-summary" id="collapsedSummary">Hàng Xanh ➔ ĐH Ngoại Thương</div>
      <div class="header-actions">
        <button class="user-avatar-btn" onclick="openLogin()" id="avatarBtn" title="Cài đặt phương tiện & tài khoản">
          <svg class="icon" style="width:16px; height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
        </button>
        <button class="btn-toggle-panel" onclick="toggleTopPanel()" id="topToggleBtn" title="Thu gọn / Mở rộng">
          <svg class="icon" id="topChevronIcon" style="width:16px; height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="18 15 12 9 6 15"/></svg>
        </button>
      </div>
    </div>

    <div class="collapsible-body" id="collapsibleTopBody">
      <div class="routing-inputs">
        <div class="route-visual">
          <div class="dot-origin"></div>
          <div class="route-line"></div>
          <div class="dot-destination"></div>
        </div>
        <div class="input-fields">
          <select id="originSelect" class="input-box" onchange="updateSummaryText()">
            <option value="hang_xanh" selected>Ngã tư Hàng Xanh (Điểm xuất phát)</option>
            <option value="ba_chieu">Chợ Bà Chiểu</option>
            <option value="bx_mien_dong">Bến xe Miền Đông cũ</option>
            <option value="binh_trieu">Cầu Bình Triệu</option>
          </select>
          <select id="destSelect" class="input-box" onchange="updateSummaryText()">
            <option value="ftu2" selected>ĐH Ngoại Thương CS2 (D2)</option>
            <option value="hutech">ĐH HUTECH (Điện Biên Phủ)</option>
            <option value="landmark81">Vinhome Landmark 81</option>
            <option value="ung_van_khiem">Đường Ung Văn Khiêm</option>
            <option value="thanh_da">Bán đảo Thanh Đa</option>
          </select>
        </div>
      </div>

      <!-- Current Vehicle Display -->
      <div class="current-vehicle-bar" onclick="openLogin()" title="Bấm để đổi phương tiện">
        <div class="current-vehicle-left">
          <span id="currentVehIcon">🛵</span>
          <span id="currentVehName">Honda Vision</span>
          <span class="current-vehicle-spec" id="currentVehSpec">(Chịu ngập: 20 cm)</span>
        </div>
        <span class="btn-change-veh">Đổi xe</span>
      </div>

      <!-- Departure Time Selector -->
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

      <!-- Navigation & Haptic Warning Simulation Actions -->
      <div class="nav-actions-bar">
        <button type="button" class="btn-simulate-drive" id="btnSimulateDrive" onclick="toggleDriveSimulation()">
          <span id="simIcon">🚗</span>
          <span id="simLabel">Lái xe (Mô phỏng & Rung)</span>
        </button>
        <button type="button" class="btn-open-report" onclick="openHazardModal()" title="Báo sự cố điểm ngập tức thì">
          <span>🎙️ Báo sự cố</span>
        </button>
      </div>
    </div>
  </div>

  <!-- Floating Action Button for Hazard Reporting -->
  <button class="fab-report-hazard" onclick="openHazardModal()" title="Báo sự cố bằng giọng nói hoặc thẻ chọn">
    <span style="font-size:1.15rem;">🎙️</span>
    <span>Báo sự cố</span>
  </button>

  <!-- Floating Haptic & Danger Alert Banner -->
  <div id="hapticAlertBanner" class="haptic-alert-banner" style="display:none;">
    <div class="alert-pulse-icon">⚠️</div>
    <div class="alert-banner-text">
      <div class="alert-banner-title">CẢNH BÁO NGUY HIỂM 50M</div>
      <div class="alert-banner-sub" id="hapticAlertSub">Phía trước 50m có điểm ngập sâu! Đang rung điện thoại & phát giọng nói...</div>
    </div>
    <button class="btn-close-alert" onclick="dismissHapticAlert()">✕</button>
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

          <div style="position:relative; margin-bottom:8px;">
            <input type="text" id="modalVehicleSearch" class="input-box" placeholder="Tìm tên xe: Vision, SH, Wave, Vios, VF 3, Ranger..." oninput="filterModalVehicles(this.value)" autocomplete="off">
            <button type="button" onclick="clearModalSearch()" id="clearModalSearchBtn" style="position:absolute; right:10px; top:50%; transform:translateY(-50%); background:none; border:none; font-size:16px; color:#94a3b8; cursor:pointer; display:none;">&times;</button>
          </div>

          <div id="modalVehicleList" class="modal-vehicle-list"></div>
        </div>

        <div style="display:flex; gap:10px; margin-top:6px; padding-top:10px; border-top:1px solid #f1f5f9;">
          <button type="button" onclick="closeLogin()" style="flex:1; background:#f1f5f9; border:none; border-radius:8px; padding:10px; font-size:0.88rem; font-weight:600; color:#475569; cursor:pointer;">Đóng</button>
          <button type="submit" style="flex:1; background:#2563eb; border:none; border-radius:8px; padding:10px; font-size:0.88rem; font-weight:600; color:#fff; cursor:pointer;">Lưu Thiết Lập</button>
        </div>
      </form>
    </div>
  </div>

  <!-- Hazard Reporting Modal (Voice Speech + Quick Chips + Auto GPS) -->
  <div id="hazardModal" class="modal-backdrop">
    <div class="modal-card" style="max-width: 460px; max-height: 92vh; display: flex; flex-direction: column; overflow: hidden;">
      <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:10px;">
        <div>
          <div class="modal-title" style="display:flex; align-items:center; gap:8px;">
            <span>🎙️ Báo Cáo Sự Cố Giao Thông</span>
            <span class="badge-ai">AI Parser + P7</span>
          </div>
          <div style="font-size:0.78rem; color:#64748b; margin-top:2px;">Ghi âm giọng nói tiếng Việt hoặc chọn thẻ nhanh</div>
        </div>
        <button type="button" class="btn-close-modal" onclick="closeHazardModal()">✕</button>
      </div>

      <div style="overflow-y:auto; flex:1; padding-right:4px;">
        <!-- Big Red Mic Button -->
        <div class="mic-section">
          <button type="button" class="btn-big-red-mic" id="btnBigRedMic" onclick="toggleVoiceSpeech()" title="Bấm để nói">
            <svg style="width:30px; height:30px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/></svg>
          </button>
          <div class="mic-status" id="micStatusText">Nhấn nút đỏ để nói (ví dụ: "Đoạn D2 trước cổng HUTECH ngập nửa bánh xe")</div>
        </div>

        <!-- GPS Auto Detection Card -->
        <div class="gps-status-card">
          <div class="gps-left">
            <span class="gps-icon">📍</span>
            <div>
              <div class="gps-title">Tọa độ GPS thiết bị (Tự động):</div>
              <div class="gps-coords" id="gpsDisplay">Đang định vị vệ tinh...</div>
            </div>
          </div>
          <button type="button" class="btn-refresh-gps" onclick="refreshGPS()">Cập nhật</button>
        </div>

        <!-- Quick Selection Chips: Hazard Category -->
        <div class="chip-section">
          <div class="chip-label">1. Loại sự cố (Bấm chọn nhanh):</div>
          <div class="chip-row" id="hazardTypeChips">
            <button type="button" class="chip active" onclick="selectHazardTypeChip('FLOOD', this, 'Ngập nước')">🌊 Ngập nước</button>
            <button type="button" class="chip" onclick="selectHazardTypeChip('POTHOLE', this, 'Ổ gà nguy hiểm')">🕳️ Ổ gà</button>
            <button type="button" class="chip" onclick="selectHazardTypeChip('ROADBLOCK', this, 'Lô cốt chắn đường')">🚧 Lô cốt</button>
            <button type="button" class="chip" onclick="selectHazardTypeChip('ACCIDENT', this, 'Va chạm kẹt xe')">⚠️ Kẹt xe</button>
          </div>
        </div>

        <!-- Quick Selection Chips: Depth Tag -->
        <div class="chip-section" id="depthChipSection">
          <div class="chip-label">2. Ước lượng mức nước:</div>
          <div class="chip-row" id="depthChips">
            <button type="button" class="chip" onclick="selectDepthChip(10, this, 'mắt cá chân ~10cm')">🦶 Mắt cá ~10cm</button>
            <button type="button" class="chip active" onclick="selectDepthChip(30, this, 'nửa bánh xe ~30cm')">🛵 Nửa bánh ~30cm</button>
            <button type="button" class="chip" onclick="selectDepthChip(35, this, 'lút bô xe ~35cm')">💨 Lút bô ~35cm</button>
            <button type="button" class="chip" onclick="selectDepthChip(50, this, 'lút yên xe ~50cm')">🌊 Lút yên ~50cm</button>
          </div>
        </div>

        <!-- Text Input & Voice Transcript Area -->
        <div style="margin-top:10px;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:5px;">
            <label style="font-size:0.78rem; font-weight:600; color:#475569;">Nội dung tin báo (AI sẽ phân tích tự động):</label>
          </div>
          <textarea id="hazardReportInput" class="input-box" rows="2" style="resize:none; font-size:0.86rem;" placeholder="Đoạn D2 trước cổng HUTECH ngập nửa bánh xe, xe chết máy liên tục..."></textarea>
        </div>

        <!-- AI Parsing & P7 Consensus Result Card -->
        <div id="aiConsensusResult" style="display:none; margin-top:10px; padding:12px; border-radius:10px; background:#f0fdf4; border:1.5px solid #86efac;">
          <div style="font-size:0.82rem; font-weight:700; color:#166534; display:flex; align-items:center; justify-content:space-between; margin-bottom:6px;">
            <span>🤖 Bóc tách LLM (Nguyên Phúc):</span>
            <span class="badge-ai" id="aiConfidenceBadge">Độ tin cậy: 92%</span>
          </div>
          <div style="font-size:0.78rem; color:#15803d; line-height:1.5;" id="aiParsedSummary"></div>
          
          <div style="margin-top:8px; padding-top:8px; border-top:1px dashed #86efac; font-size:0.78rem;" id="p7ConsensusSummary">
            <span style="font-weight:700; color:#1e40af;">⚖️ Lọc xác suất đồng thuận P7 (Trung Duy):</span>
            <div id="p7DetailText" style="color:#1d4ed8; margin-top:2px;"></div>
          </div>
        </div>
      </div>

      <div style="display:flex; gap:10px; margin-top:10px; padding-top:10px; border-top:1px solid #f1f5f9;">
        <button type="button" onclick="closeHazardModal()" style="flex:1; background:#f1f5f9; border:none; border-radius:8px; padding:11px; font-size:0.88rem; font-weight:600; color:#475569; cursor:pointer;">Đóng</button>
        <button type="button" id="btnSubmitReport" onclick="submitHazardReport()" style="flex:2; background:#2563eb; border:none; border-radius:8px; padding:11px; font-size:0.88rem; font-weight:600; color:#fff; cursor:pointer; display:flex; align-items:center; justify-content:center; gap:6px;">
          <span>Gửi Báo Cáo & Ghim Bản Đồ</span>
        </button>
      </div>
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
    let reportedHazardLayers = [];

    // Driving Simulation State
    let isSimulating = false;
    let simInterval = null;
    let simCarMarker = null;
    let simCurrentStep = 0;
    let alertedHazards = new Set();

    // Voice & GPS State
    let speechRecognition = null;
    let isRecordingVoice = false;
    let userGPS = { lat: 10.8035, lon: 106.7152, accuracy: 15 };
    let selectedHazardType = 'FLOOD';
    let selectedDepthCm = 30;
    let reportCountSession = 0;

    function initMap() {
      map = L.map('map', {
        zoomControl: false
      }).setView([10.8080, 106.7160], 14);

      L.control.zoom({ position: 'bottomright' }).addTo(map);

      L.tileLayer('https://tile.openstreetmap.de/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      }).addTo(map);

      updateSummaryText();
      initSpeech();
      refreshGPS();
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

      const tabs = document.querySelectorAll('.route-tab');
      tabs.forEach((tab, i) => {
        if (i === idx) {
          tab.classList.add('active');
        } else {
          tab.classList.remove('active');
        }
      });

      if (activeRouteLayer && altRouteLayer) {
        const r0 = currentRouteList[0];
        const r1 = currentRouteList[1];

        if (idx === 0) {
          activeRouteLayer.setStyle({
            color: r0.hasFlood ? '#dc2626' : '#2563eb',
            weight: 6,
            opacity: 0.95
          });
          activeRouteLayer.bringToFront();

          altRouteLayer.setStyle({
            color: r1.hasFlood ? '#ef4444' : '#60a5fa',
            weight: 5,
            opacity: r1.hasFlood ? 0.85 : 0.60
          });
        } else {
          altRouteLayer.setStyle({
            color: r1.hasFlood ? '#dc2626' : '#2563eb',
            weight: 6,
            opacity: 0.95
          });
          altRouteLayer.bringToFront();

          activeRouteLayer.setStyle({
            color: r0.hasFlood ? '#ef4444' : '#60a5fa',
            weight: 5,
            opacity: r0.hasFlood ? 0.85 : 0.60
          });
        }
      }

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

      if (isSimulating) {
        stopDriveSimulation();
      }
    }

    async function executeRouting() {
      const orig = document.getElementById('originSelect').value;
      const dest = document.getElementById('destSelect').value;
      const vehTier = activeVehicle ? activeVehicle.tier : 'SCOOTER_AUTO';
      const hSafeM = activeVehicle ? activeVehicle.h_safe_m : 0.20;
      const hSafeCm = Math.round(hSafeM * 100);
      const vehName = activeVehicle ? `${activeVehicle.brand} ${activeVehicle.model}` : 'Honda Vision';

      const timeVal = document.getElementById('departureTimeInput').value || '17:30';
      const timeParts = timeVal.split(':');
      const hour = parseInt(timeParts[0], 10);
      const minute = parseInt(timeParts[1] || '0', 10);

      const isPeakTide = (hour >= 16 && (hour < 19 || (hour === 19 && minute <= 15)));
      const scen = isPeakTide ? 'flood' : 'dry';

      updateSummaryText();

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

      const startIcon = L.divIcon({
        className: 'custom-pin',
        html: '<div style="width:24px; height:24px; background:#10b981; border:3px solid #fff; border-radius:50%; box-shadow:0 3px 8px rgba(0,0,0,0.3); display:flex; align-items:center; justify-content:center; color:#fff; font-size:11px; font-weight:700;">A</div>',
        iconSize: [24, 24],
        iconAnchor: [12, 12]
      });
      startMarker = L.marker([pA.lat, pA.lon], { icon: startIcon }).addTo(map);

      const endIcon = L.divIcon({
        className: 'custom-pin',
        html: '<div style="width:24px; height:24px; background:#ef4444; border:3px solid #fff; border-radius:50%; box-shadow:0 3px 8px rgba(0,0,0,0.3); display:flex; align-items:center; justify-content:center; color:#fff; font-size:11px; font-weight:700;">B</div>',
        iconSize: [24, 24],
        iconAnchor: [12, 12]
      });
      endMarker = L.marker([pB.lat, pB.lon], { icon: endIcon }).addTo(map);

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

      const safeKey = `${orig}_${dest}_${vehTier}_flood`;
      const directKey = `${orig}_${dest}_${vehTier}_dry`;
      
      const safeRoute = ROUTES[safeKey] || ROUTES[`${orig}_${dest}_SCOOTER_AUTO_flood`];
      const directRoute = ROUTES[directKey] || ROUTES[`${orig}_${dest}_SCOOTER_AUTO_dry`];

      currentRouteList = [];
      const hasDetour = safeRoute && directRoute && (safeRoute.distance_m !== directRoute.distance_m);

      if (isFlooded && isBlocked && hasDetour) {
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

      if (currentRouteList.length > 1) {
        const r1 = currentRouteList[1];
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

      const groupLayers = [activeRouteLayer];
      if (altRouteLayer) groupLayers.push(altRouteLayer);
      map.fitBounds(new L.featureGroup(groupLayers).getBounds(), { padding: [60, 60] });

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

      selectActiveRoute(0);
    }

    // ==========================================
    // MODULE: SIMULATION & PHONE VIBRATION (HAPTIC)
    // ==========================================
    function calculateDistanceM(lat1, lon1, lat2, lon2) {
      const R = 6371000;
      const dLat = (lat2 - lat1) * Math.PI / 180;
      const dLon = (lon2 - lon1) * Math.PI / 180;
      const a = Math.sin(dLat/2) * Math.sin(dLat/2) +
                Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
                Math.sin(dLon/2) * Math.sin(dLon/2);
      const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
      return R * c;
    }

    function playBeepSound() {
      try {
        const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.type = 'sine';
        osc.frequency.setValueAtTime(880, audioCtx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(440, audioCtx.currentTime + 0.3);
        gain.gain.setValueAtTime(0.25, audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.35);
        osc.start();
        osc.stop(audioCtx.currentTime + 0.35);
      } catch (e) {
        console.log('Web Audio Context not allowed yet:', e);
      }
    }

    function triggerHapticAndVoiceAlert(distM, depthCm, hazardName) {
      // 1. Phone Vibration via HTML5 Vibration API
      if ('vibrate' in navigator) {
        try {
          navigator.vibrate([400, 150, 400, 150, 600]);
        } catch (e) {
          console.log('Vibration error:', e);
        }
      }

      // 2. Acoustic beep sound
      playBeepSound();

      // 3. Voice Speech synthesizer (Tiếng Việt)
      if ('speechSynthesis' in window) {
        try {
          window.speechSynthesis.cancel();
          const text = `Cảnh báo! Phía trước 50 mét có đoạn ${hazardName} sâu ${depthCm} xăng-ti-mét. Vui lòng giảm tốc độ hoặc chuyển hướng!`;
          const utterance = new SpeechSynthesisUtterance(text);
          utterance.lang = 'vi-VN';
          utterance.rate = 1.05;
          window.speechSynthesis.speak(utterance);
        } catch (e) {
          console.log('Speech synthesis error:', e);
        }
      }

      // 4. Visual Flashing Alert Banner
      const banner = document.getElementById('hapticAlertBanner');
      const sub = document.getElementById('hapticAlertSub');
      if (banner && sub) {
        sub.innerHTML = `Phía trước <b>${Math.round(distM)} mét</b> có điểm <b>${hazardName} (${depthCm} cm)</b>! Thiết bị đang rung haptic & phát giọng nói cảnh báo.`;
        banner.style.display = 'flex';
      }
    }

    function dismissHapticAlert() {
      const banner = document.getElementById('hapticAlertBanner');
      if (banner) banner.style.display = 'none';
    }

    function toggleDriveSimulation() {
      if (isSimulating) {
        stopDriveSimulation();
      } else {
        startDriveSimulation();
      }
    }

    function startDriveSimulation() {
      if (!currentRouteList || currentRouteList.length === 0) return;
      const activeR = currentRouteList[selectedRouteIndex];
      if (!activeR || !activeR.coords || activeR.coords.length < 2) return;

      isSimulating = true;
      simCurrentStep = 0;
      alertedHazards.clear();
      dismissHapticAlert();

      const btn = document.getElementById('btnSimulateDrive');
      const lbl = document.getElementById('simLabel');
      const ico = document.getElementById('simIcon');
      btn.classList.add('running');
      lbl.innerText = 'Dừng mô phỏng';
      ico.innerText = '⏹️';

      const vehIconStr = (activeVehicle && activeVehicle.tier.includes('CAR') || activeVehicle.tier.includes('SUV') || activeVehicle.tier.includes('SEDAN')) ? '🚗' : '🛵';
      const carIcon = L.divIcon({
        className: 'sim-car-icon',
        html: `<div style="font-size:22px; filter:drop-shadow(0 2px 5px rgba(0,0,0,0.4));">${vehIconStr}</div>`,
        iconSize: [26, 26],
        iconAnchor: [13, 13]
      });

      if (simCarMarker) map.removeLayer(simCarMarker);
      const startCoord = activeR.coords[0];
      simCarMarker = L.marker(startCoord, { icon: carIcon }).addTo(map);

      // Known hazard list to monitor: Ung Van Khiem (32cm) + dynamic reports
      const hazardsToMonitor = [
        { id: 'ung_van_khiem_flood', lat: 10.8059, lon: 106.7160, depthCm: 32, name: 'ngập nước' }
      ];

      // Add dynamically reported hazards
      reportedHazardLayers.forEach((h, idx) => {
        hazardsToMonitor.push({
          id: `dyn_${idx}`,
          lat: h.lat,
          lon: h.lon,
          depthCm: h.depthCm || 30,
          name: h.name || 'ngập nước'
        });
      });

      const totalSteps = activeR.coords.length;
      simInterval = setInterval(() => {
        if (simCurrentStep >= totalSteps) {
          stopDriveSimulation();
          return;
        }

        const curr = activeR.coords[simCurrentStep];
        simCarMarker.setLatLng(curr);

        // Check proximity to hazards
        hazardsToMonitor.forEach(h => {
          if (!alertedHazards.has(h.id)) {
            const dist = calculateDistanceM(curr[0], curr[1], h.lat, h.lon);
            // Trigger threshold <= 60 meters
            if (dist <= 60) {
              alertedHazards.add(h.id);
              triggerHapticAndVoiceAlert(dist, h.depthCm, h.name);
            }
          }
        });

        simCurrentStep++;
      }, 350);
    }

    function stopDriveSimulation() {
      isSimulating = false;
      if (simInterval) {
        clearInterval(simInterval);
        simInterval = null;
      }
      if (simCarMarker) {
        map.removeLayer(simCarMarker);
        simCarMarker = null;
      }
      const btn = document.getElementById('btnSimulateDrive');
      const lbl = document.getElementById('simLabel');
      const ico = document.getElementById('simIcon');
      if (btn) {
        btn.classList.remove('running');
        lbl.innerText = 'Lái xe (Mô phỏng & Rung)';
        ico.innerText = '🚗';
      }
    }

    // ==========================================
    // MODULE: HAZARD REPORTING (VOICE + CHIPS + GPS)
    // ==========================================
    function initSpeech() {
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (SpeechRecognition) {
        speechRecognition = new SpeechRecognition();
        speechRecognition.continuous = false;
        speechRecognition.interimResults = true;
        speechRecognition.lang = 'vi-VN';

        speechRecognition.onstart = function() {
          isRecordingVoice = true;
          updateMicUI(true);
        };

        speechRecognition.onresult = function(event) {
          let text = '';
          for (let i = event.resultIndex; i < event.results.length; ++i) {
            text += event.results[i][0].transcript;
          }
          document.getElementById('hazardReportInput').value = text;
        };

        speechRecognition.onerror = function(event) {
          isRecordingVoice = false;
          updateMicUI(false);
          document.getElementById('micStatusText').innerText = 'Không nhận diện được giọng nói. Bạn có thể chọn thẻ nhanh hoặc gõ trực tiếp!';
        };

        speechRecognition.onend = function() {
          isRecordingVoice = false;
          updateMicUI(false);
          document.getElementById('micStatusText').innerText = 'Đã nhận diện giọng nói! Bạn có thể chỉnh sửa thêm trước khi gửi.';
        };
      }
    }

    function toggleVoiceSpeech() {
      if (!speechRecognition) {
        alert('Trình duyệt của bạn không hỗ trợ Web Speech API trực tiếp. Bạn vẫn có thể bấm các Thẻ Chọn Nhanh bên dưới để tạo tin báo tức thì!');
        return;
      }

      if (isRecordingVoice) {
        speechRecognition.stop();
      } else {
        document.getElementById('hazardReportInput').value = '';
        try {
          speechRecognition.start();
        } catch (e) {
          console.log('Speech recognition start error:', e);
        }
      }
    }

    function updateMicUI(listening) {
      const btn = document.getElementById('btnBigRedMic');
      const statusText = document.getElementById('micStatusText');
      if (listening) {
        btn.classList.add('listening');
        statusText.innerHTML = '<span style="color:#dc2626; font-weight:700;">Đang lắng nghe tiếng Việt... Hãy nói: "Đoạn D2 ngập nửa bánh xe"</span>';
      } else {
        btn.classList.remove('listening');
      }
    }

    function refreshGPS() {
      const gpsDisplay = document.getElementById('gpsDisplay');
      if (gpsDisplay) gpsDisplay.innerText = 'Đang dò vị trí vệ tinh GPS...';

      if (navigator.geolocation) {
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            userGPS.lat = pos.coords.latitude;
            userGPS.lon = pos.coords.longitude;
            userGPS.accuracy = Math.round(pos.coords.accuracy);
            if (gpsDisplay) {
              gpsDisplay.innerHTML = `<b>${userGPS.lat.toFixed(4)}, ${userGPS.lon.toFixed(4)}</b> (Độ chuẩn xác: ~${userGPS.accuracy}m)`;
            }
          },
          (err) => {
            userGPS.lat = 10.8035;
            userGPS.lon = 106.7152;
            if (gpsDisplay) {
              gpsDisplay.innerHTML = `<b>10.8035, 106.7152</b> (Khu vực ĐH HUTECH / D2, Q. Bình Thạnh)`;
            }
          },
          { timeout: 7000, enableHighAccuracy: true }
        );
      } else {
        userGPS.lat = 10.8035;
        userGPS.lon = 106.7152;
        if (gpsDisplay) {
          gpsDisplay.innerHTML = `<b>10.8035, 106.7152</b> (Q. Bình Thạnh)`;
        }
      }
    }

    function selectHazardTypeChip(type, el, label) {
      selectedHazardType = type;
      document.querySelectorAll('#hazardTypeChips .chip').forEach(c => c.classList.remove('active'));
      el.classList.add('active');

      const depthSection = document.getElementById('depthChipSection');
      if (type === 'FLOOD') {
        depthSection.style.display = 'block';
      } else {
        depthSection.style.display = 'none';
      }

      updateReportInputFromChips();
    }

    function selectDepthChip(depthCm, el, label) {
      selectedDepthCm = depthCm;
      document.querySelectorAll('#depthChips .chip').forEach(c => c.classList.remove('active'));
      el.classList.add('active');

      updateReportInputFromChips();
    }

    function updateReportInputFromChips() {
      const inp = document.getElementById('hazardReportInput');
      if (!inp.value || inp.value.includes('ngập') || inp.value.includes('ổ gà') || inp.value.includes('lô cốt')) {
        let depthStr = selectedDepthCm === 10 ? 'mắt cá chân ~10cm' : selectedDepthCm === 30 ? 'nửa bánh xe ~30cm' : selectedDepthCm === 35 ? 'lút bô ~35cm' : 'lút yên ~50cm';
        if (selectedHazardType === 'FLOOD') {
          inp.value = `Đoạn D2 Nguyễn Gia Trí trước cổng trường ngập ${depthStr}, xe chết máy liên tục`;
        } else if (selectedHazardType === 'POTHOLE') {
          inp.value = `Có ổ gà lớn nguy hiểm trên mặt đường D2, nguy cơ té ngã`;
        } else if (selectedHazardType === 'ROADBLOCK') {
          inp.value = `Lô cốt rào chắn thi công chiếm hết nửa làn đường Ung Văn Khiêm`;
        } else {
          inp.value = `Va chạm giao thông gây kẹt xe kéo dài đoạn Hàng Xanh`;
        }
      }
    }

    function openHazardModal() {
      document.getElementById('hazardModal').style.display = 'flex';
      refreshGPS();
      if (!document.getElementById('hazardReportInput').value) {
        updateReportInputFromChips();
      }
    }

    function closeHazardModal() {
      if (speechRecognition && isRecordingVoice) {
        speechRecognition.stop();
      }
      document.getElementById('hazardModal').style.display = 'none';
    }

    async function submitHazardReport() {
      const text = document.getElementById('hazardReportInput').value || 'Đoạn D2 trước cổng HUTECH ngập nửa bánh xe';
      const btn = document.getElementById('btnSubmitReport');
      btn.innerText = 'Đang phân tích AI & P7...';
      btn.disabled = true;

      reportCountSession++;

      let responseData = null;
      try {
        const resp = await fetch(`/api/parse_hazard?text=${encodeURIComponent(text)}&lat=${userGPS.lat}&lon=${userGPS.lon}`);
        if (resp.ok) {
          responseData = await resp.json();
        }
      } catch (e) {
        console.log('Server offline, using client-side fallback extractor:', e);
      }

      // Offline deterministic fallback matching Phúc's parser & Duy's consensus
      if (!responseData) {
        let street = "Nguyễn Gia Trí (D2)";
        let depth_cm = selectedDepthCm;
        if (text.toLowerCase().includes("mắt cá")) depth_cm = 10;
        else if (text.toLowerCase().includes("nửa bánh")) depth_cm = 30;
        else if (text.toLowerCase().includes("lút bô")) depth_cm = 35;
        else if (text.toLowerCase().includes("lút yên")) depth_cm = 50;

        const isVerified = (reportCountSession >= 2);
        const prob = isVerified ? 0.99 : 0.475;

        responseData = {
          text: text,
          parsed: {
            street: street,
            hazard_type: selectedHazardType,
            depth_cm: depth_cm,
            severity: depth_cm >= 30 ? "HIGH" : "MEDIUM",
            confidence: 0.92
          },
          lat: userGPS.lat,
          lon: userGPS.lon,
          verified: isVerified,
          consensus_probability: prob,
          pending_count: isVerified ? 0 : 1,
          verified_count: isVerified ? 1 : 0
        };
      }

      btn.innerText = 'Gửi Báo Cáo & Ghim Bản Đồ';
      btn.disabled = false;

      // Render AI & Consensus Result Card
      const resultCard = document.getElementById('aiConsensusResult');
      const aiSummary = document.getElementById('aiParsedSummary');
      const aiBadge = document.getElementById('aiConfidenceBadge');
      const p7Detail = document.getElementById('p7DetailText');

      resultCard.style.display = 'block';
      aiBadge.innerText = `Độ tin cậy AI: ${Math.round(responseData.parsed.confidence * 100)}%`;
      aiSummary.innerHTML = `
        • <b>Tuyến đường:</b> ${responseData.parsed.street}<br>
        • <b>Loại sự cố:</b> ${responseData.parsed.hazard_type} | <b>Mức nước:</b> ${responseData.parsed.depth_cm} cm | <b>Mức độ:</b> ${responseData.parsed.severity}
      `;

      if (responseData.verified) {
        p7Detail.innerHTML = `<span style="color:#059669; font-weight:700;">✅ ĐÃ XÁC THỰC ĐỒNG THUẬN (Quorum 2/2 tin báo trong 50m / 5 phút)!</span><br>Xác suất sự cố thật: <b>${(responseData.consensus_probability * 100).toFixed(1)}%</b>. Đã cập nhật vào bảng băm Delta Overlay & ghim vị trí lên bản đồ ngay lập tức!`;
      } else {
        p7Detail.innerHTML = `<span style="color:#d97706; font-weight:700;">⏳ ĐANG CHỜ ĐỒNG THUẬN (1/2 tin báo, P=${(responseData.consensus_probability * 100).toFixed(1)}%)</span><br>Hệ thống tạm giữ trong hàng đợi Pending. Hãy gửi thêm 1 tin báo tương tự hoặc bấm gửi lại để đạt Quorum kích hoạt xác thực!`;
      }

      // Pin Hazard on Map
      const hLat = responseData.lat;
      const hLon = responseData.lon;
      const hCircle = L.circle([hLat, hLon], {
        radius: 80,
        color: '#dc2626',
        fillColor: '#ef4444',
        fillOpacity: 0.35,
        weight: 2
      }).addTo(map);

      const hIcon = L.divIcon({
        className: 'new-hazard-pin',
        html: `<div style="background:#dc2626; color:#fff; padding:4px 9px; border-radius:12px; font-size:11px; font-weight:700; box-shadow:0 3px 8px rgba(0,0,0,0.3); white-space:nowrap;">⚠️ ${responseData.parsed.hazard_type === 'FLOOD' ? 'Ngập ' + responseData.parsed.depth_cm + 'cm' : responseData.parsed.hazard_type}</div>`,
        iconAnchor: [40, 12]
      });
      const hMarker = L.marker([hLat, hLon], { icon: hIcon }).addTo(map);

      reportedHazardLayers.push({
        lat: hLat,
        lon: hLon,
        depthCm: responseData.parsed.depth_cm,
        name: responseData.parsed.hazard_type === 'FLOOD' ? 'ngập nước' : 'sự cố đường'
      });

      map.panTo([hLat, hLon]);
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
