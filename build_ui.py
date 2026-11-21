import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from smartroute.crowd_consensus.dataset import VEHICLE_CATALOG

catalog_json = json.dumps(VEHICLE_CATALOG, ensure_ascii=False)
routes_json = (ROOT / "data" / "precomputed_routes.json").read_text(encoding="utf-8")
graph_compact_json = (ROOT / "data" / "graph_compact.json").read_text(encoding="utf-8")

html = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>SmartRoute - Điều Hướng & Cảnh Báo Ngập Đô Thị</title>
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

    /* Floating Bottom ETA Card (Compact 1-Row Pill) */
    .bottom-card {
      position: absolute;
      bottom: 20px;
      left: 16px;
      width: auto;
      min-width: 240px;
      max-width: calc(100vw - 92px);
      background: #ffffff;
      border-radius: 14px;
      padding: 8px 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      box-shadow: 0 8px 24px -4px rgba(0, 0, 0, 0.14), 0 4px 6px -2px rgba(0, 0, 0, 0.05);
      z-index: 1000;
      border: 1px solid #e2e8f0;
      overflow: hidden;
      transition: all 0.28s cubic-bezier(0.4, 0, 0.2, 1);
    }
    .eta-header {
      padding: 0;
      display: flex;
      align-items: center;
      background: #ffffff;
      flex-shrink: 0;
    }
    .eta-main {
      display: flex;
      align-items: baseline;
      gap: 5px;
    }
    .eta-time {
      font-size: 1.12rem;
      font-weight: 700;
      color: #059669;
    }
    .eta-distance {
      font-size: 0.8rem;
      color: #64748b;
      font-weight: 500;
    }
    .eta-right {
      display: flex;
      align-items: center;
      gap: 8px;
    }

    .bottom-card-body {
      padding: 0;
      flex-shrink: 0;
    }

    .nav-actions-bar {
      margin-top: 0;
    }
    .btn-start-navigation:disabled { opacity: 0.5; cursor: not-allowed; }
    .btn-start-navigation {
      width: auto;
      background: #059669;
      color: #ffffff;
      border: none;
      border-radius: 10px;
      padding: 8px 14px;
      font-size: 0.85rem;
      font-weight: 700;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
      box-shadow: 0 4px 12px rgba(5, 150, 105, 0.28);
    }
    .btn-start-navigation:hover {
      background: #047857;
      box-shadow: 0 6px 16px rgba(5, 150, 105, 0.38);
    }
    .btn-start-navigation.running {
      background: #dc2626;
      box-shadow: 0 4px 14px rgba(220, 38, 38, 0.35);
      animation: pulseBtn 1s infinite alternate;
    }
    @keyframes pulseBtn {
      from { transform: scale(1); }
      to { transform: scale(1.02); }
    }

    /* Floating Action Button (FAB) - Clean Rounded Mic Only */
    .fab-report-hazard {
      position: absolute;
      bottom: 24px;
      right: 20px;
      z-index: 1000;
      width: 56px;
      height: 56px;
      background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
      color: #ffffff;
      border: 3px solid #ffffff;
      border-radius: 50%;
      padding: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      box-shadow: 0 8px 24px rgba(220, 38, 38, 0.38);
      transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
      user-select: none;
      -webkit-user-select: none;
      touch-action: manipulation;
    }
    .fab-report-hazard:hover {
      transform: translateY(-2px) scale(1.06);
      box-shadow: 0 12px 28px rgba(220, 38, 38, 0.48);
    }
    .fab-report-hazard.holding {
      transform: scale(1.12);
      box-shadow: 0 0 0 8px rgba(239, 68, 68, 0.35), 0 8px 24px rgba(220, 38, 38, 0.5);
    }
    .fab-report-hazard.listening-quick {
      background: #991b1b;
      animation: micPulse 1.2s infinite;
    }
    @keyframes micPulse {
      0% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.7); }
      70% { box-shadow: 0 0 0 16px rgba(239, 68, 68, 0); }
      100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }
    }
    .fab-hold-toast {
      position: absolute;
      bottom: 88px;
      right: 20px;
      z-index: 1001;
      background: rgba(15, 23, 42, 0.92);
      color: #ffffff;
      padding: 8px 14px;
      border-radius: 12px;
      font-size: 0.82rem;
      font-weight: 600;
      box-shadow: 0 8px 20px rgba(0, 0, 0, 0.25);
      display: none;
      max-width: 280px;
      backdrop-filter: blur(8px);
    }

    /* Apple Maps Navigation Puck (Circle with directional arrow) */
    .apple-nav-puck-wrapper {
      background: transparent !important;
      border: none !important;
      overflow: visible !important;
    }
    .apple-nav-puck {
      width: 34px;
      height: 34px;
      border-radius: 50%;
      background: #ffffff;
      border: 2.5px solid #ffffff;
      box-shadow: 0 4px 12px rgba(0, 122, 255, 0.45), 0 0 0 6px rgba(0, 122, 255, 0.16);
      display: flex;
      align-items: center;
      justify-content: center;
      transition: transform 0.25s linear;
    }
    .apple-nav-puck svg {
      width: 18px;
      height: 18px;
      fill: #007AFF;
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

    /* Modal Backdrop */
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

    /* Minimalist Mic Section */
    .mic-section {
      display: flex;
      justify-content: center;
      padding: 10px 0 16px 0;
    }
    .btn-big-red-mic {
      width: 68px;
      height: 68px;
      border-radius: 50%;
      background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
      border: 3px solid #fee2e2;
      color: #ffffff;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      box-shadow: 0 6px 20px rgba(239, 68, 68, 0.35);
      transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
    }
    .btn-big-red-mic:hover {
      transform: scale(1.06);
      box-shadow: 0 10px 24px rgba(239, 68, 68, 0.45);
    }
    .btn-big-red-mic.listening {
      background: linear-gradient(135deg, #dc2626 0%, #991b1b 100%);
      border-color: #fca5a5;
      animation: micRipplePulse 1.2s infinite;
    }
    @keyframes micRipplePulse {
      0% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.6); }
      70% { box-shadow: 0 0 0 18px rgba(239, 68, 68, 0); }
      100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }
    }

    /* Clean Quick Selection Chips */
    .chip-section {
      margin-bottom: 12px;
    }
    .chip-label {
      font-size: 0.78rem;
      font-weight: 600;
      color: #64748b;
      margin-bottom: 6px;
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
        bottom: 14px;
        left: 10px;
        width: calc(100vw - 78px);
        max-width: calc(100vw - 78px);
        padding: 7px 10px;
      }
      .eta-time {
        font-size: 1.05rem;
      }
      .eta-distance {
        font-size: 0.76rem;
      }
      .btn-start-navigation {
        padding: 7px 12px;
        font-size: 0.82rem;
      }
      .fab-report-hazard {
        bottom: 14px;
        right: 10px;
        width: 48px;
        height: 48px;
      }
      .fab-hold-toast {
        bottom: 70px;
        right: 10px;
      }
      .leaflet-bottom.leaflet-right {
        bottom: 66px !important;
      }
    }

    /* Apple Maps Style Route Callout Badges - Snug fit touching the road */
    .apple-callout-wrapper {
      background: transparent !important;
      border: none !important;
      overflow: visible !important;
    }
    .apple-callout-badge {
      position: absolute;
      bottom: 5px; /* Sát rạt con đường: mũi tên chạm thẳng vào tim đường */
      left: 0;
      transform: translateX(-50%);
      background: #ffffff;
      border: 1.5px solid #cbd5e1;
      border-radius: 9px;
      padding: 3px 9px;
      box-shadow: 0 3px 10px rgba(0, 0, 0, 0.18);
      text-align: center;
      cursor: pointer;
      white-space: nowrap;
      font-family: 'Be Vietnam Pro', -apple-system, BlinkMacSystemFont, sans-serif;
      transition: all 0.15s ease-out;
      pointer-events: auto;
    }
    .apple-callout-badge:hover {
      transform: translateX(-50%) scale(1.06);
    }
    .apple-callout-badge.active {
      background: #2563eb;
      border-color: #1d4ed8;
      color: #ffffff;
      box-shadow: 0 4px 14px rgba(37, 99, 235, 0.45);
      z-index: 1000;
    }
    .apple-callout-badge.danger {
      border-color: #fca5a5;
    }
    .apple-callout-badge.active.danger {
      background: #dc2626;
      border-color: #b91c1c;
      color: #ffffff;
      box-shadow: 0 4px 14px rgba(220, 38, 38, 0.45);
    }
    .apple-callout-time {
      font-size: 0.86rem;
      font-weight: 800;
      line-height: 1.1;
    }
    .apple-callout-tag {
      font-size: 0.68rem;
      font-weight: 600;
      opacity: 0.9;
      margin-top: 1px;
    }
    .apple-callout-badge.danger .apple-callout-tag {
      color: #dc2626;
    }
    .apple-callout-badge.active .apple-callout-tag {
      color: #dbeafe;
    }
    .apple-callout-badge.active.danger .apple-callout-tag {
      color: #fee2e2;
    }
    /* Arrow tip touches the exact road line */
    .apple-callout-arrow {
      position: absolute;
      bottom: -5px;
      left: 50%;
      transform: translateX(-50%);
      width: 0;
      height: 0;
      border-left: 5px solid transparent;
      border-right: 5px solid transparent;
      border-top: 5px solid #ffffff;
    }
    .apple-callout-badge.active .apple-callout-arrow {
      border-top-color: #2563eb;
    }
    .apple-callout-badge.active.danger .apple-callout-arrow {
      border-top-color: #dc2626;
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
        <button class="user-avatar-btn" onclick="openLogin()" id="avatarBtn" title="Cài đặt phương tiện">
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
            <option value="hutech">ĐH HUTECH (Điện Biên Phủ)</option>
            <option value="ftu2">ĐH Ngoại Thương CS2 (D2)</option>
            <option value="ung_van_khiem">Đường Ung Văn Khiêm</option>
            <option value="landmark81">Vinhome Landmark 81</option>
            <option value="thanh_da">Bán đảo Thanh Đa</option>
          </select>
          <select id="destSelect" class="input-box" onchange="updateSummaryText()">
            <option value="ftu2" selected>ĐH Ngoại Thương CS2 (D2)</option>
            <option value="hutech">ĐH HUTECH (Điện Biên Phủ)</option>
            <option value="landmark81">Vinhome Landmark 81</option>
            <option value="ung_van_khiem">Đường Ung Văn Khiêm</option>
            <option value="thanh_da">Bán đảo Thanh Đa</option>
            <option value="hang_xanh">Ngã tư Hàng Xanh</option>
            <option value="ba_chieu">Chợ Bà Chiểu</option>
            <option value="bx_mien_dong">Bến xe Miền Đông cũ</option>
            <option value="binh_trieu">Cầu Bình Triệu</option>
          </select>
        </div>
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
    <div id="routingNotice" role="status" aria-live="polite" hidden style="padding:8px 12px;font-size:13px"></div>
    <div class="eta-header">
      <div class="eta-main">
        <div class="eta-time" id="etaTime">4 phút</div>
        <div class="eta-distance" id="etaDistance">• 1.9 km</div>
      </div>
    </div>

    <div class="bottom-card-body" id="bottomCardBody">
      <!-- Google Maps Multi-Route Selector Tabs -->
      <div class="route-tabs-container" id="routeTabsContainer" style="display:none;"></div>



      <!-- Streamlined Single Primary Start Button -->
      <div class="nav-actions-bar">
        <button type="button" class="btn-start-navigation" id="btnSimulateDrive" onclick="toggleDriveSimulation()">
          <svg style="width:18px; height:18px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg>
          <span id="simLabel">Bắt đầu</span>
        </button>
      </div>
    </div>
  </div>

  <!-- Floating Quick Voice Toast -->
  <div id="fabHoldToast" class="fab-hold-toast"></div>

  <!-- Floating Action Button for Hazard Reporting (Rounded Mic Only) -->
  <button id="fabReportBtn" class="fab-report-hazard" title="1 click: Mở báo cáo | 2 click: Ghi âm ngay">
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/>
      <path d="M19 10v2a7 7 0 0 1-14 0v-2"/>
      <line x1="12" y1="19" x2="12" y2="23"/>
      <line x1="8" y1="23" x2="16" y2="23"/>
    </svg>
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

          <!-- Always-visible Add Custom Vehicle & Clearance Box -->
          <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:8px 10px; margin-bottom:8px;">
            <div style="font-size:0.75rem; font-weight:600; color:#334155; margin-bottom:6px;">➕ Thêm dòng xe mới & mức chịu ngập (gầm xe):</div>
            <div style="display:flex; gap:6px; align-items:center; flex-wrap:wrap;">
              <input type="text" id="customVehNameInput" class="input-box" placeholder="Tên xe (VD: SH 350i, Cybertruck...)" style="flex:1; min-width:130px; padding:6px 8px; font-size:0.8rem;">
              <select id="customVehTierSelect" onchange="syncCustomTierDefaultCm(this.value)" style="padding:6px 6px; font-size:0.78rem; border-radius:8px; border:1px solid #cbd5e1; background:#fff;">
                <option value="SCOOTER_AUTO">🛵 Tay ga</option>
                <option value="MOTORBIKE_MANUAL">🏍️ Xe số</option>
                <option value="SEDAN">🚗 Sedan</option>
                <option value="SUV">🚙 SUV/Bán tải</option>
              </select>
              <div style="display:flex; align-items:center; gap:3px;">
                <input type="number" id="customVehCmInput" value="20" min="5" max="150" step="1" class="input-box" style="width:62px; padding:6px 6px; font-size:0.8rem; text-align:center;" title="Độ cao chịu ngập an toàn (cm)">
                <span style="font-size:0.76rem; color:#475569; font-weight:600;">cm</span>
              </div>
              <button type="button" onclick="addCustomVehicleFromBar()" style="background:#059669; color:#fff; border:none; border-radius:8px; padding:6px 11px; font-size:0.78rem; font-weight:700; cursor:pointer; white-space:nowrap;">+ Thêm</button>
            </div>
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

  <!-- Streamlined Hazard Reporting Modal -->
  <div id="hazardModal" class="modal-backdrop">
    <div class="modal-card" style="max-width: 440px; max-height: 90vh; display: flex; flex-direction: column; overflow: hidden;">
      <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px;">
        <div class="modal-title">Báo sự cố</div>
        <button type="button" class="btn-close-modal" onclick="closeHazardModal()">✕</button>
      </div>

      <div style="overflow-y:auto; flex:1; padding-right:4px;">
        <!-- Clean Big Red Mic Button -->
        <div class="mic-section">
          <button type="button" class="btn-big-red-mic" id="btnBigRedMic" onclick="toggleVoiceSpeech()" title="Bấm để nói">
            <svg style="width:32px; height:32px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/></svg>
          </button>
        </div>

        <!-- Clean Chips: Hazard Category -->
        <div class="chip-section">
          <div class="chip-label">Loại sự cố:</div>
          <div class="chip-row" id="hazardTypeChips">
            <button type="button" class="chip active" onclick="selectHazardTypeChip('FLOOD', this)">🌊 Ngập nước</button>
            <button type="button" class="chip" onclick="selectHazardTypeChip('POTHOLE', this)">🕳️ Ổ gà</button>
            <button type="button" class="chip" onclick="selectHazardTypeChip('ROADBLOCK', this)">🚧 Lô cốt</button>
            <button type="button" class="chip" onclick="selectHazardTypeChip('ACCIDENT', this)">⚠️ Kẹt xe</button>
          </div>
        </div>

        <!-- Clean Chips: Depth Tag -->
        <div class="chip-section" id="depthChipSection">
          <div class="chip-label">Mức nước:</div>
          <div class="chip-row" id="depthChips">
            <button type="button" class="chip" onclick="selectDepthChip(10, this)">Mắt cá ~10cm</button>
            <button type="button" class="chip active" onclick="selectDepthChip(30, this)">Nửa bánh ~30cm</button>
            <button type="button" class="chip" onclick="selectDepthChip(35, this)">Lút bô ~35cm</button>
            <button type="button" class="chip" onclick="selectDepthChip(50, this)">Lút yên ~50cm</button>
          </div>
        </div>

        <!-- Text Input & Voice Transcript Area -->
        <div style="margin-top:10px;">
          <textarea id="hazardReportInput" class="input-box" rows="2" style="resize:none; font-size:0.86rem;" placeholder="Nhập hoặc nói chi tiết sự cố..."></textarea>
        </div>

        <!-- Concise Feedback Card (Appears after report) -->
        <div id="aiConsensusResult" style="display:none; margin-top:10px; padding:10px 12px; border-radius:10px; background:#f0fdf4; border:1px solid #86efac; font-size:0.8rem; color:#15803d; line-height:1.45;">
          <div id="aiParsedSummary"></div>
          <div id="p7DetailText" style="margin-top:4px; font-weight:600;"></div>
        </div>
      </div>

      <div style="display:flex; gap:10px; margin-top:12px; padding-top:10px; border-top:1px solid #f1f5f9;">
        <button type="button" onclick="closeHazardModal()" style="flex:1; background:#f1f5f9; border:none; border-radius:10px; padding:11px; font-size:0.88rem; font-weight:600; color:#64748b; cursor:pointer;">Hủy</button>
        <button type="button" id="btnSubmitReport" onclick="submitHazardReport()" style="flex:1.8; background:#2563eb; border:none; border-radius:10px; padding:11px; font-size:0.88rem; font-weight:700; color:#fff; cursor:pointer;">
          <span>Gửi báo cáo</span>
        </button>
      </div>
    </div>
  </div>

  <script>
    // Embedded Precomputed Routes
    const ROUTES = """ + routes_json + """;

    // Embedded Full Binh Thanh Road Graph (9,654 nodes, 21,928 edges)
    const BINH_THANH_GRAPH = """ + graph_compact_json + """;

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
    let quickHoldMode = false;
    let quickVoiceTranscript = '';
    let userGPS = { lat: 10.8035, lon: 106.7152, accuracy: 15 };
    let selectedHazardType = 'FLOOD';
    let selectedDepthCm = 30;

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
      initFabInteractions();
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

    function renderModalVehicleList(list, currentQuery = '') {
      const container = document.getElementById('modalVehicleList');
      if (!container) return;
      
      if (list.length === 0) {
        const safeQ = (currentQuery || '').trim();
        if (safeQ) {
          const escQ = safeQ.replace(/"/g, '&quot;').replace(/'/g, "\\'");
          container.innerHTML = `
            <div style="padding:14px; text-align:center; background:#f8fafc; border-radius:10px; border:1px dashed #cbd5e1; margin:6px 0;">
              <div style="font-size:0.84rem; font-weight:600; color:#334155; margin-bottom:4px;">Chưa có xe "${safeQ}" trong danh mục</div>
              <div style="font-size:0.75rem; color:#64748b; margin-bottom:10px;">Nhập loại xe & độ cao chịu ngập (cm) để thêm ngay:</div>
              <div style="display:flex; justify-content:center; align-items:center; gap:8px; margin-bottom:12px; flex-wrap:wrap;">
                <select id="unlistedTierSelect" onchange="const el=document.getElementById('unlistedCmInput'); if(el){const m={SCOOTER_AUTO:20,MOTORBIKE_MANUAL:30,SEDAN:25,SUV:50}; el.value=m[this.value]||20;}" style="padding:5px 8px; font-size:0.8rem; border-radius:6px; border:1px solid #cbd5e1; background:#fff;">
                  <option value="SCOOTER_AUTO">🛵 Tay ga</option>
                  <option value="MOTORBIKE_MANUAL">🏍️ Xe số / Côn</option>
                  <option value="SEDAN">🚗 Sedan</option>
                  <option value="SUV">🚙 SUV / Bán tải</option>
                </select>
                <div style="display:flex; align-items:center; gap:4px;">
                  <input type="number" id="unlistedCmInput" value="20" min="5" max="150" style="width:64px; padding:5px 6px; font-size:0.8rem; border-radius:6px; border:1px solid #cbd5e1; text-align:center;">
                  <span style="font-size:0.78rem; font-weight:600; color:#475569;">cm</span>
                </div>
              </div>
              <button type="button" onclick="addAndSelectUnlistedVehicle('${escQ}')" style="background:#2563eb; color:#fff; border:none; border-radius:8px; padding:7px 16px; font-size:0.8rem; font-weight:700; cursor:pointer;">
                ➕ Thêm xe "${safeQ}" & Lưu
              </button>
            </div>
          `;
        } else {
          container.innerHTML = '<div style="padding:20px; text-align:center; color:#94a3b8; font-size:0.82rem;">Không tìm thấy dòng xe phù hợp.</div>';
        }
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
              <span class="veh-model-name">${v.brand ? (v.brand + ' ' + v.model) : v.model}</span>
            </div>
            <div class="veh-badge-hsafe">Chịu ngập: ${hCm} cm</div>
          </div>
        `;
      }).join('');
    }

    function syncCustomTierDefaultCm(tier) {
      const el = document.getElementById('customVehCmInput');
      if (!el) return;
      const defaults = { SCOOTER_AUTO: 20, MOTORBIKE_MANUAL: 30, SEDAN: 25, SUV: 50 };
      el.value = defaults[tier] || 20;
    }

    async function registerNewCustomVehicle(nameStr, tier, depthCm) {
      const cleanName = (nameStr || '').trim();
      if (!cleanName) {
        showFabToast('⚠️ Vui lòng nhập tên dòng xe!', 2500);
        return;
      }
      const cmVal = Math.max(5, Math.min(150, parseFloat(depthCm) || 20));
      const hSafeM = cmVal / 100.0;

      const newVeh = {
        brand: "Tự nhập",
        model: cleanName,
        tier: tier || 'SCOOTER_AUTO',
        h_safe_m: hSafeM,
        ground_clearance_mm: Math.round(hSafeM * 600),
        air_intake_mm: Math.round(hSafeM * 1000),
        is_custom: true
      };

      VEHICLE_CATALOG.unshift(newVeh);
      selectModalVehicle(0);
      renderModalVehicleList(VEHICLE_CATALOG);
      updateCurrentVehicleDisplay();

      const searchInp = document.getElementById('modalVehicleSearch');
      if (searchInp) searchInp.value = '';
      const customNameInp = document.getElementById('customVehNameInput');
      if (customNameInp) customNameInp.value = '';

      try {
        await fetch(`/api/vehicles?q=${encodeURIComponent(cleanName)}&chosen_tier=${tier}&tier=${tier}&h_safe=${hSafeM}`);
      } catch (err) {
        console.log("Server offline, vehicle saved locally in memory:", err);
      }

      showFabToast(`✅ Đã thêm xe "${cleanName}" (Chịu ngập: ${Math.round(cmVal)} cm)!`, 3500);
    }

    async function addCustomVehicleFromBar() {
      const nameInp = document.getElementById('customVehNameInput');
      const searchInp = document.getElementById('modalVehicleSearch');
      const tierSel = document.getElementById('customVehTierSelect');
      const cmInp = document.getElementById('customVehCmInput');
      const nameVal = (nameInp && nameInp.value.trim()) ? nameInp.value.trim() : (searchInp ? searchInp.value.trim() : '');
      const tierVal = tierSel ? tierSel.value : 'SCOOTER_AUTO';
      const cmVal = cmInp ? cmInp.value : 20;
      await registerNewCustomVehicle(nameVal, tierVal, cmVal);
    }

    async function addAndSelectUnlistedVehicle(query) {
      const tierSelect = document.getElementById('unlistedTierSelect');
      const cmInput = document.getElementById('unlistedCmInput');
      const tier = tierSelect ? tierSelect.value : 'SCOOTER_AUTO';
      const tierHeightsCm = { SCOOTER_AUTO: 20, MOTORBIKE_MANUAL: 30, SEDAN: 25, SUV: 50 };
      const cmVal = cmInput ? parseFloat(cmInput.value) : (tierHeightsCm[tier] || 20);
      await registerNewCustomVehicle(query, tier, cmVal);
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

      renderModalVehicleList(filtered, query);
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
      const iconEl = document.getElementById('currentVehIcon');
      const nameEl = document.getElementById('currentVehName');
      const specEl = document.getElementById('currentVehSpec');
      if (iconEl) iconEl.innerText = icon;
      if (nameEl) nameEl.innerText = `${activeVehicle.brand} ${activeVehicle.model}`;
      if (specEl) specEl.innerText = `(Chịu ngập: ${hCm} cm)`;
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
    let routeCalloutMarkers = [];
    let routingRequest = 0;
    let lastVerifiedFloodCount = 0;
    let routeServerSeen = false;

    function showNoRoute(message) {
      currentRouteList = [];
      const notice = document.getElementById('routingNotice');
      notice.textContent = message;
      notice.hidden = false;
      document.getElementById('etaTime').textContent = 'Không có tuyến';
      document.getElementById('etaDistance').textContent = '';
      document.getElementById('btnSimulateDrive').disabled = true;
    }

    function crossesReport(coords, hazard) {
      // Closest point on each segment, in metres around the report.
      const metres = Math.PI * 6371000 / 180;
      const east = metres * Math.cos(hazard.lat * Math.PI / 180);
      for (let i = 1; i < coords.length; i++) {
        const ax = (coords[i-1][1] - hazard.lon) * east;
        const ay = (coords[i-1][0] - hazard.lat) * metres;
        const dx = (coords[i][1] - coords[i-1][1]) * east;
        const dy = (coords[i][0] - coords[i-1][0]) * metres;
        const len2 = dx*dx + dy*dy;
        const t = len2 ? Math.min(1, Math.max(0, -(ax*dx + ay*dy) / len2)) : 0;
        if (Math.hypot(ax + t*dx, ay + t*dy) <= 80) return true;
      }
      return false;
    }

    function selectActiveRoute(idx) {
      if (!currentRouteList || currentRouteList.length <= idx) return;
      selectedRouteIndex = idx;
      const r = currentRouteList[idx];

      // Update Apple Maps Callout Badges
      document.querySelectorAll('.apple-callout-badge').forEach((el, i) => {
        if (i === idx) {
          el.classList.add('active');
        } else {
          el.classList.remove('active');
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
      if (etaTimeEl) {
        etaTimeEl.innerText = `${r.etaMinutes} phút`;
        etaTimeEl.style.color = r.hasFlood ? '#dc2626' : '#059669';
      }
      if (etaDistEl) {
        etaDistEl.innerText = `• ${r.distKm} km`;
      }

      if (isSimulating) {
        stopDriveSimulation();
      }
    }

    let GRAPH_ADJ = null;
    let GRAPH_MAIN_NODE = null;
    function ensureGraphBuilt() {
      if (GRAPH_ADJ || !BINH_THANH_GRAPH || !BINH_THANH_GRAPH.nodes) return;
      const nCount = BINH_THANH_GRAPH.nodes.length;
      GRAPH_ADJ = Array.from({ length: nCount }, () => []);
      GRAPH_MAIN_NODE = new Uint8Array(nCount);
      const edges = BINH_THANH_GRAPH.edges;
      for (let i = 0; i < edges.length; i++) {
        const e = edges[i];
        GRAPH_ADJ[e[0]].push(e); // [u, v, time_s, len_m, car_ok, has_sig, mid_pts]
        if (e[4] === 1) {
          GRAPH_MAIN_NODE[e[0]] = 1;
          GRAPH_MAIN_NODE[e[1]] = 1;
        }
      }
    }

    function snapToGraphNode(lat, lon) {
      const nodes = BINH_THANH_GRAPH.nodes;
      let bestIdx = 0;
      let bestDist2 = Infinity;
      const cosLat = Math.cos(lat * Math.PI / 180);
      for (let i = 0; i < nodes.length; i++) {
        if (GRAPH_MAIN_NODE && GRAPH_MAIN_NODE[i] === 0) continue;
        const dy = nodes[i][0] - lat;
        const dx = (nodes[i][1] - lon) * cosLat;
        const d2 = dy * dy + dx * dx;
        if (d2 < bestDist2) {
          bestDist2 = d2;
          bestIdx = i;
        }
      }
      return bestIdx;
    }

    function runClientAStar(origLat, origLon, destLat, destLon, hSafeCm, carLike, floodZones, avoidFlood) {
      ensureGraphBuilt();
      if (!GRAPH_ADJ) return null;
      const nodes = BINH_THANH_GRAPH.nodes;
      const N = nodes.length;
      const startIdx = snapToGraphNode(origLat, origLon);
      const goalIdx = snapToGraphNode(destLat, destLon);
      if (startIdx === goalIdx) return null;

      const gScore = new Float64Array(N);
      gScore.fill(Infinity);
      const parent = new Int32Array(N);
      parent.fill(-1);
      const parentEdge = new Array(N);
      const parentHitDepth = new Float64Array(N);
      const closed = new Uint8Array(N);

      const gLat = nodes[goalIdx][0];
      const gLon = nodes[goalIdx][1];
      const heuristic = (idx) => calculateDistanceM(nodes[idx][0], nodes[idx][1], gLat, gLon) / 16.7;

      // Binary Min-Heap of [f, nodeIdx]
      const heap = [];
      const pushHeap = (f, idx) => {
        heap.push([f, idx]);
        let c = heap.length - 1;
        while (c > 0) {
          const p = (c - 1) >> 1;
          if (heap[p][0] <= heap[c][0]) break;
          const tmp = heap[p]; heap[p] = heap[c]; heap[c] = tmp;
          c = p;
        }
      };
      const popHeap = () => {
        const top = heap[0];
        const last = heap.pop();
        if (heap.length > 0) {
          heap[0] = last;
          let i = 0;
          const len = heap.length;
          while (true) {
            let l = 2 * i + 1, r = 2 * i + 2, s = i;
            if (l < len && heap[l][0] < heap[s][0]) s = l;
            if (r < len && heap[r][0] < heap[s][0]) s = r;
            if (s === i) break;
            const tmp = heap[i]; heap[i] = heap[s]; heap[s] = tmp;
            i = s;
          }
        }
        return top;
      };

      gScore[startIdx] = 0;
      pushHeap(heuristic(startIdx), startIdx);

      let found = false;
      while (heap.length > 0) {
        const [, u] = popHeap();
        if (closed[u]) continue;
        if (u === goalIdx) {
          found = true;
          break;
        }
        closed[u] = 1;

        const uLat = nodes[u][0];
        const uLon = nodes[u][1];
        const adj = GRAPH_ADJ[u];
        for (let k = 0; k < adj.length; k++) {
          const e = adj[k];
          const v = e[1];
          if (closed[v]) continue;
          if (carLike && e[4] === 0) continue;

          const vLat = nodes[v][0];
          const vLon = nodes[v][1];
          const mLat = (uLat + vLat) * 0.5;
          const mLon = (uLon + vLon) * 0.5;
          const midPts = e[6];

          let maxDepthCm = 0;
          for (let z = 0; z < floodZones.length; z++) {
            const fz = floodZones[z];
            let hit = (
              calculateDistanceM(uLat, uLon, fz.lat, fz.lon) <= fz.radiusM ||
              calculateDistanceM(vLat, vLon, fz.lat, fz.lon) <= fz.radiusM ||
              calculateDistanceM(mLat, mLon, fz.lat, fz.lon) <= fz.radiusM
            );
            if (!hit && midPts && midPts.length > 0) {
              for (let mp = 0; mp < midPts.length; mp++) {
                if (calculateDistanceM(midPts[mp][0], midPts[mp][1], fz.lat, fz.lon) <= fz.radiusM) {
                  hit = true;
                  break;
                }
              }
            }
            if (hit && fz.depthCm > maxDepthCm) {
              maxDepthCm = fz.depthCm;
            }
          }

          if (avoidFlood && maxDepthCm > hSafeCm) continue;

          let cost = e[2] + (e[5] ? 12.0 : 0.0);
          if (maxDepthCm >= 5) {
            if (maxDepthCm > hSafeCm) {
              cost *= 4.0;
            } else {
              const drag = 1.0 + 2.0 * (maxDepthCm - 5.0) / Math.max(1.0, hSafeCm - 5.0);
              cost = e[2] * drag + (e[5] ? 12.0 : 0.0);
            }
          }

          const tentG = gScore[u] + cost;
          if (tentG < gScore[v]) {
            gScore[v] = tentG;
            parent[v] = u;
            parentEdge[v] = e;
            parentHitDepth[v] = maxDepthCm;
            pushHeap(tentG + heuristic(v), v);
          }
        }
      }

      if (!found) return null;

      const edgeChain = [];
      let totalDistM = 0;
      let maxHitDepthCm = 0;
      let cur = goalIdx;
      while (parent[cur] !== -1) {
        const pe = parentEdge[cur];
        edgeChain.push(pe);
        totalDistM += pe[3];
        if (parentHitDepth[cur] > maxHitDepthCm) maxHitDepthCm = parentHitDepth[cur];
        cur = parent[cur];
      }
      edgeChain.reverse();

      const coords = [nodes[startIdx]];
      for (let i = 0; i < edgeChain.length; i++) {
        const pe = edgeChain[i];
        const midPts = pe[6];
        if (midPts && midPts.length > 0) {
          for (let j = 0; j < midPts.length; j++) {
            coords.push(midPts[j]);
          }
        }
        coords.push(nodes[pe[1]]);
      }
      return {
        coords: coords,
        total_time_s: gScore[goalIdx],
        distance_m: totalDistM,
        max_hit_depth_cm: maxHitDepthCm,
        is_blocked_path: maxHitDepthCm > hSafeCm
      };
    }

    async function executeRouting() {
      const request = ++routingRequest;
      if (isSimulating) stopDriveSimulation();
      currentRouteList = [];
      document.getElementById('btnSimulateDrive').disabled = true;
      const notice = document.getElementById('routingNotice');
      notice.hidden = true;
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
      if (routeCalloutMarkers && routeCalloutMarkers.length > 0) {
        routeCalloutMarkers.forEach(m => map.removeLayer(m));
        routeCalloutMarkers = [];
      }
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
        const query = new URLSearchParams({orig, dest, veh: vehTier, tier: vehTier, custom_h: hSafeM, time: timeVal});
        const resp = await fetch('/api/route?' + query, {cache: 'no-store'});
        if (resp.ok) {
          data = await resp.json();
        }
      } catch (e) {
        console.log('Server API offline, using embedded precomputed routing:', e);
      }

      if (request !== routingRequest) return;
      const locallyConfirmed = reportedHazardLayers.some(h => !h.offline && h.verified && h.type === 'FLOOD'
        && Date.now() - h.when < 7200000);
      if ((!data && routeServerSeen) || (data?.verified_flood_count == null && (lastVerifiedFloodCount || locallyConfirmed))) {
        showNoRoute('Chưa thể kiểm tra tình trạng ngập với máy chủ. Hãy tìm đường lại.');
        return;
      }
      if (data) {
        routeServerSeen = true;
        lastVerifiedFloodCount = data.verified_flood_count || 0;
        if (data.status === 'NO_SAFE_ROUTE' || data.status === 'ROUTING_UNAVAILABLE' || !data.coords?.length) {
          showNoRoute(data.status === 'NO_SAFE_ROUTE'
            ? 'Không tìm được đường phù hợp với ngưỡng ngập của xe này.'
            : 'Chưa xác minh được tuyến đường. Vui lòng thử lại.');
          return;
        }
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
      const carLike = (vehTier === 'SEDAN' || vehTier === 'SUV');
      const activeFloodZones = [];
      if (isFlooded) {
        activeFloodZones.push({ lat: 10.8059, lon: 106.7160, radiusM: 125, depthCm: floodDepthCm });
      }
      reportedHazardLayers.forEach(h => {
        if (h.depthCm > 0) {
          activeFloodZones.push({ lat: h.lat, lon: h.lon, radiusM: 120, depthCm: h.depthCm });
        }
      });

      const useClientAStar = (reportedHazardLayers.length > 0) || (!safeRoute && !directRoute);
      if (useClientAStar && typeof BINH_THANH_GRAPH !== 'undefined') {
        const astarSafe = runClientAStar(pA.lat, pA.lon, pB.lat, pB.lon, hSafeCm, carLike, activeFloodZones, true);
        const astarDirect = runClientAStar(pA.lat, pA.lon, pB.lat, pB.lon, hSafeCm, carLike, activeFloodZones, false);
        if (astarSafe) {
          currentRouteList.push({
            title: (astarDirect && astarDirect.is_blocked_path) ? 'Né ngập (A*)' : 'Tuyến tối ưu (A*)',
            etaMinutes: Math.max(1, Math.round(astarSafe.total_time_s / 60)),
            distKm: (astarSafe.distance_m / 1000).toFixed(1),
            coords: astarSafe.coords,
            hasFlood: false,
            alertHtml: `<b>Định tuyến A* trực tiếp trên đồ thị 21.928 cạnh:</b> Đã né toàn bộ điểm ngập vượt gầm xe (${hSafeCm} cm).`
          });
          if (astarDirect && astarDirect.is_blocked_path && Math.abs(astarSafe.distance_m - astarDirect.distance_m) > 30) {
            currentRouteList.push({
              title: 'Tuyến đi thẳng qua ngập',
              etaMinutes: Math.max(1, Math.round(astarDirect.total_time_s / 60)),
              distKm: (astarDirect.distance_m / 1000).toFixed(1),
              coords: astarDirect.coords,
              hasFlood: true,
              dynamicDepthCm: astarDirect.max_hit_depth_cm,
              alertHtml: `<b>Cảnh báo ngập nước:</b> Tuyến đường đi qua vùng ngập ${astarDirect.max_hit_depth_cm} cm vượt gầm xe (${hSafeCm} cm).`
            });
          }
        } else if (astarDirect) {
          currentRouteList.push({
            title: 'NO_SAFE_ROUTE',
            etaMinutes: Math.max(1, Math.round(astarDirect.total_time_s / 60)),
            distKm: (astarDirect.distance_m / 1000).toFixed(1),
            coords: astarDirect.coords,
            hasFlood: true,
            dynamicDepthCm: astarDirect.max_hit_depth_cm,
            alertHtml: `<b>⛔ NO_SAFE_ROUTE:</b> Mọi ngả đường đều ngập ${astarDirect.max_hit_depth_cm} cm vượt ngưỡng chịu ngập của xe (${hSafeCm} cm).`
          });
        }
      }

      const hasDetour = safeRoute && directRoute && (safeRoute.distance_m !== directRoute.distance_m);

      if (currentRouteList.length === 0 && lastVerifiedFloodCount && data && data.coords && data.coords.length > 0) {
        currentRouteList.push({
          title: 'Tuyến đã kiểm tra các điểm ngập',
          coords: data.coords,
          etaMinutes: data.eta_minutes,
          distKm: (data.distance_m / 1000).toFixed(1),
          hasFlood: false,
        });
        notice.textContent = data.engine === 'astar_offline'
          ? 'Đã tính tuyến theo các điểm ngập đã xác thực.'
          : 'Tuyến dự phòng đã kiểm tra các điểm ngập được báo cáo.';
        if (data.reported_depth_on_route_cm > 0) {
          notice.textContent += ' Tuyến có điểm ngập ' + data.reported_depth_on_route_cm + ' cm trong ngưỡng của xe.';
        }
        notice.hidden = false;
      } else if (currentRouteList.length === 0 && isFlooded && isBlocked && hasDetour) {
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
      } else if (currentRouteList.length === 0 && hasDetour) {
        const dur0 = directRoute.total_time_s || 180;
        const dist0 = directRoute.distance_m || 1700;
        const dur1 = safeRoute.total_time_s || 320;
        const dist1 = safeRoute.distance_m || 2900;

        currentRouteList.push({
          title: 'Tuyến nhanh nhất',
          etaMinutes: Math.max(1, Math.round(dur0 / 60)),
          distKm: (dist0 / 1000).toFixed(1),
          coords: directRoute.coords,
          hasFlood: isBlocked,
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
      } else if (currentRouteList.length === 0) {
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
          showNoRoute('Không có dữ liệu đường cho hành trình này.');
          return;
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

      // Standalone HTML has only stored candidates. Keep only checked geometry.
      const now = Date.now();
      const offlineBlockers = reportedHazardLayers.filter(h => h.offline && h.verified && h.type === 'FLOOD'
        && now - h.when < 7200000 && h.depthCm > Math.min(hSafeCm, 50));
      if (offlineBlockers.length) {
        currentRouteList = currentRouteList.filter(r => !r.hasFlood && !offlineBlockers.some(h => crossesReport(r.coords, h)));
      }
      if (!currentRouteList.length) {
        showNoRoute('Các tuyến lưu sẵn đi qua vùng ngập vượt ngưỡng xe. Không thể bắt đầu dẫn đường.');
        return;
      }
      document.getElementById('btnSimulateDrive').disabled = false;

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

      // Render Apple Maps Style Speech Bubble Callouts anchored directly on the roads
      if (currentRouteList.length > 1) {
        currentRouteList.forEach((r, i) => {
          if (!r.coords || r.coords.length < 2) return;
          // Choose appropriate point on the route
          const targetFraction = (i === 0) ? 0.45 : 0.55;
          const posIdx = Math.floor(r.coords.length * targetFraction);
          const pos = r.coords[posIdx] || r.coords[Math.floor(r.coords.length / 2)];
          
          const tagText = r.hasFlood ? `Ngập ${r.dynamicDepthCm || floodDepthCm}cm` : ((isFlooded && !isBlocked && i === 0) ? 'Nhanh nhất' : 'Né ngập');
          const calloutIcon = L.divIcon({
            className: 'apple-callout-wrapper',
            html: `
              <div class="apple-callout-badge ${i === 0 ? 'active' : ''} ${r.hasFlood ? 'danger' : ''}" id="appleCallout_${i}" onclick="selectActiveRoute(${i})">
                <div class="apple-callout-time">${r.etaMinutes} phút</div>
                <div class="apple-callout-tag">${tagText}</div>
                <div class="apple-callout-arrow"></div>
              </div>
            `,
            iconSize: [0, 0],
            iconAnchor: [0, 0]
          });

          const calloutMarker = L.marker([pos[0], pos[1]], { icon: calloutIcon, zIndexOffset: (i === 0 ? 500 : 400) }).addTo(map);
          calloutMarker.on('click', () => selectActiveRoute(i));
          routeCalloutMarkers.push(calloutMarker);
        });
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
        sub.innerHTML = `Phía trước <b>${Math.round(distM)} mét</b> có điểm <b>${hazardName} (${depthCm} cm)</b>! Thiết bị đang rung & phát giọng nói cảnh báo.`;
        banner.style.display = 'flex';
      }
    }

    function dismissHapticAlert() {
      const banner = document.getElementById('hapticAlertBanner');
      if (banner) banner.style.display = 'none';
    }

    async function toggleDriveSimulation() {
      if (isSimulating) {
        stopDriveSimulation();
        return;
      }
      // Another browser may have confirmed a flood since this route was drawn.
      const priorIndex = selectedRouteIndex;
      const request = routingRequest + 1;
      await executeRouting();
      if (request !== routingRequest || !currentRouteList.length) return;
      if (priorIndex > 0 && currentRouteList[priorIndex]) selectActiveRoute(priorIndex);
      startDriveSimulation();
    }

    function calculateBearingDeg(lat1, lon1, lat2, lon2) {
      const phi1 = lat1 * Math.PI / 180;
      const phi2 = lat2 * Math.PI / 180;
      const dLambda = (lon2 - lon1) * Math.PI / 180;
      const y = Math.sin(dLambda) * Math.cos(phi2);
      const x = Math.cos(phi1) * Math.sin(phi2) - Math.sin(phi1) * Math.cos(phi2) * Math.cos(dLambda);
      const theta = Math.atan2(y, x);
      return ((theta * 180 / Math.PI) + 360) % 360;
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
      if (btn) btn.classList.add('running');
      if (lbl) lbl.innerText = 'Dừng';

      const startCoord = activeR.coords[0];
      const nextCoord = activeR.coords[1] || startCoord;
      const initBearing = calculateBearingDeg(startCoord[0], startCoord[1], nextCoord[0], nextCoord[1]);

      const navPuckIcon = L.divIcon({
        className: 'apple-nav-puck-wrapper',
        html: `<div class="apple-nav-puck" id="appleNavPuck" style="transform: rotate(${initBearing}deg);">
                 <svg viewBox="0 0 24 24"><path d="M12 2L4.5 20.29l.71.71L12 18l6.79 3 .71-.71z"/></svg>
               </div>`,
        iconSize: [34, 34],
        iconAnchor: [17, 17]
      });

      if (simCarMarker) map.removeLayer(simCarMarker);
      simCarMarker = L.marker(startCoord, { icon: navPuckIcon, zIndexOffset: 1000 }).addTo(map);

      const hazardsToMonitor = [
        { id: 'ung_van_khiem_flood', lat: 10.8059, lon: 106.7160, depthCm: 32, name: 'ngập nước' }
      ];

      reportedHazardLayers.forEach((h, idx) => {
        if (!h.verified || Date.now() - h.when >= 7200000) return;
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

        if (simCurrentStep + 1 < totalSteps) {
          const next = activeR.coords[simCurrentStep + 1];
          if (curr[0] !== next[0] || curr[1] !== next[1]) {
            const bearing = calculateBearingDeg(curr[0], curr[1], next[0], next[1]);
            const puckEl = document.getElementById('appleNavPuck');
            if (puckEl) {
              puckEl.style.transform = `rotate(${bearing}deg)`;
            }
          }
        }

        hazardsToMonitor.forEach(h => {
          if (!alertedHazards.has(h.id)) {
            const dist = calculateDistanceM(curr[0], curr[1], h.lat, h.lon);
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
      if (btn) btn.classList.remove('running');
      if (lbl) lbl.innerText = 'Bắt đầu';
    }

    // ==========================================
    // MODULE: HAZARD REPORTING (VOICE + CHIPS + SILENT GPS)
    // ==========================================
    function showFabToast(msg, durationMs = 0) {
      const toast = document.getElementById('fabHoldToast');
      if (!toast) return;
      toast.innerText = msg;
      toast.style.display = 'block';
      if (durationMs > 0) {
        setTimeout(() => {
          if (toast.innerText === msg) toast.style.display = 'none';
        }, durationMs);
      }
    }

    function hideFabToast() {
      const toast = document.getElementById('fabHoldToast');
      if (toast) toast.style.display = 'none';
    }

    function initFabInteractions() {
      const fab = document.getElementById('fabReportBtn');
      if (!fab) return;

      let clickTimer = null;

      fab.addEventListener('click', (e) => {
        if (quickHoldMode && isRecordingVoice && speechRecognition) {
          if (clickTimer) {
            clearTimeout(clickTimer);
            clickTimer = null;
          }
          speechRecognition.stop();
          return;
        }

        if (clickTimer) {
          clearTimeout(clickTimer);
          clickTimer = null;
          if (navigator.vibrate) navigator.vibrate(50);
          startQuickVoiceRecording();
        } else {
          clickTimer = setTimeout(() => {
            clickTimer = null;
            openHazardModal();
          }, 250);
        }
      });
    }

    function startQuickVoiceRecording() {
      const fab = document.getElementById('fabReportBtn');
      if (!speechRecognition) {
        showFabToast('Trình duyệt không hỗ trợ ghi âm trực tiếp, đang mở bảng báo cáo...', 2000);
        openHazardModal();
        return;
      }

      quickHoldMode = true;
      quickVoiceTranscript = '';
      if (fab) fab.classList.add('listening-quick');
      showFabToast('🔴 Đang nghe... Hãy nói sự cố!');

      try {
        if (isRecordingVoice) {
          speechRecognition.stop();
        }
        speechRecognition.start();
      } catch (e) {
        console.log('Quick voice start error:', e);
        quickHoldMode = false;
        if (fab) fab.classList.remove('listening-quick');
        hideFabToast();
        openHazardModal();
      }
    }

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
          if (quickHoldMode) {
            quickVoiceTranscript = text;
            showFabToast(`🔴 Đang nghe: "${text}"`);
          } else {
            document.getElementById('hazardReportInput').value = text;
          }
        };

        speechRecognition.onerror = function(event) {
          isRecordingVoice = false;
          updateMicUI(false);
          const fab = document.getElementById('fabReportBtn');
          if (fab) fab.classList.remove('listening-quick');
          if (quickHoldMode) {
            quickHoldMode = false;
            showFabToast('Không nghe rõ, vui lòng thử lại hoặc 1 chạm để nhập.', 2500);
          }
        };

        speechRecognition.onend = function() {
          isRecordingVoice = false;
          updateMicUI(false);
          const fab = document.getElementById('fabReportBtn');
          if (fab) fab.classList.remove('listening-quick');

          if (quickHoldMode) {
            const spoken = quickVoiceTranscript.trim();
            quickHoldMode = false;
            if (spoken) {
              document.getElementById('hazardReportInput').value = spoken;
              submitHazardReport(true);
            } else {
              showFabToast('Chưa ghi nhận giọng nói. Hãy nhấp đúp nút mic và nói sự cố!', 2500);
            }
          }
        };
      }
    }

    function toggleVoiceSpeech() {
      if (!speechRecognition) {
        return;
      }
      quickHoldMode = false;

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
      if (btn) {
        if (listening) {
          btn.classList.add('listening');
        } else {
          btn.classList.remove('listening');
        }
      }
    }

    function refreshGPS() {
      if (navigator.geolocation) {
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            userGPS.lat = pos.coords.latitude;
            userGPS.lon = pos.coords.longitude;
            userGPS.accuracy = Math.round(pos.coords.accuracy);
            userGPS.isReal = true;
          },
          (err) => {
            if (!userGPS.isReal) {
              userGPS.lat = 10.8035;
              userGPS.lon = 106.7152;
            }
          },
          { timeout: 7000, enableHighAccuracy: true }
        );
      }
    }

    function selectHazardTypeChip(type, el) {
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

    function selectDepthChip(depthCm, el) {
      selectedDepthCm = depthCm;
      document.querySelectorAll('#depthChips .chip').forEach(c => c.classList.remove('active'));
      el.classList.add('active');

      updateReportInputFromChips();
    }

    function updateReportInputFromChips() {
      const inp = document.getElementById('hazardReportInput');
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

    async function submitHazardReport(silentQuickMode = false) {
      const text = document.getElementById('hazardReportInput').value || 'Đoạn D2 trước cổng HUTECH ngập nửa bánh xe';
      const btn = document.getElementById('btnSubmitReport');
      if (!silentQuickMode && btn) {
        btn.innerText = 'Đang gửi...';
        btn.disabled = true;
      }

      let responseData = null;
      try {
        const resp = await fetch('/api/parse_hazard', {
          method: 'POST', body: new URLSearchParams({text, lat: userGPS.lat, lon: userGPS.lon}),
        });
        if (resp.ok) {
          responseData = await resp.json();
        }
      } catch (e) {
        console.log('Server offline, using client-side fallback extractor:', e);
      }

      // Spam / unrecognised report: do not pin anything on the map
      const rejectIgnored = () => {
        if (!silentQuickMode && btn) {
          btn.innerText = 'Gửi báo cáo';
          btn.disabled = false;
        }
        if (silentQuickMode) {
          showFabToast('⚠️ Chưa nhận diện được địa điểm hoặc sự cố. Hãy nói rõ tên đường.', 3500);
        } else {
          const rc = document.getElementById('aiConsensusResult');
          const rs = document.getElementById('aiParsedSummary');
          const rp = document.getElementById('p7DetailText');
          if (rc && rs && rp) {
            rc.style.display = 'block';
            rs.innerHTML = '⚠️ Chưa nhận diện được địa điểm hoặc sự cố cụ thể.';
            rp.innerHTML = 'Vui lòng nêu tên đường (VD: "Ung Văn Khiêm ngập 30cm").';
          }
        }
      };
      if (responseData && responseData.ignored) {
        rejectIgnored();
        return;
      }

      // Offline deterministic fallback matching Phúc's parser & Duy's consensus
      const offline = !responseData;
      if (offline) {
        const lower = text.toLowerCase();
        let street = "Khu vực người dùng báo cáo";
        let lat = userGPS.lat || 10.8035;
        let lon = userGPS.lon || 106.7152;
        let hazard_type = selectedHazardType;
        let depth_cm = selectedDepthCm;

        // 1. Street Detection
        if (lower.includes("chỗ tôi") || lower.includes("chỗ này") || lower.includes("ở đây") || lower.includes("vị trí hiện tại") || lower.includes("ngay đây") || lower.includes("chỗ mình")) {
          street = "Vị trí hiện tại của bạn";
          lat = userGPS.lat;
          lon = userGPS.lon;
        } else if (lower.includes("ung văn khiêm")) {
          street = "Ung Văn Khiêm";
          lat = 10.8062; lon = 106.7165;
        } else if (lower.includes("hàng xanh")) {
          street = "Ngã tư Hàng Xanh";
          lat = 10.8016; lon = 106.7115;
        } else if (lower.includes("điện biên phủ")) {
          street = "Điện Biên Phủ";
          lat = 10.7985; lon = 106.7185;
        } else if (lower.includes("bà chiểu") || lower.includes("bạch đằng")) {
          street = "Bạch Đằng (Bà Chiểu)";
          lat = 10.8012; lon = 106.6995;
        } else if (lower.includes("bình triệu") || lower.includes("cầu bình triệu")) {
          street = "Cầu Bình Triệu";
          lat = 10.8174; lon = 106.7126;
        } else if (lower.includes("miền đông") || lower.includes("bến xe")) {
          street = "Bến xe Miền Đông";
          lat = 10.8139; lon = 106.7116;
        } else if (lower.includes("d5") || lower.includes("đường d5")) {
          street = "Đường D5";
          lat = 10.8078; lon = 106.7145;
        } else if (lower.includes("hutech") || lower.includes("d2") || lower.includes("nguyễn gia trí") || lower.includes("gia trí")) {
          street = "Nguyễn Gia Trí (D2)";
          lat = 10.8035; lon = 106.7152;
        } else if (lower.includes("ftu") || lower.includes("ngoại thương")) {
          street = "ĐH Ngoại Thương";
          lat = 10.8048; lon = 106.7176;
        } else if (lower.includes("đinh bộ lĩnh")) {
          street = "Đinh Bộ Lĩnh";
          lat = 10.8085; lon = 106.7105;
        } else if (lower.includes("thanh đa") || lower.includes("bình quới")) {
          street = "Bán đảo Thanh Đa";
          lat = 10.8250; lon = 106.7250;
        } else if (lower.includes("xô viết nghệ tĩnh")) {
          street = "Xô Viết Nghệ Tĩnh";
          lat = 10.8020; lon = 106.7130;
        }

        // 2. Hazard Type Detection
        if (lower.includes("ổ gà") || lower.includes("hố")) {
          hazard_type = "POTHOLE";
          depth_cm = 0;
        } else if (lower.includes("lô cốt") || lower.includes("rào") || lower.includes("thi công")) {
          hazard_type = "ROADBLOCK";
          depth_cm = 0;
        } else if (lower.includes("kẹt xe") || lower.includes("ùn tắc") || lower.includes("tắc đường") || lower.includes("kẹt")) {
          hazard_type = "CONGESTION";
          depth_cm = 0;
        } else if (lower.includes("ngập") || lower.includes("lụt") || lower.includes("lũ") || lower.includes("nước") || lower.includes("triều")) {
          hazard_type = "FLOOD";
        }

        // 3. Depth Detection
        const numMatch = lower.match(/(\\d+(?:\\.\\d+)?)\\s*(cm|phân|centimet|mét|m)(?![a-zà-ỹ])/);
        const ngapNumMatch = lower.match(/(?:ngập|sâu)\\s*(\\d+(?:\\.\\d+)?)/);
        if (numMatch && numMatch[1]) {
          const val = parseFloat(numMatch[1]);
          const unit = numMatch[2] || '';
          if (unit === 'm' || unit === 'mét') {
            depth_cm = val <= 2.0 ? Math.round(val * 100) : Math.round(val);
          } else {
            depth_cm = Math.round(val);
          }
        } else if (ngapNumMatch && ngapNumMatch[1]) {
          const val = parseFloat(ngapNumMatch[1]);
          depth_cm = (val <= 2.0 && val > 0) ? Math.round(val * 100) : Math.round(val);
        } else if (lower.includes("mắt cá")) {
          depth_cm = 10;
        } else if (lower.includes("nửa bánh")) {
          depth_cm = 30;
        } else if (lower.includes("lút bô")) {
          depth_cm = 35;
        } else if (lower.includes("lút yên")) {
          depth_cm = 50;
        } else if (lower.includes("ngập sâu")) {
          depth_cm = 40;
        }

        const hasHazardKeyword = /ngập|lụt|lũ|nước|triều|ổ gà|hố|lô cốt|rào|thi công|kẹt|ùn tắc|tắc đường|tai nạn|va chạm/.test(lower);
        if (street === "Khu vực người dùng báo cáo" && !hasHazardKeyword) {
          rejectIgnored();
          return;
        }

        const matches = reportedHazardLayers.filter(h => h.offline && h.type === hazard_type
          && Date.now() - h.when <= 300000 && calculateDistanceM(lat, lon, h.lat, h.lon) <= 50);
        const isVerified = matches.length > 0 || lower.includes("chính quyền") || lower.includes("công an");
        if (isVerified && hazard_type === 'FLOOD') {
          for (const h of matches) depth_cm = Math.max(depth_cm, h.depthCm);
        }
        const prob = isVerified ? 0.99 : 0.85;

        responseData = {
          text: text,
          parsed: {
            street: street,
            hazard_type: hazard_type,
            depth_cm: depth_cm,
            severity: depth_cm >= 30 ? "HIGH" : "MEDIUM",
            confidence: 0.95
          },
          lat: lat,
          lon: lon,
          verified: isVerified,
          consensus_probability: prob,
          pending_count: isVerified ? 0 : 1,
          verified_count: isVerified ? 1 : 0
        };
      }

      if (btn) {
        btn.innerText = 'Gửi báo cáo';
        btn.disabled = false;
      }

      // Concise Feedback
      const summaryLabel = `${responseData.parsed.street} • ${responseData.parsed.hazard_type === 'FLOOD' ? 'Ngập ' + responseData.parsed.depth_cm + 'cm' : responseData.parsed.hazard_type}`;
      if (silentQuickMode) {
        showFabToast(`✅ Đã ghi nhận: ${summaryLabel}`, 3500);
      } else {
        const resultCard = document.getElementById('aiConsensusResult');
        const aiSummary = document.getElementById('aiParsedSummary');
        const p7Detail = document.getElementById('p7DetailText');
        if (resultCard && aiSummary && p7Detail) {
          resultCard.style.display = 'block';
          aiSummary.innerHTML = `Đã ghi nhận: <b>${responseData.parsed.street}</b> • ${responseData.parsed.hazard_type === 'FLOOD' ? 'Ngập ' + responseData.parsed.depth_cm + 'cm' : responseData.parsed.hazard_type}`;

          if (responseData.verified) {
            p7Detail.innerHTML = `✅ Đã xác thực đồng thuận (${(responseData.consensus_probability * 100).toFixed(0)}%) • Đã ghim cảnh báo lên bản đồ!`;
          } else {
            p7Detail.innerHTML = `⏳ Đang chờ thêm tin báo xác thực đồng thuận tại khu vực này.`;
          }
        }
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

      const dynId = `dyn_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
      const hIcon = L.divIcon({
        className: 'new-hazard-pin',
        html: `<div style="background:#dc2626; color:#fff; padding:4px 9px; border-radius:12px; font-size:11px; font-weight:700; box-shadow:0 3px 8px rgba(0,0,0,0.3); white-space:nowrap; cursor:pointer;" title="Ẩn ghim này trên bản đồ">⚠️ ${responseData.parsed.hazard_type === 'FLOOD' ? 'Ngập ' + responseData.parsed.depth_cm + 'cm' : responseData.parsed.hazard_type} ✕</div>`,
        iconAnchor: [45, 12]
      });
      const hMarker = L.marker([hLat, hLon], { icon: hIcon }).addTo(map);

      const dynEntry = {
        id: dynId,
        type: responseData.parsed.hazard_type,
        verified: responseData.verified,
        when: Date.now(),
        offline,
        lat: hLat,
        lon: hLon,
        depthCm: responseData.parsed.depth_cm,
        name: responseData.parsed.hazard_type === 'FLOOD' ? 'ngập nước' : 'sự cố đường'
      };
      reportedHazardLayers.push(dynEntry);

      const removeDynHazard = () => {
        map.removeLayer(hCircle);
        map.removeLayer(hMarker);
        reportedHazardLayers = reportedHazardLayers.filter(item => item.id !== dynId);
        executeRouting();
      };
      hMarker.on('click', removeDynHazard);
      hCircle.on('click', removeDynHazard);

      executeRouting();
      map.panTo([hLat, hLon]);

      if (!silentQuickMode) {
        setTimeout(() => {
          closeHazardModal();
        }, 1400);
      }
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
    ROOT.parent / "smartroute_demo.html",
    ROOT.parent / "CS252-25125024" / "25125024_W04" / "src" / "smartroute_demo.html",
]

if "--repo-only" in sys.argv:
    targets = [ROOT / "smartroute_demo.html"]

for t in targets:
    if t.parent.exists():
        t.write_text(html, encoding="utf-8")
        print(f"Written: {t}")

for t in targets:
    if t.exists():
        content = t.read_text(encoding="utf-8")
        assert chr(65533) not in content, f"Error in {t}"

print("All targets successfully generated and verified with 0 corruption!")
