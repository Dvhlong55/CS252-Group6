import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from smartroute.crowd_consensus.dataset import VEHICLE_CATALOG

catalog_json = json.dumps(VEHICLE_CATALOG, ensure_ascii=False)
browser_router = (ROOT / "src/smartroute/routing/browser.js").read_text(encoding="utf-8")
graph_compact_json = (ROOT / "data" / "graph_compact.json").read_text(encoding="utf-8")
leaflet = ROOT / "assets/leaflet-1.9.4"

html = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>SmartRoute - Điều Hướng & Cảnh Báo Ngập Đô Thị</title>
  <!-- Leaflet CSS & JS -->
  <style>""" + (leaflet / "leaflet.css").read_text(encoding="utf-8") + """</style>
  <script>""" + (leaflet / "leaflet.js").read_text(encoding="utf-8") + """</script>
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
      padding: 11px 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      border-bottom: 1px solid #f1f5f9;
    }
    .ios-icon {
      width: 18px;
      height: 18px;
      display: inline-block;
      vertical-align: middle;
      flex-shrink: 0;
    }
    .header-actions {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-shrink: 0;
    }
    .user-avatar-btn {
      width: 34px;
      height: 34px;
      border-radius: 10px;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      color: #334155;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .user-avatar-btn:hover {
      background: #f1f5f9;
      color: #0f172a;
      border-color: #cbd5e1;
      transform: translateY(-1px);
    }
    .demo-control-pill {
      position: fixed;
      bottom: 84px;
      left: 16px;
      z-index: 2100;
      display: flex;
      align-items: center;
      transition: all 0.3s;
    }
    .demo-control-pill button {
      width: 40px;
      height: 40px;
      background: #ff9500;
      color: #ffffff;
      border: 2px solid #ffffff;
      border-radius: 50%;
      padding: 0;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      box-shadow: 0 4px 14px rgba(255, 149, 0, 0.38);
      transition: all 0.2s;
    }
    .demo-control-pill button:hover {
      background: #e68600;
      transform: scale(1.06);
    }
    @keyframes aiFieldPulse {
      0% { background: #eef2ff; border-color: #6366f1; }
      50% { background: #e0e7ff; border-color: #4f46e5; }
      100% { background: #ffffff; border-color: #cbd5e1; }
    }
    .input-ai-filled {
      animation: aiFieldPulse 1.4s ease-out;
    }
    .lang-toggle-btn {
      height: 30px;
      padding: 0 9px;
      border-radius: 999px;
      background: #f1f5f9;
      border: 1px solid #cbd5e1;
      color: #0f172a;
      font-size: 0.74rem;
      font-weight: 700;
      display: inline-flex;
      align-items: center;
      gap: 4px;
      cursor: pointer;
      transition: all 0.2s;
      letter-spacing: 0.02em;
    }
    .lang-toggle-btn:hover {
      background: #e2e8f0;
      border-color: #94a3b8;
    }
    .lang-toggle-btn.en-active {
      background: #eff6ff;
      border-color: #93c5fd;
      color: #1d4ed8;
    }
    .btn-toggle-panel {
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      width: 34px;
      height: 34px;
      border-radius: 10px;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      color: #334155;
      flex-shrink: 0;
      transition: all 0.2s;
    }
    .btn-toggle-panel:hover {
      background: #f1f5f9;
      color: #0f172a;
      border-color: #cbd5e1;
    }

    /* Collapsed State of Search Panel */
    .search-panel.collapsed {
      width: min(360px, calc(100vw - 20px));
      border-radius: 14px;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.08);
    }
    .search-panel.collapsed .panel-header {
      border-bottom: none;
    }
    .search-panel.collapsed .collapsible-body {
      display: none;
    }
    .search-panel.collapsed .collapsed-summary {
      display: block;
    }
    .collapsed-summary {
      display: none;
      font-size: 0.85rem;
      font-weight: 600;
      color: #1e293b;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      flex: 1;
      min-width: 0;
    }

    /* iOS Segmented Priority Control (Safe / Normal / Fast) */
    .priority-segment {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 3px;
      background: #f1f5f9;
      border-radius: 10px;
      padding: 3px;
      margin-top: 2px;
    }
    .priority-seg-btn {
      border: none;
      background: transparent;
      color: #475569;
      font-size: 0.77rem;
      font-weight: 600;
      padding: 6px 4px;
      border-radius: 8px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 5px;
      transition: all 0.16s ease;
      white-space: nowrap;
    }
    .priority-seg-btn.active {
      background: #ffffff;
      color: #0f172a;
      box-shadow: 0 1px 3px rgba(15, 23, 42, 0.12);
    }
    .seg-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      flex-shrink: 0;
    }
    .seg-dot.safe { background: #34c759; }
    .seg-dot.balanced { background: #007aff; }
    .seg-dot.urgent { background: #ff3b30; }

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
      gap: 6px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .eta-time {
      font-size: 1.08rem;
      font-weight: 700;
      color: #34c759;
      white-space: nowrap;
    }
    .eta-distance {
      font-size: 0.82rem;
      color: #64748b;
      font-weight: 500;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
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
    .btn-start-navigation:disabled { opacity: 0.4; cursor: not-allowed; }
    .btn-start-navigation {
      width: 40px;
      height: 40px;
      background: #34c759;
      color: #ffffff;
      border: none;
      border-radius: 12px;
      padding: 0;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
      box-shadow: 0 4px 12px rgba(52, 199, 89, 0.3);
    }
    .btn-start-navigation:hover:not(:disabled) {
      background: #28b14b;
      box-shadow: 0 6px 16px rgba(52, 199, 89, 0.4);
    }
    .btn-start-navigation.running {
      background: #ff3b30;
      box-shadow: 0 4px 14px rgba(255, 59, 48, 0.35);
    }

    /* Floating Action Rail - Vertical Stack on Right Edge */
    .floating-action-rail {
      position: fixed;
      bottom: 24px;
      right: 18px;
      z-index: 1000;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 10px;
    }
    .fab-circle-btn {
      width: 48px;
      height: 48px;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      user-select: none;
      -webkit-user-select: none;
      touch-action: manipulation;
      transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
      position: relative;
    }
    .fab-circle-btn:hover {
      transform: translateY(-2px) scale(1.06);
    }
    .fab-info-btn {
      background: #ffffff;
      color: #334155;
      border: 1.5px solid #cbd5e1;
      box-shadow: 0 4px 16px rgba(15, 23, 42, 0.12);
    }
    .fab-info-btn:hover {
      background: #f8fafc;
      border-color: #94a3b8;
    }
    .fab-badge {
      position: absolute;
      top: -3px;
      right: -3px;
      background: #ef4444;
      color: #ffffff;
      font-size: 10px;
      font-weight: 700;
      border-radius: 999px;
      min-width: 17px;
      height: 17px;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 0 3px;
      border: 2px solid #ffffff;
    }
    .fab-ai-btn {
      background: linear-gradient(135deg, #6366f1 0%, #4f46e5 100%);
      color: #ffffff;
      border: 2px solid #ffffff;
      box-shadow: 0 6px 20px rgba(79, 70, 229, 0.38);
    }
    .fab-ai-btn:hover {
      box-shadow: 0 8px 24px rgba(79, 70, 229, 0.5);
    }
    .fab-voice-btn {
      width: 52px;
      height: 52px;
      background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
      color: #ffffff;
      border: 2.5px solid #ffffff;
      box-shadow: 0 6px 22px rgba(220, 38, 38, 0.38);
    }
    .fab-voice-btn:hover {
      transform: translateY(-2px) scale(1.06);
      box-shadow: 0 10px 26px rgba(220, 38, 38, 0.48);
    }
    .fab-voice-btn.holding {
      transform: scale(1.12);
      box-shadow: 0 0 0 8px rgba(239, 68, 68, 0.35), 0 8px 24px rgba(220, 38, 38, 0.5);
    }
    .fab-voice-btn.listening-quick {
      background: #991b1b;
      animation: micPulse 1.2s infinite;
    }
    @keyframes micPulse {
      0% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.7); }
      70% { box-shadow: 0 0 0 16px rgba(239, 68, 68, 0); }
      100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }
    }
    .fab-hold-toast {
      position: fixed;
      bottom: 82px;
      right: 76px;
      z-index: 1001;
      background: rgba(15, 23, 42, 0.92);
      color: #ffffff;
      padding: 8px 14px;
      border-radius: 12px;
      font-size: 0.8rem;
      font-weight: 600;
      box-shadow: 0 8px 20px rgba(0, 0, 0, 0.25);
      display: none;
      max-width: 290px;
      backdrop-filter: blur(8px);
    }
    .ai-flyout-card {
      position: fixed;
      bottom: 82px;
      right: 76px;
      width: 320px;
      max-width: calc(100vw - 32px);
      background: rgba(255, 255, 255, 0.98);
      backdrop-filter: blur(16px);
      border: 1px solid #c7d2fe;
      border-radius: 14px;
      box-shadow: 0 12px 32px rgba(15, 23, 42, 0.16);
      z-index: 1100;
      padding: 12px;
      animation: flyoutSlide 0.22s cubic-bezier(0.16, 1, 0.3, 1);
    }
    @keyframes flyoutSlide {
      from { opacity: 0; transform: translateY(8px) scale(0.96); }
      to { opacity: 1; transform: translateY(0) scale(1); }
    }
    .ai-flyout-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 8px;
    }
    .ai-chip-example {
      font-size: 0.68rem;
      background: #f1f5f9;
      color: #475569;
      border: 1px solid #e2e8f0;
      border-radius: 6px;
      padding: 3px 7px;
      cursor: pointer;
      transition: all 0.15s;
    }
    .ai-chip-example:hover {
      background: #e0e7ff;
      color: #3730a3;
      border-color: #c7d2fe;
    }
    .info-hub-tabs {
      display: flex;
      background: #f1f5f9;
      border-radius: 10px;
      padding: 3px;
      gap: 3px;
      margin-bottom: 12px;
      border: 1px solid #e2e8f0;
    }
    .info-hub-tab-btn {
      flex: 1;
      border: none;
      background: transparent;
      padding: 6px 4px;
      border-radius: 7px;
      font-size: 0.74rem;
      font-weight: 600;
      color: #64748b;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 5px;
      transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .info-hub-tab-btn.active {
      background: #ffffff;
      color: #0f172a;
      font-weight: 700;
      box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08);
    }
    .info-hub-tab-btn:hover:not(.active) {
      color: #1e293b;
    }

    /* Compact Header Weather Pill & 7-Day 3h Forecast UI */
    .weather-header-pill {
      height: 34px;
      padding: 0 9px;
      border-radius: 10px;
      background: #f0f9ff;
      border: 1px solid #bae6fd;
      color: #0369a1;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 4px;
      font-size: 0.78rem;
      font-weight: 700;
      cursor: pointer;
      white-space: nowrap;
      transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .weather-header-pill:hover {
      background: #e0f2fe;
      border-color: #7dd3fc;
      color: #0c4a6e;
      transform: translateY(-1px);
    }
    .weather-header-pill svg {
      width: 16px;
      height: 16px;
      flex-shrink: 0;
    }
    #infoHubCard {
      transition: max-width 0.22s ease;
    }
    #infoHubCard.weather-wide {
      max-width: 540px !important;
      width: min(540px, calc(100vw - 24px)) !important;
    }
    .wx-hero {
      border-radius: 14px;
      padding: 13px 14px;
      color: #ffffff;
      background: linear-gradient(135deg, #0284c7 0%, #2563eb 62%, #1d4ed8 100%);
      box-shadow: 0 8px 20px -6px rgba(37, 99, 235, 0.42);
      margin-bottom: 10px;
    }
    .wx-hero.wx-night {
      background: linear-gradient(135deg, #0f172a 0%, #1e293b 55%, #1e3a8a 100%);
      box-shadow: 0 8px 20px -6px rgba(15, 23, 42, 0.45);
    }
    .wx-hero.wx-rain {
      background: linear-gradient(135deg, #334155 0%, #1d4ed8 65%, #1e40af 100%);
      box-shadow: 0 8px 20px -6px rgba(30, 64, 175, 0.42);
    }
    .wx-hero-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-size: 0.72rem;
      opacity: 0.94;
      margin-bottom: 6px;
    }
    .wx-fresh-pill {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 2px 7px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.18);
      font-size: 0.67rem;
      font-weight: 600;
    }
    .wx-hero-main {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }
    .wx-hero-temp {
      font-size: 2rem;
      font-weight: 800;
      line-height: 1.05;
      letter-spacing: -0.03em;
    }
    .wx-hero-desc {
      font-size: 0.82rem;
      font-weight: 600;
      margin-top: 2px;
    }
    .wx-hero-sub {
      font-size: 0.71rem;
      opacity: 0.88;
      margin-top: 2px;
    }
    .wx-hero-stats {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 9px;
      padding-top: 8px;
      border-top: 1px solid rgba(255, 255, 255, 0.2);
      font-size: 0.71rem;
    }
    .wx-hero-stat {
      background: rgba(255, 255, 255, 0.15);
      border-radius: 8px;
      padding: 3px 8px;
      font-weight: 600;
    }
    .wx-day-strip {
      display: flex;
      gap: 6px;
      overflow-x: auto;
      padding-bottom: 4px;
      margin-bottom: 10px;
      scrollbar-width: thin;
    }
    .wx-day-card {
      flex: 1 0 66px;
      border: 1px solid #e2e8f0;
      background: #f8fafc;
      border-radius: 11px;
      padding: 7px 5px;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 3px;
      text-align: center;
      transition: all 0.18s ease;
      position: relative;
    }
    .wx-day-card:hover {
      background: #f1f5f9;
      border-color: #cbd5e1;
    }
    .wx-day-card.active {
      background: #eff6ff;
      border-color: #007aff;
      box-shadow: 0 3px 10px rgba(0, 122, 255, 0.16);
    }
    .wx-day-wd {
      font-size: 0.71rem;
      font-weight: 700;
      color: #0f172a;
      line-height: 1.15;
    }
    .wx-day-dt {
      font-size: 0.65rem;
      color: #64748b;
    }
    .wx-day-temps {
      font-size: 0.72rem;
      font-weight: 700;
      color: #0f172a;
    }
    .wx-day-temps span {
      color: #64748b;
      font-weight: 500;
    }
    .wx-day-rain {
      font-size: 0.64rem;
      font-weight: 700;
      color: #0284c7;
      min-height: 13px;
    }
    .wx-risk-dot {
      position: absolute;
      top: 5px;
      right: 5px;
      width: 6px;
      height: 6px;
      border-radius: 50%;
    }
    .wx-risk-dot.high { background: #ef4444; }
    .wx-risk-dot.moderate { background: #f59e0b; }
    .wx-chart-card {
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 12px;
      padding: 9px 10px 6px;
      margin-bottom: 10px;
    }
    .wx-chart-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      flex-wrap: wrap;
      margin-bottom: 5px;
    }
    .wx-chart-title {
      font-size: 0.77rem;
      font-weight: 700;
      color: #0f172a;
    }
    .wx-chart-sub {
      font-size: 0.69rem;
      color: #64748b;
      font-weight: 500;
    }
    .wx-risk-badge {
      font-size: 0.65rem;
      font-weight: 700;
      padding: 2px 7px;
      border-radius: 999px;
      white-space: nowrap;
    }
    .wx-risk-badge.low { background: #dcfce7; color: #15803d; }
    .wx-risk-badge.moderate { background: #fef3c7; color: #b45309; }
    .wx-risk-badge.high { background: #fee2e2; color: #b91c1c; }
    .wx-slot-list {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .wx-slot-card {
      display: grid;
      grid-template-columns: 74px 28px minmax(0, 1fr) auto;
      align-items: center;
      gap: 8px;
      padding: 8px 10px;
      border-radius: 11px;
      background: #ffffff;
      border: 1px solid #e2e8f0;
      cursor: pointer;
      transition: all 0.16s ease;
    }
    .wx-slot-card:hover {
      border-color: #93c5fd;
      background: #f8fafc;
    }
    .wx-slot-card.current {
      border-color: #007aff;
      background: #eff6ff;
    }
    .wx-slot-time {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .wx-slot-time strong {
      font-size: 0.8rem;
      color: #0f172a;
      line-height: 1.1;
    }
    .wx-slot-time small {
      font-size: 0.66rem;
      color: #64748b;
    }
    .wx-now-tag {
      display: inline-block;
      font-size: 0.6rem;
      font-weight: 700;
      color: #007aff;
      background: #dbeafe;
      padding: 1px 5px;
      border-radius: 4px;
      width: fit-content;
    }
    .wx-slot-mid {
      min-width: 0;
    }
    .wx-slot-label {
      font-size: 0.77rem;
      font-weight: 700;
      color: #1e293b;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .wx-slot-meta {
      font-size: 0.67rem;
      color: #64748b;
      margin-top: 2px;
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .wx-slot-right {
      display: flex;
      flex-direction: column;
      align-items: flex-end;
      gap: 2px;
      text-align: right;
    }
    .wx-slot-temp {
      font-size: 0.88rem;
      font-weight: 800;
      color: #0f172a;
    }
    .wx-slot-rain {
      font-size: 0.69rem;
      font-weight: 700;
      color: #64748b;
    }
    .wx-slot-rain.wet {
      color: #0284c7;
    }
    .wx-slot-tide {
      font-size: 0.67rem;
      font-weight: 700;
      color: #475569;
    }
    .wx-slot-tide.warn { color: #b45309; }
    .wx-slot-tide.danger { color: #dc2626; }
    .wx-stale-banner {
      background: #fffbeb;
      border: 1px solid #fde68a;
      color: #92400e;
      border-radius: 9px;
      padding: 7px 10px;
      font-size: 0.72rem;
      margin-bottom: 8px;
    }
    @media (max-width: 520px) {
      .info-hub-tab-btn {
        font-size: 0.69rem;
        gap: 3px;
        padding: 6px 2px;
      }
      .wx-slot-card {
        grid-template-columns: 64px 24px minmax(0, 1fr) auto;
        gap: 6px;
        padding: 7px 8px;
      }
      .wx-hero-temp {
        font-size: 1.7rem;
      }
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

    /* Cross-platform iOS Safari visual flash fallback */
    .ios-visual-flash-overlay {
      position: fixed;
      inset: 0;
      pointer-events: none;
      z-index: 2450;
      opacity: 0;
      border: 8px solid transparent;
      box-sizing: border-box;
    }
    .ios-visual-flash-overlay.flash-critical {
      animation: iosFlashCritical 0.5s ease-in-out 5;
    }
    .ios-visual-flash-overlay.flash-warning {
      animation: iosFlashWarning 0.5s ease-in-out 4;
    }
    @keyframes iosFlashCritical {
      0%, 100% { opacity: 0; border-color: rgba(220, 38, 38, 0); box-shadow: inset 0 0 0 rgba(220, 38, 38, 0); }
      50% { opacity: 1; border-color: rgba(220, 38, 38, 0.95); box-shadow: inset 0 0 48px rgba(220, 38, 38, 0.55); }
    }
    @keyframes iosFlashWarning {
      0%, 100% { opacity: 0; border-color: rgba(245, 158, 11, 0); box-shadow: inset 0 0 0 rgba(245, 158, 11, 0); }
      50% { opacity: 1; border-color: rgba(245, 158, 11, 0.92); box-shadow: inset 0 0 36px rgba(245, 158, 11, 0.45); }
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
      display: inline-flex;
      align-items: center;
      gap: 5px;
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
        width: 38px;
        height: 38px;
        padding: 0;
      }
      .floating-action-rail {
        bottom: 14px;
        right: 12px;
        gap: 8px;
      }
      .fab-circle-btn {
        width: 44px;
        height: 44px;
      }
      .fab-voice-btn {
        width: 48px;
        height: 48px;
      }
      .fab-hold-toast {
        bottom: 74px;
        right: 64px;
      }
      .ai-flyout-card {
        bottom: 74px;
        right: 12px;
        width: calc(100vw - 24px);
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

    .point-tools { display:none !important; }
    .pin-inline-btn[aria-pressed=true] { background:#dbeafe !important; border-radius:6px; opacity:1 !important; }
    #map.picking-point, #map.picking-point .leaflet-interactive {cursor:crosshair;}
    #map.picking-point .leaflet-overlay-pane *,
    #map.picking-point .leaflet-marker-pane * {pointer-events:none !important;}
    #pickHint {font-size:11.5px; color:#1649ad;}
    #pickHint:not(:empty) {margin-bottom:6px;}
    #hydroReading {display:none !important;}
    #routeDetails:not([hidden]) {font-size:0.78rem; color:#334155;}
    #routeDetails summary {cursor:pointer; font-weight:600;}
    #routeMetrics {display:grid; grid-template-columns:auto 1fr; gap:4px 12px; margin:8px 0;}
    #routeMetrics dd {margin:0;}
    .bottom-card {display:grid; grid-template-columns:minmax(0,1fr) auto; align-items:center; gap:4px 12px; width:min(360px,calc(100vw - 80px)); min-width:0;}
    .bottom-card .eta-header {grid-row:1; grid-column:1; min-width:0;}
    .bottom-card .bottom-card-body {grid-row:1; grid-column:2;}
    #routingNotice {grid-column:1 / -1; grid-row:2; color:#dc2626; font-size:0.76rem; font-weight:600; line-height:1.35; padding:2px 0 0 0 !important;}
    .flood-row {display:flex; align-items:center; justify-content:space-between; gap:10px; border:1px solid #e2e8f0; border-radius:9px; background:white; padding:10px 12px; text-align:left; color:#1e293b; font-size:0.82rem; font-weight:600; cursor:pointer;}
    .flood-row span {font-size:0.74rem; font-weight:700; padding:3px 9px; border-radius:10px; background:#fef3c7; color:#b45309; flex-shrink:0;}
    .flood-row[data-blocked=true] span {background:#fee2e2; color:#dc2626;}

    /* Swap Origin <-> Destination Button */
    .swap-route-col {
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    .btn-swap-route {
      width: 34px;
      height: 34px;
      border-radius: 50%;
      border: 1px solid #cbd5e1;
      background: #ffffff;
      color: #475569;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08);
      transition: background 0.18s ease, border-color 0.18s ease, color 0.18s ease, transform 0.25s ease;
      padding: 0;
    }
    .btn-swap-route:hover {
      background: #eff6ff;
      border-color: #2563eb;
      color: #2563eb;
    }
    .btn-swap-route:active {
      transform: scale(0.94);
    }
    .btn-swap-route.swapped svg {
      transform: rotate(180deg);
    }
    .btn-swap-route svg {
      transition: transform 0.28s cubic-bezier(0.22, 1, 0.36, 1);
    }

    /* Header Auth Pill & Auth Modal */
    .auth-header-btn {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      height: 32px;
      padding: 0 10px;
      border-radius: 999px;
      border: 1px solid #cbd5e1;
      background: #ffffff;
      color: #1e293b;
      font-size: 0.76rem;
      font-weight: 700;
      cursor: pointer;
      white-space: nowrap;
      transition: all 0.18s ease;
      max-width: 132px;
    }
    .auth-header-btn:hover {
      background: #eff6ff;
      border-color: #2563eb;
      color: #1d4ed8;
    }
    .auth-header-btn.logged-in {
      background: #eff6ff;
      border-color: #93c5fd;
      color: #1e3a8a;
      padding: 0 9px 0 4px;
    }
    .auth-avatar-dot {
      width: 22px;
      height: 22px;
      border-radius: 50%;
      background: linear-gradient(135deg, #2563eb, #1d4ed8);
      color: #ffffff;
      font-size: 0.72rem;
      font-weight: 800;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    .auth-header-label {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .auth-tabs {
      display: flex;
      background: #f1f5f9;
      border-radius: 10px;
      padding: 3px;
      gap: 4px;
      margin-bottom: 14px;
    }
    .auth-tab-btn {
      flex: 1;
      border: none;
      background: transparent;
      color: #475569;
      font-size: 0.82rem;
      font-weight: 700;
      padding: 8px 10px;
      border-radius: 8px;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .auth-tab-btn.active {
      background: #ffffff;
      color: #2563eb;
      box-shadow: 0 1px 3px rgba(15, 23, 42, 0.1);
    }
    .auth-error-box {
      display: none;
      padding: 8px 10px;
      border-radius: 8px;
      background: #fef2f2;
      border: 1px solid #fecaca;
      color: #b91c1c;
      font-size: 0.78rem;
      line-height: 1.4;
    }
    .auth-success-box {
      display: none;
      padding: 8px 10px;
      border-radius: 8px;
      background: #f0fdf4;
      border: 1px solid #bbf7d0;
      color: #15803d;
      font-size: 0.78rem;
      line-height: 1.4;
    }
  </style>
</head>
<body>

  <!-- Fullscreen Leaflet Map -->
  <div id="map"></div>

  <!-- Floating Search & Routing Panel -->
  <div class="search-panel" id="searchPanel">
    <div class="panel-header">
      <button type="button" class="btn-toggle-panel" onclick="toggleTopPanel()" id="topToggleBtn" title="Thu gọn / Mở rộng" aria-label="Thu gọn / Mở rộng">
        <svg class="ios-icon" id="topChevronIcon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="4" y1="7" x2="20" y2="7"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="17" x2="20" y2="17"/></svg>
      </button>
      <div class="collapsed-summary" id="collapsedSummary" onclick="toggleTopPanel()" title="Chạm để mở rộng hoặc thu gọn" style="cursor:pointer;">Bản đồ ngập</div>
      <div class="header-actions">
        <button type="button" class="weather-header-pill" onclick="openWeatherForecastModal()" id="weatherHeaderBtn" title="Dự báo thời tiết Bình Thạnh 7 ngày" aria-label="Dự báo thời tiết Bình Thạnh 7 ngày">
          <span id="weatherHeaderIcon" style="display:inline-flex; align-items:center;">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/></svg>
          </span>
          <span id="weatherHeaderTemp">--°</span>
        </button>
        <button type="button" class="user-avatar-btn" onclick="toggleM5FloodMapLayer()" id="m5FloodMapToggleBtn" title="Bật/tắt lớp ngập" aria-label="Bật/tắt lớp ngập" style="background:#eff6ff; border-color:#007aff; color:#007aff;">
          <svg class="ios-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21"/><line x1="9" y1="3" x2="9" y2="18"/><line x1="15" y1="6" x2="15" y2="21"/></svg>
        </button>
        <button type="button" class="user-avatar-btn" onclick="openLogin()" id="avatarBtn" title="Cài đặt & Phương tiện" aria-label="Cài đặt và phương tiện">
          <svg class="ios-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="9.2" r="3"/><path d="M6.8 18.8a6.2 6.2 0 0 1 10.4 0"/></svg>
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
          <!-- Origin Search Combobox -->
          <div style="position:relative;">
            <input type="hidden" id="originSelect" value="">
            <input type="text" id="originSearchBox" class="input-box" value="" aria-label="Điểm đi" placeholder="Điểm đi..." autocomplete="off"
              onfocus="openPlaceDropdown('origin', this.value, true)"
              oninput="openPlaceDropdown('origin', this.value, false)"
              onkeydown="handlePlaceKeydown(event, 'origin')"
              style="padding-right:52px;">
            <button id="originPick" class="pin-inline-btn" type="button" aria-pressed="false" onclick="pickMapPoint('origin')" title="Chọn trên bản đồ" aria-label="Chọn điểm đi trên bản đồ" style="position:absolute; right:28px; top:50%; transform:translateY(-50%); background:none; border:none; cursor:pointer; padding:3px; display:flex; align-items:center; justify-content:center; color:#64748b;">
              <svg style="width:15px; height:15px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8.5" r="3.5"/><line x1="12" y1="12" x2="12" y2="19.5"/><ellipse cx="12" cy="20" rx="5.5" ry="1.8"/></svg>
            </button>
            <button type="button" onclick="clearPlaceInput('origin')" title="Xóa" aria-label="Xóa điểm đi" style="position:absolute; right:5px; top:50%; transform:translateY(-50%); background:none; border:none; color:#94a3b8; cursor:pointer; padding:3px; display:flex; align-items:center; justify-content:center;">
              <svg style="width:15px; height:15px;" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 0 0 0-19Zm3.4 11.6a.9.9 0 0 1-1.3 1.3L12 13.3l-2.1 2.1a.9.9 0 1 1-1.3-1.3L10.7 12 8.6 9.9a.9.9 0 1 1 1.3-1.3L12 10.7l2.1-2.1a.9.9 0 1 1 1.3 1.3L13.3 12l2.1 2.1Z"/></svg>
            </button>
            <div id="originDropdown" style="display:none; position:absolute; left:0; right:0; top:calc(100% + 3px); background:#ffffff; border:1px solid #cbd5e1; border-radius:10px; box-shadow:0 8px 24px rgba(15,23,42,0.18); max-height:260px; overflow-y:auto; z-index:2300; padding:4px;"></div>
          </div>

          <!-- Destination Search Combobox -->
          <div style="position:relative;">
            <input type="hidden" id="destSelect" value="">
            <input type="text" id="destSearchBox" class="input-box" value="" aria-label="Điểm đến" placeholder="Điểm đến..." autocomplete="off"
              onfocus="openPlaceDropdown('dest', this.value, true)"
              oninput="openPlaceDropdown('dest', this.value, false)"
              onkeydown="handlePlaceKeydown(event, 'dest')"
              style="padding-right:52px;">
            <button id="destPick" class="pin-inline-btn" type="button" aria-pressed="false" onclick="pickMapPoint('dest')" title="Chọn trên bản đồ" aria-label="Chọn điểm đến trên bản đồ" style="position:absolute; right:28px; top:50%; transform:translateY(-50%); background:none; border:none; cursor:pointer; padding:3px; display:flex; align-items:center; justify-content:center; color:#64748b;">
              <svg style="width:15px; height:15px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8.5" r="3.5"/><line x1="12" y1="12" x2="12" y2="19.5"/><ellipse cx="12" cy="20" rx="5.5" ry="1.8"/></svg>
            </button>
            <button type="button" onclick="clearPlaceInput('dest')" title="Xóa" aria-label="Xóa điểm đến" style="position:absolute; right:5px; top:50%; transform:translateY(-50%); background:none; border:none; color:#94a3b8; cursor:pointer; padding:3px; display:flex; align-items:center; justify-content:center;">
              <svg style="width:15px; height:15px;" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 0 0 0-19Zm3.4 11.6a.9.9 0 0 1-1.3 1.3L12 13.3l-2.1 2.1a.9.9 0 1 1-1.3-1.3L10.7 12 8.6 9.9a.9.9 0 1 1 1.3-1.3L12 10.7l2.1-2.1a.9.9 0 1 1 1.3 1.3L13.3 12l2.1 2.1Z"/></svg>
            </button>
            <div id="destDropdown" style="display:none; position:absolute; left:0; right:0; top:calc(100% + 3px); background:#ffffff; border:1px solid #cbd5e1; border-radius:10px; box-shadow:0 8px 24px rgba(15,23,42,0.18); max-height:260px; overflow-y:auto; z-index:2300; padding:4px;"></div>
          </div>
        </div>
        <div class="swap-route-col">
          <button type="button" id="swapOriginDestBtn" class="btn-swap-route" onclick="swapOriginDest()" title="Đảo chiều" aria-label="Đảo chiều điểm đi và điểm đến">
            <svg style="width:16px; height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M7.5 19V5M7.5 5 4 8.5M7.5 5 11 8.5"/>
              <path d="M16.5 5v14m0 0 3.5-3.5m-3.5 3.5L13 15.5"/>
            </svg>
          </button>
        </div>
      </div>

      <div id="pickHint" role="status" aria-live="polite"></div>
      <!-- Departure Date & Time Selector -->
      <div class="departure-time-bar" style="gap:8px; justify-content:space-between;">
        <button type="button" onclick="setCurrentTime()" title="Giờ hiện tại" aria-label="Giờ hiện tại" style="background:#eff6ff; border:1px solid #bfdbfe; border-radius:9px; width:32px; height:32px; display:flex; align-items:center; justify-content:center; color:#007aff; cursor:pointer; flex-shrink:0; padding:0;">
          <svg style="width:16px; height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9.5"/><polyline points="12 7 12 12 15.5 14"/></svg>
        </button>
        <input type="date" id="departureDateInput" class="time-input-wheel" onchange="onManualDateTimeChange()" style="flex:1.25; padding:5px 8px; font-size:0.78rem;">
        <input type="time" id="departureTimeInput" class="time-input-wheel" onchange="onManualDateTimeChange()" style="flex:0.95; padding:5px 8px; font-size:0.78rem;">
      </div>
      <!-- Compact iOS Segmented Priority Selector -->
      <input type="hidden" id="alphaModeSelect" value="BALANCED">
      <div class="priority-segment" id="alphaModeSegment" role="radiogroup" aria-label="Chế độ di chuyển">
        <button type="button" class="priority-seg-btn" data-mode="SAFE" onclick="setAlphaMode('SAFE')">
          <span class="seg-dot safe"></span><span id="segLabelSafe">An toàn</span>
        </button>
        <button type="button" class="priority-seg-btn active" data-mode="BALANCED" onclick="setAlphaMode('BALANCED')">
          <span class="seg-dot balanced"></span><span id="segLabelBalanced">Bình thường</span>
        </button>
        <button type="button" class="priority-seg-btn" data-mode="URGENT" onclick="setAlphaMode('URGENT')">
          <span class="seg-dot urgent"></span><span id="segLabelUrgent">Gấp</span>
        </button>
      </div>

      <!-- Action Button -->
      <button class="btn-find-route" onclick="submitPlaces()">
        <svg class="ios-icon" style="width:16px; height:16px;" viewBox="0 0 24 24" fill="currentColor"><path d="M20.6 3.4a1 1 0 0 0-1.05-.22l-16 6a1 1 0 0 0 .06 1.89l6.52 2.17 2.17 6.52a1 1 0 0 0 .93.68h.03a1 1 0 0 0 .93-.63l6-16a1 1 0 0 0-.19-1.01Z"/></svg>
        <span id="findRouteLabel">Tìm đường</span>
      </button>
      <details id="routeDetails" hidden><summary id="routeDetailsSummary">Chi tiết tuyến</summary><dl id="routeMetrics"></dl></details>
    </div>
  </div>

  <!-- Bottom Navigation Card (Compact ETA Summary) -->
  <div class="bottom-card" id="bottomCard">
    <div id="degradedNotice" role="alert" aria-live="assertive" hidden></div>
    <div id="routingNotice" role="status" aria-live="polite" hidden></div>
    <div class="eta-header">
      <div class="eta-main">
        <div class="eta-time" id="etaTime" style="display:none;"></div>
        <div class="eta-distance" id="etaDistance">Chọn điểm đến</div>
        <span id="routeProvenanceBadge" hidden></span>
      </div>
    </div>

    <div class="bottom-card-body" id="bottomCardBody">
      <!-- Multi-Route Selector Tabs -->
      <div class="route-tabs-container" id="routeTabsContainer" style="display:none;"></div>

      <!-- Icon-only iOS Start / Stop Button -->
      <div class="nav-actions-bar" style="display:flex;">
        <button type="button" class="btn-start-navigation" id="btnSimulateDrive" onclick="toggleDriveSimulation()" title="Bắt đầu" aria-label="Bắt đầu" disabled>
          <svg id="simActionIcon" style="width:18px; height:18px;" viewBox="0 0 24 24" fill="currentColor"><path d="M7 5.25v13.5a1.25 1.25 0 0 0 1.9 1.07l10.8-6.75a1.25 1.25 0 0 0 0-2.14L8.9 4.18A1.25 1.25 0 0 0 7 5.25Z"/></svg>
          <span id="simLabel" hidden>Bắt đầu</span>
        </button>
      </div>
    </div>
  </div>

  <!-- Floating Rain Simulation Icon Button (appears only during simulation) -->
  <div id="demoControlPill" class="demo-control-pill" style="display:none;">
    <button type="button" id="btnInjectRain" onclick="injectSuddenRain()" title="Mô phỏng mưa đột ngột" aria-label="Mô phỏng mưa đột ngột">
      <svg style="width:18px; height:18px;" viewBox="0 0 24 24" fill="currentColor"><path d="M13.3 2.3a.8.8 0 0 0-1.45-.18L4.7 13.1a.8.8 0 0 0 .67 1.24h5.4l-1.1 7.45a.8.8 0 0 0 1.46.55l7.95-11.2a.8.8 0 0 0-.65-1.26h-5.38l.25-7.58Z"/></svg>
    </button>
  </div>

  <!-- Floating Quick Toast -->
  <div id="fabHoldToast" class="fab-hold-toast"></div>

  <!-- Floating Action Rail (Right Vertical Floating Controls Stack) -->
  <div class="floating-action-rail" id="floatingActionRail">
    <!-- 1. Info Hub FAB (Top) -->
    <button id="fabInfoHubBtn" class="fab-circle-btn fab-info-btn" onclick="openInfoHubModal()" title="Bảng tin" aria-label="Bảng tin">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
        <rect x="3.5" y="4" width="13.5" height="16" rx="2.5"/>
        <path d="M17 8.5h2a1.5 1.5 0 0 1 1.5 1.5v7.5A2.5 2.5 0 0 1 18 20H7"/>
        <line x1="7" y1="8.5" x2="13.5" y2="8.5"/>
        <line x1="7" y1="12" x2="13.5" y2="12"/>
        <line x1="7" y1="15.5" x2="11" y2="15.5"/>
      </svg>
      <span id="floodCountBadge" class="fab-badge">0</span>
    </button>

    <!-- 2. AI Assistant FAB (Middle) -->
    <button id="fabAiBtn" class="fab-circle-btn fab-ai-btn" onclick="toggleAiFlyout()" title="Trợ lý AI" aria-label="Trợ lý AI">
      <svg width="21" height="21" viewBox="0 0 24 24" fill="currentColor">
        <path d="M12 2.5c.35 0 .66.22.77.55l1.55 4.65a3 3 0 0 0 1.98 1.98l4.65 1.55a.81.81 0 0 1 0 1.54l-4.65 1.55a3 3 0 0 0-1.98 1.98l-1.55 4.65a.81.81 0 0 1-1.54 0l-1.55-4.65a3 3 0 0 0-1.98-1.98L3.05 12.77a.81.81 0 0 1 0-1.54l4.65-1.55a3 3 0 0 0 1.98-1.98l1.55-4.65c.11-.33.42-.55.77-.55Z"/>
      </svg>
    </button>

    <!-- 3. Voice / Report FAB (Bottom) -->
    <button id="fabReportBtn" class="fab-circle-btn fab-voice-btn" title="Báo sự cố / Giữ để nói" aria-label="Báo sự cố">
      <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <rect x="9" y="2.5" width="6" height="11" rx="3" fill="currentColor" stroke="none"/>
        <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0"/>
        <line x1="12" y1="18" x2="12" y2="21.5"/>
        <line x1="8.5" y1="21.5" x2="15.5" y2="21.5"/>
      </svg>
    </button>
  </div>

  <!-- AI Natural Language Assistant Floating Flyout -->
  <div id="aiFlyoutCard" class="ai-flyout-card" style="display:none;">
    <div class="ai-flyout-header">
      <div style="display:flex; align-items:center; gap:6px;">
        <div style="width:24px; height:24px; border-radius:7px; background:#eef2ff; color:#4f46e5; display:flex; align-items:center; justify-content:center;">
          <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.5c.35 0 .66.22.77.55l1.55 4.65a3 3 0 0 0 1.98 1.98l4.65 1.55a.81.81 0 0 1 0 1.54l-4.65 1.55a3 3 0 0 0-1.98 1.98l-1.55 4.65a.81.81 0 0 1-1.54 0l-1.55-4.65a3 3 0 0 0-1.98-1.98L3.05 12.77a.81.81 0 0 1 0-1.54l4.65-1.55a3 3 0 0 0 1.98-1.98l1.55-4.65c.11-.33.42-.55.77-.55Z"/></svg>
        </div>
        <strong id="aiFlyoutTitle" style="font-size:0.84rem; color:#1e293b;">Trợ lý AI</strong>
      </div>
      <button type="button" class="btn-close-modal" onclick="toggleAiFlyout(false)" aria-label="Đóng">
        <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>
      </button>
    </div>
    <div class="ai-flyout-body">
      <div style="display:flex; gap:6px; align-items:center;">
        <input type="text" id="aiQueryInput" class="input-box" placeholder="VD: Hàng Xanh đến Landmark 81 lúc 17h" style="font-size:0.78rem; padding:7px 10px; flex:1;" onkeydown="if(event.key==='Enter') executeAiQuery()">
        <button type="button" id="aiFlyoutSearchBtn" onclick="executeAiQuery()" title="Tìm đường" aria-label="Tìm đường" style="background:#4f46e5; color:#fff; border:none; border-radius:9px; width:34px; height:34px; display:inline-flex; align-items:center; justify-content:center; cursor:pointer; flex-shrink:0; padding:0;">
          <svg style="width:16px; height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="6 11 12 5 18 11"/></svg>
        </button>
      </div>
      <div id="aiGuardrailsBadge" style="display:none; font-size:0.74rem; padding:6px 9px; border-radius:8px; background:#eef2ff; color:#3730a3; border:1px solid #c7d2fe; margin-top:6px;"></div>
      <div style="display:flex; gap:5px; flex-wrap:wrap; margin-top:8px;">
        <span class="ai-chip-example" onclick="applyAiExample('Từ Hàng Xanh qua ĐH HUTECH đi xe Vision lúc 17:30')">Hàng Xanh → HUTECH</span>
        <span class="ai-chip-example" onclick="applyAiExample('Từ Landmark 81 qua ĐH Ngoại Thương đi xe Wave')">Landmark → FTU2</span>
      </div>
    </div>
  </div>

  <!-- Cross-platform Visual Flash Overlay (iOS Safari Vibration Replacement) -->
  <div id="iosVisualFlashOverlay" class="ios-visual-flash-overlay" aria-hidden="true"></div>

  <!-- Floating Haptic & Danger Alert Banner -->
  <div id="hapticAlertBanner" class="haptic-alert-banner" style="display:none;">
    <div class="alert-pulse-icon">
      <svg style="width:20px; height:20px;" viewBox="0 0 24 24" fill="currentColor"><path d="M10.3 3.7a2 2 0 0 1 3.4 0l7.7 13.3A2 2 0 0 1 19.7 20H4.3a2 2 0 0 1-1.7-3l7.7-13.3ZM12 9a1 1 0 0 0-1 1v4a1 1 0 1 0 2 0v-4a1 1 0 0 0-1-1Zm0 8.5a1.2 1.2 0 1 0 0-2.4 1.2 1.2 0 0 0 0 2.4Z"/></svg>
    </div>
    <div class="alert-banner-text">
      <div class="alert-banner-title" id="hapticAlertTitle">CẢNH BÁO NGẬP PHÍA TRƯỚC</div>
      <div class="alert-banner-sub" id="hapticAlertSub">Phía trước 50m có điểm ngập sâu!</div>
    </div>
    <button class="btn-close-alert" onclick="dismissHapticAlert()" aria-label="Đóng">
      <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>
    </button>
  </div>

  <!-- Account Login / Register Modal (DB-backed FastAPI Auth) -->
  <div id="authModal" class="modal-backdrop" onclick="if(event.target===this) closeAuthModal()">
    <div class="modal-card" style="max-width: 390px; display: flex; flex-direction: column;">
      <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px;">
        <div class="modal-title" id="authModalTitle" style="font-size:1rem;">Tài khoản</div>
        <button type="button" class="btn-close-modal" onclick="closeAuthModal()" aria-label="Đóng">
          <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>
        </button>
      </div>

      <!-- Logged-out View: Login & Register Tabs -->
      <div id="authLoggedOutView">
        <div class="auth-tabs">
          <button type="button" id="authTabLogin" class="auth-tab-btn active" onclick="switchAuthTab('login')">Đăng nhập</button>
          <button type="button" id="authTabRegister" class="auth-tab-btn" onclick="switchAuthTab('register')">Đăng ký</button>
        </div>

        <form id="authForm" onsubmit="submitAuthForm(event)" style="display:flex; flex-direction:column; gap:11px;">
          <div>
            <label for="authUsernameInput" id="authUserLabel" style="font-size:0.78rem; font-weight:600; color:#475569; display:block; margin-bottom:4px;">Tên tài khoản</label>
            <input type="text" id="authUsernameInput" class="input-box" placeholder="VD: nguyenvana" autocomplete="username" minlength="3" maxlength="32" required>
          </div>
          <div>
            <label for="authPasswordInput" id="authPassLabel" style="font-size:0.78rem; font-weight:600; color:#475569; display:block; margin-bottom:4px;">Mật khẩu</label>
            <div style="position:relative;">
              <input type="password" id="authPasswordInput" class="input-box" placeholder="Ít nhất 6 ký tự..." autocomplete="current-password" minlength="6" maxlength="128" required style="padding-right:36px;">
              <button type="button" id="authTogglePassBtn" onclick="toggleAuthPasswordVisibility()" title="Hiện/ẩn mật khẩu" aria-label="Hiện/ẩn mật khẩu" style="position:absolute; right:8px; top:50%; transform:translateY(-50%); background:none; border:none; color:#64748b; cursor:pointer; display:flex; align-items:center; justify-content:center; padding:3px;">
                <svg style="width:16px; height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.8-6.5 10-6.5S22 12 22 12s-3.8 6.5-10 6.5S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>
              </button>
            </div>
          </div>

          <div id="authErrorBox" class="auth-error-box"></div>
          <div id="authSuccessBox" class="auth-success-box"></div>

          <div style="display:flex; gap:8px; margin-top:4px;">
            <button type="submit" id="authSubmitBtn" style="flex:1; background:#007aff; border:none; border-radius:10px; padding:10px; font-size:0.86rem; font-weight:700; color:#fff; cursor:pointer;">Đăng nhập</button>
          </div>
        </form>
      </div>

      <!-- Logged-in View: Account Summary, Saved Places & Actions -->
      <div id="authLoggedInView" style="display:none; flex-direction:column; gap:11px;">
        <div style="display:flex; align-items:center; gap:12px; padding:11px 12px; border-radius:10px; background:#f8fafc; border:1px solid #e2e8f0;">
          <div id="authProfileAvatar" class="auth-avatar-dot" style="width:40px; height:40px; font-size:1rem;">U</div>
          <div style="min-width:0; flex:1;">
            <div id="authProfileName" style="font-size:0.94rem; font-weight:700; color:#0f172a; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">—</div>
            <div id="authProfileRole" style="font-size:0.74rem; color:#475569; margin-top:2px;">Thành viên</div>
          </div>
        </div>

        <!-- Saved Places Manager -->
        <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:10px;">
          <div id="authSavedPlacesTitle" style="font-size:0.78rem; font-weight:700; color:#1e293b; margin-bottom:7px; display:flex; align-items:center; gap:5px;">
            <svg style="width:14px; height:14px; color:#ff9500;" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.6l2.9 5.88 6.5.94-4.7 4.58 1.11 6.47L12 17.4l-5.81 3.07 1.11-6.47-4.7-4.58 6.5-.94L12 2.6Z"/></svg>
            <span>Địa điểm đã lưu</span>
          </div>
          <div id="authSavedPlacesList" style="display:flex; flex-direction:column; gap:6px; max-height:150px; overflow-y:auto; margin-bottom:8px;"></div>
          <div style="display:flex; gap:5px; align-items:center;">
            <input type="text" id="authSavePlaceLabel" class="input-box" placeholder="Tên (Nhà, Công ty...)" maxlength="40" style="flex:1; padding:6px 8px; font-size:0.76rem; min-width:80px;">
            <select id="authSavePlaceRole" style="padding:6px 5px; font-size:0.74rem; border-radius:8px; border:1px solid #cbd5e1; background:#fff; color:#1e293b;">
              <option value="origin">Điểm đi</option>
              <option value="dest">Điểm đến</option>
            </select>
            <button type="button" id="authSavePlaceBtn" onclick="saveCurrentPlaceToAccount()" title="Lưu" aria-label="Lưu địa điểm" style="background:#007aff; color:#fff; border:none; border-radius:8px; width:32px; height:32px; display:inline-flex; align-items:center; justify-content:center; cursor:pointer; flex-shrink:0; padding:0;">
              <svg style="width:15px; height:15px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
            </button>
          </div>
        </div>

        <a id="authDevPortalLink" href="/dev" style="display:none; text-align:center; text-decoration:none; background:#fff7ed; color:#c2410c; border:1px solid #fdba74; border-radius:8px; padding:9px 12px; font-size:0.82rem; font-weight:700;">Dev Console</a>

        <div style="display:flex; gap:8px;">
          <button type="button" id="authOpenSettingsBtn" onclick="closeAuthModal(); openLogin();" style="flex:1; background:#eff6ff; color:#007aff; border:1px solid #bfdbfe; border-radius:9px; padding:9px; font-size:0.82rem; font-weight:700; cursor:pointer; display:inline-flex; align-items:center; justify-content:center; gap:5px;">
            <svg style="width:15px; height:15px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3.2"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"/></svg>
            <span>Cài đặt xe</span>
          </button>
          <button type="button" id="authLogoutBtn" onclick="handleAuthLogout()" style="flex:1; background:#fef2f2; color:#ff3b30; border:1px solid #fecaca; border-radius:9px; padding:9px; font-size:0.82rem; font-weight:700; cursor:pointer;">Đăng xuất</button>
        </div>
      </div>
    </div>
  </div>

  <!-- User Setup Modal -->
  <div id="loginModal" class="modal-backdrop" onclick="if(event.target===this) closeLogin()">
    <div class="modal-card" style="max-width: 440px; max-height: 90vh; display: flex; flex-direction: column;">
      <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:14px;">
        <div class="modal-title">Cài đặt</div>
        <button type="button" class="btn-close-modal" onclick="closeLogin()" aria-label="Đóng">
          <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>
        </button>
      </div>
      
      <form onsubmit="handleLogin(event)" style="display:flex; flex-direction:column; gap:14px; flex:1; min-height:0;">
        <div style="display:flex; gap:10px; align-items:flex-end;">
          <div style="flex:1; min-width:0;">
            <input type="hidden" id="usernameInput" value="">
            <button type="button" id="settingsSignInBtn" class="auth-header-btn" onclick="closeLogin(); openAuthModal();" title="Đăng nhập / Đăng ký" style="height:38px; padding:0 14px; font-size:0.82rem; max-width:none;">
              <svg style="width:15px; height:15px; flex-shrink:0;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/><polyline points="10 17 15 12 10 7"/><line x1="15" y1="12" x2="3" y2="12"/></svg>
              <span class="auth-header-label" id="settingsSignInLabel">Đăng nhập</span>
            </button>
            <div id="settingsAccountLoggedIn" style="display:none;">
              <label id="usernameLabelText" style="font-size:0.78rem; font-weight:600; color:#475569; display:block; margin-bottom:5px;">Tài khoản</label>
              <div id="settingsAccountBox" style="display:flex; align-items:center; justify-content:space-between; gap:8px; height:38px; padding:0 10px; border:1px solid #cbd5e1; border-radius:8px; background:#f8fafc;">
                <span id="settingsAccountName" style="font-size:0.82rem; font-weight:600; color:#334155; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;"></span>
                <button type="button" id="settingsAccountActionBtn" onclick="closeLogin(); openAuthModal();" style="background:#eff6ff; color:#007aff; border:1px solid #bfdbfe; border-radius:6px; padding:3px 8px; font-size:0.73rem; font-weight:700; cursor:pointer; flex-shrink:0;">Tài khoản</button>
              </div>
            </div>
          </div>
          <div>
            <label id="langLabelText" style="font-size:0.78rem; font-weight:600; color:#475569; display:block; margin-bottom:5px;">Ngôn ngữ</label>
            <div style="display:inline-flex; background:#f1f5f9; border:1px solid #cbd5e1; border-radius:10px; padding:2px; gap:2px; height:38px; align-items:center;">
              <button type="button" id="langViBtn" class="lang-toggle-btn en-active" onclick="applyLanguage('vi')" style="border:none; height:32px; border-radius:8px; padding:0 12px;">VI</button>
              <button type="button" id="langEnBtn" class="lang-toggle-btn" onclick="applyLanguage('en')" style="border:none; background:transparent; height:32px; border-radius:8px; padding:0 12px;">EN</button>
            </div>
          </div>
        </div>

        <div style="flex: 1; display:flex; flex-direction:column; min-height:0;">
          <div style="margin-bottom:6px;">
            <label id="vehicleLabelText" style="font-size:0.78rem; font-weight:600; color:#475569; display:block;">Phương tiện</label>
          </div>

          <div style="position:relative; margin-bottom:8px;">
            <input type="text" id="modalVehicleSearch" class="input-box" placeholder="Tìm xe: Vision, SH, Wave, Vios..." oninput="filterModalVehicles(this.value)" autocomplete="off" style="padding-right:32px;">
            <button type="button" onclick="clearModalSearch()" id="clearModalSearchBtn" aria-label="Xóa" style="position:absolute; right:8px; top:50%; transform:translateY(-50%); background:none; border:none; color:#94a3b8; cursor:pointer; display:none; padding:2px;">
              <svg style="width:15px; height:15px;" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 0 0 0-19Zm3.4 11.6a.9.9 0 0 1-1.3 1.3L12 13.3l-2.1 2.1a.9.9 0 1 1-1.3-1.3L10.7 12 8.6 9.9a.9.9 0 1 1 1.3-1.3L12 10.7l2.1-2.1a.9.9 0 1 1 1.3 1.3L13.3 12l2.1 2.1Z"/></svg>
            </button>
          </div>

          <!-- Add Custom Vehicle Bar -->
          <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:8px 10px; margin-bottom:8px;">
            <div style="font-size:0.75rem; font-weight:600; color:#334155; margin-bottom:6px;">Thêm xe mới</div>
            <div style="display:flex; gap:6px; align-items:center; flex-wrap:nowrap;">
              <input type="text" id="customVehNameInput" class="input-box" placeholder="Tên xe" style="flex:1; min-width:75px; padding:6px 8px; font-size:0.8rem;">
              <select id="customVehTierSelect" style="padding:6px 6px; font-size:0.78rem; border-radius:8px; border:1px solid #cbd5e1; background:#fff;">
                <option value="SCOOTER_AUTO">Tay ga</option>
                <option value="MOTORBIKE_MANUAL">Xe số</option>
                <option value="SEDAN">Sedan</option>
                <option value="SUV">SUV / Bán tải</option>
              </select>
              <button type="button" onclick="addCustomVehicleFromBar()" title="Thêm xe" aria-label="Thêm xe" style="background:#34c759; color:#fff; border:none; border-radius:8px; width:32px; height:32px; display:flex; align-items:center; justify-content:center; cursor:pointer; flex-shrink:0; padding:0;">
                <svg style="width:16px; height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
              </button>
            </div>
          </div>

          <div id="modalVehicleList" class="modal-vehicle-list"></div>
        </div>

        <div style="display:flex; gap:10px; margin-top:6px; padding-top:10px; border-top:1px solid #f1f5f9;">
          <button type="submit" style="flex:1; background:#007aff; border:none; border-radius:10px; padding:10px; font-size:0.88rem; font-weight:600; color:#fff; cursor:pointer;">Lưu</button>
        </div>
      </form>
    </div>
  </div>

  <!-- Streamlined Hazard Reporting Modal -->
  <div id="hazardModal" class="modal-backdrop" onclick="if(event.target===this) closeHazardModal()">
    <div class="modal-card" style="max-width: 440px; max-height: 90vh; display: flex; flex-direction: column; overflow: hidden;">
      <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px;">
        <div class="modal-title">Báo sự cố</div>
        <button type="button" class="btn-close-modal" onclick="closeHazardModal()" aria-label="Đóng">
          <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>
        </button>
      </div>

      <div style="overflow-y:auto; flex:1; padding-right:4px;">
        <!-- Clean Big Red Mic Button -->
        <div class="mic-section">
          <button type="button" class="btn-big-red-mic" id="btnBigRedMic" onclick="toggleVoiceSpeech()" title="Bấm để nói" aria-label="Ghi âm báo cáo">
            <svg style="width:30px; height:30px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="2.5" width="6" height="11" rx="3" fill="currentColor" stroke="none"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0"/><line x1="12" y1="18" x2="12" y2="21.5"/><line x1="8.5" y1="21.5" x2="15.5" y2="21.5"/></svg>
          </button>
        </div>

        <!-- Clean Chips: Hazard Category -->
        <div class="chip-section">
          <div class="chip-label">Loại sự cố</div>
          <div class="chip-row" id="hazardTypeChips">
            <button type="button" class="chip active" onclick="selectHazardTypeChip('FLOOD', this)">
              <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.5C12 2.5 5.5 10.1 5.5 14.7a6.5 6.5 0 0 0 13 0C18.5 10.1 12 2.5 12 2.5Z"/></svg>
              <span>Ngập nước</span>
            </button>
            <button type="button" class="chip" onclick="selectHazardTypeChip('ROADBLOCK', this)">
              <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.3 3.7a2 2 0 0 1 3.4 0l7.5 13a2 2 0 0 1-1.7 3H4.5a2 2 0 0 1-1.7-3l7.5-13Z"/><line x1="12" y1="9.5" x2="12" y2="13.5"/><circle cx="12" cy="16.5" r="0.8" fill="currentColor"/></svg>
              <span>Lô cốt</span>
            </button>
            <button type="button" class="chip" onclick="selectHazardTypeChip('ACCIDENT', this)">
              <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M5 14.5 6.6 9.6A2 2 0 0 1 8.5 8h7a2 2 0 0 1 1.9 1.6l1.6 4.9"/><rect x="3.5" y="13.5" width="17" height="5" rx="2"/><circle cx="7.5" cy="18.5" r="1.4"/><circle cx="16.5" cy="18.5" r="1.4"/></svg>
              <span>Kẹt xe</span>
            </button>
          </div>
        </div>

        <!-- Clean Chips: Depth Tag -->
        <div class="chip-section" id="depthChipSection">
          <div class="chip-label">Mức nước</div>
          <div class="chip-row" id="depthChips">
            <button type="button" class="chip" onclick="selectDepthChip(10, this)">~10 cm</button>
            <button type="button" class="chip active" onclick="selectDepthChip(30, this)">~30 cm</button>
            <button type="button" class="chip" onclick="selectDepthChip(35, this)">~35 cm</button>
            <button type="button" class="chip" onclick="selectDepthChip(50, this)">~50 cm</button>
          </div>
        </div>

        <!-- Location & Text Input -->
        <div style="display:flex;gap:8px;align-items:center;margin-top:8px;flex-wrap:wrap">
          <button type="button" class="chip" onclick="refreshGPS()">
            <svg style="width:13px; height:13px;" viewBox="0 0 24 24" fill="currentColor"><path d="M20.6 3.4a1 1 0 0 0-1.05-.22l-16 6a1 1 0 0 0 .06 1.89l6.52 2.17 2.17 6.52a1 1 0 0 0 .93.68h.03a1 1 0 0 0 .93-.63l6-16a1 1 0 0 0-.19-1.01Z"/></svg>
            <span>Vị trí của tôi</span>
          </button>
          <span id="gpsStatus" role="status" style="font-size:12px"></span>
        </div>
        <div style="margin-top:10px;">
          <textarea id="hazardReportInput" class="input-box" rows="2" style="resize:none; font-size:0.86rem;" placeholder="Mô tả vị trí hoặc sự cố..."></textarea>
        </div>

        <!-- Concise Feedback Card (Appears after report) -->
        <div id="aiConsensusResult" style="display:none; margin-top:10px; padding:10px 12px; border-radius:10px; background:#f0fdf4; border:1px solid #86efac; font-size:0.8rem; color:#15803d; line-height:1.45;">
          <div id="aiParsedSummary"></div>
          <div id="p7DetailText" style="margin-top:4px; font-weight:600;"></div>
          <div id="hfAnalysisBadge" style="display:none !important;"></div>
        </div>
      </div>

      <div style="display:flex; gap:10px; margin-top:12px; padding-top:10px; border-top:1px solid #f1f5f9;">
        <button type="button" id="btnSubmitReport" onclick="submitHazardReport()" style="flex:1; background:#007aff; border:none; border-radius:10px; padding:11px; font-size:0.88rem; font-weight:700; color:#fff; cursor:pointer; display:inline-flex; align-items:center; justify-content:center; gap:6px;">
          <svg style="width:15px; height:15px;" viewBox="0 0 24 24" fill="currentColor"><path d="M20.6 3.4a1 1 0 0 0-1.05-.22l-16 6a1 1 0 0 0 .06 1.89l6.52 2.17 2.17 6.52a1 1 0 0 0 .93.68h.03a1 1 0 0 0 .93-.63l6-16a1 1 0 0 0-.19-1.01Z"/></svg>
          <span>Gửi báo cáo</span>
        </button>
      </div>
    </div>
  </div>

  <!-- Unified Information Hub Modal (4 Horizontal Tabs: Giờ vàng, Điểm ngập, Tin tức, Thời tiết) -->
  <div id="infoHubModal" class="modal-backdrop" onclick="if(event.target===this) closeInfoHubModal()">
    <div id="infoHubCard" class="modal-card" style="max-width: 440px; max-height: 90vh; display: flex; flex-direction: column; overflow: hidden; padding: 16px;">
      <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:10px;">
        <div class="modal-title" style="font-size:0.96rem; display:flex; align-items:center; gap:7px;">
          <svg style="width:18px; height:18px; color:#007aff;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="4" width="13.5" height="16" rx="2.5"/><path d="M17 8.5h2a1.5 1.5 0 0 1 1.5 1.5v7.5A2.5 2.5 0 0 1 18 20H7"/><line x1="7" y1="8.5" x2="13.5" y2="8.5"/><line x1="7" y1="12" x2="13.5" y2="12"/><line x1="7" y1="15.5" x2="11" y2="15.5"/></svg>
          <span id="infoHubTitle">Bảng tin</span>
        </div>
        <button type="button" class="btn-close-modal" onclick="closeInfoHubModal()" aria-label="Đóng">
          <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>
        </button>
      </div>

      <!-- 4 Horizontal Segmented Tabs -->
      <div class="info-hub-tabs">
        <button type="button" class="info-hub-tab-btn active" id="tabBtnAdvisor" onclick="switchInfoHubTab('advisor')">
          <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9.5"/><polyline points="12 7 12 12 15.5 14"/></svg>
          <span>Giờ vàng</span>
        </button>
        <button type="button" class="info-hub-tab-btn" id="tabBtnFlood" onclick="switchInfoHubTab('flood')">
          <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.5C12 2.5 5.5 10.1 5.5 14.7a6.5 6.5 0 0 0 13 0C18.5 10.1 12 2.5 12 2.5Z"/></svg>
          <span>Điểm ngập</span>
        </button>
        <button type="button" class="info-hub-tab-btn" id="tabBtnRss" onclick="switchInfoHubTab('rss')">
          <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="4" width="13.5" height="16" rx="2.5"/><path d="M17 8.5h2a1.5 1.5 0 0 1 1.5 1.5v7.5A2.5 2.5 0 0 1 18 20H7"/><line x1="7" y1="9" x2="13" y2="9"/><line x1="7" y1="13" x2="13" y2="13"/></svg>
          <span>Tin tức</span>
        </button>
        <button type="button" class="info-hub-tab-btn" id="tabBtnWeather" onclick="switchInfoHubTab('weather')">
          <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M17.5 19H9a5 5 0 1 1 .9-9.9A6 6 0 0 1 21 11.5a4.5 4.5 0 0 1-3.5 7.5Z"/></svg>
          <span>Thời tiết</span>
        </button>
      </div>

      <!-- Tab 1: Departure Time Advisor -->
      <div id="infoTabAdvisor" style="flex:1; display:flex; flex-direction:column; overflow:hidden;">
        <div style="font-size:0.78rem; color:#475569; margin-bottom:8px;" id="departureAdvisorSummary">Đang tính giờ đi tốt nhất...</div>
        <div id="departureAdvisorChart" style="flex:1; overflow-y:auto; display:flex; flex-direction:column; gap:8px; padding-right:2px;"></div>
        <div style="display:flex; gap:8px; margin-top:10px; padding-top:8px; border-top:1px solid #f1f5f9;">
          <button type="button" onclick="applyGoldenDepartureTime()" id="btnApplyGoldenTime" style="flex:1; background:#34c759; color:#fff; border:none; border-radius:10px; padding:9px; font-size:0.82rem; font-weight:700; cursor:pointer; display:inline-flex; align-items:center; justify-content:center; gap:6px;">
            <svg style="width:15px; height:15px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="5 12.5 10 17.5 19 7.5"/></svg>
            <span>Áp dụng giờ vàng</span>
          </button>
        </div>
      </div>

      <!-- Tab 2: Flood Overview -->
      <div id="infoTabFlood" style="flex:1; display:none; flex-direction:column; overflow:hidden;">
        <div id="hydroReading" style="margin-bottom:6px;"></div>
        <div style="display:flex; gap:6px; align-items:center; margin-bottom:8px;">
          <input type="text" id="floodStreetSearch" class="input-box" placeholder="Tìm tên đường..." oninput="renderFloodOverviewList()" style="flex:1; padding:6px 9px; font-size:0.78rem;">
          <button type="button" id="chipFilterFlooded" class="chip active" onclick="setFloodStreetFilter('flooded')" style="padding:5px 9px; font-size:0.73rem;">Đang ngập</button>
          <button type="button" id="chipFilterAll" class="chip" onclick="setFloodStreetFilter('all')" style="padding:5px 9px; font-size:0.73rem;">Tất cả</button>
        </div>
        <div id="floodOverviewList" style="flex:1; overflow-y:auto; display:flex; flex-direction:column; gap:6px; padding-right:2px;"></div>
        <div style="display:flex; gap:8px; margin-top:10px; padding-top:8px; border-top:1px solid #f1f5f9;">
          <button type="button" onclick="showAllFloodZonesOnMap()" id="btnShowFloodsOnMap" style="flex:1; background:#007aff; color:#fff; border:none; border-radius:10px; padding:9px; font-size:0.82rem; font-weight:700; cursor:pointer; display:inline-flex; align-items:center; justify-content:center; gap:6px;">
            <svg style="width:15px; height:15px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21"/><line x1="9" y1="3" x2="9" y2="18"/><line x1="15" y1="6" x2="15" y2="21"/></svg>
            <span>Xem bản đồ</span>
          </button>
        </div>
      </div>

      <!-- Tab 3: Official News -->
      <div id="infoTabRss" style="flex:1; display:none; flex-direction:column; overflow:hidden;">
        <div id="rssNewsList" style="flex:1; overflow-y:auto; display:flex; flex-direction:column; gap:8px; padding-right:2px;"></div>
        <div style="display:flex; gap:8px; margin-top:10px; padding-top:8px; border-top:1px solid #f1f5f9;">
          <button type="button" onclick="injectAllRssToOverlay()" id="btnInjectRssMap" style="flex:1; background:#ff9500; color:#fff; border:none; border-radius:10px; padding:9px; font-size:0.82rem; font-weight:700; cursor:pointer; display:inline-flex; align-items:center; justify-content:center; gap:6px;">
            <svg style="width:15px; height:15px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>
            <span>Cập nhật bản đồ</span>
          </button>
        </div>
      </div>

      <!-- Tab 4: Binh Thanh 7-Day 3h Weather Forecast -->
      <div id="infoTabWeather" style="flex:1; display:none; flex-direction:column; overflow:hidden; min-height:0;">
        <div id="weatherTabBody" style="flex:1; overflow-y:auto; padding-right:2px;">
          <div style="font-size:0.8rem; color:#64748b; padding:18px 10px; text-align:center;">Đang tải dự báo thời tiết Bình Thạnh 7 ngày...</div>
        </div>
        <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; margin-top:10px; padding-top:8px; border-top:1px solid #f1f5f9;">
          <span id="weatherSourceNote" style="font-size:0.7rem; color:#64748b;">Open-Meteo · Trạm Phú An</span>
          <button type="button" onclick="loadBinhThanhWeatherForecast(true)" id="btnRefreshWeather" style="background:#007aff; color:#fff; border:none; border-radius:9px; padding:7px 12px; font-size:0.78rem; font-weight:700; cursor:pointer; display:inline-flex; align-items:center; gap:5px;">
            <svg style="width:14px; height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>
            <span>Làm mới</span>
          </button>
        </div>
      </div>
    </div>
  </div>

  <!-- Legacy modal IDs preserved for DOM compatibility -->
  <div id="floodOverviewModal" style="display:none;"></div>
  <div id="departureAdvisorModal" style="display:none;"></div>
  <div id="rssNewsModal" style="display:none;"></div>

  <script>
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

    const STREET_SEGMENTS = [
      {"key": "seg_0", "label": "Ung Văn Khiêm (Đoạn đầu)", "lat": 10.79901, "lon": 106.72367},
      {"key": "seg_1", "label": "Ung Văn Khiêm (Đoạn giữa)", "lat": 10.80695, "lon": 106.71893},
      {"key": "seg_2", "label": "Ung Văn Khiêm (Đoạn cuối)", "lat": 10.80993, "lon": 106.71262},
      {"key": "seg_3", "label": "Nguyễn Gia Trí (Đoạn đầu)", "lat": 10.80108, "lon": 106.71516},
      {"key": "seg_4", "label": "Nguyễn Gia Trí (Đoạn giữa)", "lat": 10.80757, "lon": 106.71635},
      {"key": "seg_5", "label": "Nguyễn Gia Trí (Đoạn cuối)", "lat": 10.81118, "lon": 106.71827},
      {"key": "seg_6", "label": "Đường D5 (Đoạn đầu)", "lat": 10.78895, "lon": 106.7208},
      {"key": "seg_7", "label": "Đường D5 (Đoạn giữa)", "lat": 10.80631, "lon": 106.71405},
      {"key": "seg_8", "label": "Đường D5 (Đoạn cuối)", "lat": 10.80682, "lon": 106.71156},
      {"key": "seg_9", "label": "Bình Quới (Đoạn đầu)", "lat": 10.81461, "lon": 106.71804},
      {"key": "seg_10", "label": "Bình Quới (Đoạn giữa)", "lat": 10.82258, "lon": 106.73072},
      {"key": "seg_11", "label": "Bình Quới (Đoạn cuối)", "lat": 10.83307, "lon": 106.74372},
      {"key": "seg_12", "label": "Xô Viết Nghệ Tĩnh (Đoạn đầu)", "lat": 10.79222, "lon": 106.70673},
      {"key": "seg_13", "label": "Xô Viết Nghệ Tĩnh (Đoạn giữa)", "lat": 10.80181, "lon": 106.71125},
      {"key": "seg_14", "label": "Xô Viết Nghệ Tĩnh (Đoạn cuối)", "lat": 10.81398, "lon": 106.7169},
      {"key": "seg_15", "label": "Điện Biên Phủ (Đoạn đầu)", "lat": 10.78985, "lon": 106.69707},
      {"key": "seg_16", "label": "Điện Biên Phủ (Đoạn giữa)", "lat": 10.79907, "lon": 106.71929},
      {"key": "seg_17", "label": "Điện Biên Phủ (Đoạn cuối)", "lat": 10.80164, "lon": 106.71197},
      {"key": "seg_18", "label": "Nguyễn Hữu Cảnh (Đoạn đầu)", "lat": 10.78444, "lon": 106.70804},
      {"key": "seg_19", "label": "Nguyễn Hữu Cảnh (Đoạn giữa)", "lat": 10.7897, "lon": 106.71195},
      {"key": "seg_20", "label": "Nguyễn Hữu Cảnh (Đoạn cuối)", "lat": 10.79907, "lon": 106.72406},
      {"key": "seg_21", "label": "Đinh Bộ Lĩnh (Đoạn đầu)", "lat": 10.80146, "lon": 106.70929},
      {"key": "seg_22", "label": "Đinh Bộ Lĩnh (Đoạn giữa)", "lat": 10.81058, "lon": 106.70918},
      {"key": "seg_23", "label": "Đinh Bộ Lĩnh (Đoạn cuối)", "lat": 10.81733, "lon": 106.71317},
      {"key": "seg_24", "label": "Bạch Đằng (Đoạn đầu)", "lat": 10.80263, "lon": 106.69864},
      {"key": "seg_25", "label": "Bạch Đằng (Đoạn giữa)", "lat": 10.80314, "lon": 106.69953},
      {"key": "seg_26", "label": "Bạch Đằng (Đoạn cuối)", "lat": 10.80392, "lon": 106.7016},
      {"key": "seg_27", "label": "Nguyễn Xí (Đoạn đầu)", "lat": 10.80993, "lon": 106.71262},
      {"key": "seg_28", "label": "Nguyễn Xí (Đoạn giữa)", "lat": 10.81874, "lon": 106.70465},
      {"key": "seg_29", "label": "Nguyễn Xí (Đoạn cuối)", "lat": 10.82391, "lon": 106.70167},
      {"key": "seg_30", "label": "Nơ Trang Long (Đoạn đầu)", "lat": 10.80276, "lon": 106.69502},
      {"key": "seg_31", "label": "Nơ Trang Long (Đoạn giữa)", "lat": 10.81666, "lon": 106.69787},
      {"key": "seg_32", "label": "Nơ Trang Long (Đoạn cuối)", "lat": 10.82523, "lon": 106.70668},
      {"key": "seg_33", "label": "Phan Văn Trị (Đoạn đầu)", "lat": 10.8063, "lon": 106.69708},
      {"key": "seg_34", "label": "Phan Văn Trị (Đoạn giữa)", "lat": 10.81664, "lon": 106.69526},
      {"key": "seg_35", "label": "Phan Văn Trị (Đoạn cuối)", "lat": 10.82459, "lon": 106.69106},
      {"key": "seg_36", "label": "Lê Quang Định (Đoạn đầu)", "lat": 10.80274, "lon": 106.69857},
      {"key": "seg_37", "label": "Lê Quang Định (Đoạn giữa)", "lat": 10.81159, "lon": 106.69078},
      {"key": "seg_38", "label": "Lê Quang Định (Đoạn cuối)", "lat": 10.82005, "lon": 106.68989},
      {"key": "seg_39", "label": "Phạm Văn Đồng (Đoạn đầu)", "lat": 10.81509, "lon": 106.68168},
      {"key": "seg_40", "label": "Phạm Văn Đồng (Đoạn giữa)", "lat": 10.8207, "lon": 106.69543},
      {"key": "seg_41", "label": "Phạm Văn Đồng (Đoạn cuối)", "lat": 10.82429, "lon": 106.70694},
      {"key": "seg_42", "label": "Ngô Tất Tố (Đoạn đầu)", "lat": 10.78742, "lon": 106.71782},
      {"key": "seg_43", "label": "Ngô Tất Tố (Đoạn giữa)", "lat": 10.79143, "lon": 106.7144},
      {"key": "seg_44", "label": "Ngô Tất Tố (Đoạn cuối)", "lat": 10.79337, "lon": 106.70934},
      {"key": "seg_45", "label": "Bùi Đình Tuý (Đoạn đầu)", "lat": 10.80661, "lon": 106.69852},
      {"key": "seg_46", "label": "Bùi Đình Tuý (Đoạn giữa)", "lat": 10.80763, "lon": 106.70153},
      {"key": "seg_47", "label": "Bùi Đình Tuý (Đoạn cuối)", "lat": 10.80835, "lon": 106.70928},
      {"key": "seg_48", "label": "Phan Đăng Lưu (Đoạn đầu)", "lat": 10.80241, "lon": 106.69799},
      {"key": "seg_49", "label": "Phan Đăng Lưu (Đoạn giữa)", "lat": 10.80331, "lon": 106.6909},
      {"key": "seg_50", "label": "Phan Đăng Lưu (Đoạn cuối)", "lat": 10.80403, "lon": 106.68577},
      {"key": "seg_51", "label": "Hoàng Hoa Thám (Đoạn đầu)", "lat": 10.80311, "lon": 106.69238},
      {"key": "seg_52", "label": "Hoàng Hoa Thám (Đoạn giữa)", "lat": 10.80851, "lon": 106.68767},
      {"key": "seg_53", "label": "Hoàng Hoa Thám (Đoạn cuối)", "lat": 10.81086, "lon": 106.68244},
      {"key": "seg_54", "label": "Nguyễn Văn Đậu (Đoạn đầu)", "lat": 10.80381, "lon": 106.68694},
      {"key": "seg_55", "label": "Nguyễn Văn Đậu (Đoạn giữa)", "lat": 10.80918, "lon": 106.68901},
      {"key": "seg_56", "label": "Nguyễn Văn Đậu (Đoạn cuối)", "lat": 10.81504, "lon": 106.69521},
      {"key": "seg_57", "label": "Đường Vạn Kiếp (Đoạn đầu)", "lat": 10.7959, "lon": 106.69371},
      {"key": "seg_58", "label": "Đường Vạn Kiếp (Đoạn giữa)", "lat": 10.79917, "lon": 106.69354},
      {"key": "seg_59", "label": "Đường Vạn Kiếp (Đoạn cuối)", "lat": 10.80308, "lon": 106.69333},
      {"key": "seg_60", "label": "Chu Văn An (Đoạn đầu)", "lat": 10.81047, "lon": 106.71061},
      {"key": "seg_61", "label": "Chu Văn An (Đoạn giữa)", "lat": 10.81125, "lon": 106.70039},
      {"key": "seg_62", "label": "Chu Văn An (Đoạn cuối)", "lat": 10.81161, "lon": 106.69767},
      {"key": "seg_63", "label": "Võ Oanh (Đoạn đầu)", "lat": 10.80307, "lon": 106.71992},
      {"key": "seg_64", "label": "Võ Oanh (Đoạn giữa)", "lat": 10.80425, "lon": 106.71643},
      {"key": "seg_65", "label": "Võ Oanh (Đoạn cuối)", "lat": 10.80463, "lon": 106.71432},
      {"key": "seg_66", "label": "Quốc lộ 13 (Đoạn đầu)", "lat": 10.80955, "lon": 106.71219},
      {"key": "seg_67", "label": "Quốc lộ 13 (Đoạn giữa)", "lat": 10.81257, "lon": 106.71258},
      {"key": "seg_68", "label": "Quốc lộ 13 (Đoạn cuối)", "lat": 10.8165, "lon": 106.71307},
      {"key": "seg_69", "label": "Trường Sa (Đoạn đầu)", "lat": 10.78802, "lon": 106.71091},
      {"key": "seg_70", "label": "Trường Sa (Đoạn giữa)", "lat": 10.79396, "lon": 106.69929},
      {"key": "seg_71", "label": "Trường Sa (Đoạn cuối)", "lat": 10.79616, "lon": 106.69088},
      {"key": "seg_72", "label": "Bình Lợi (Đoạn đầu)", "lat": 10.82523, "lon": 106.70668},
      {"key": "seg_73", "label": "Bình Lợi (Đoạn giữa)", "lat": 10.83038, "lon": 106.70562},
      {"key": "seg_74", "label": "Bình Lợi (Đoạn cuối)", "lat": 10.8366, "lon": 106.70158}
    ];
    STREET_SEGMENTS.forEach(s => {
      LANDMARKS[s.key] = { name: s.label, lat: s.lat, lon: s.lon };
    });

    const HYDROLOGY_BASINS = [
      { id: "hydro_uvk", name: "Ung Văn Khiêm (Đoạn D2 – Tân Cảng)", lat: 10.8059, lon: 106.7160, radiusM: 125, zFabdemM: 1.92, zEffHonDauM: 1.40, drainageMmH: 28.0 },
      { id: "hydro_nhc", name: "Nguyễn Hữu Cảnh (Hầm chui – Cầu Sài Gòn)", lat: 10.7915, lon: 106.7175, radiusM: 110, zFabdemM: 0.95, zEffHonDauM: 1.37, drainageMmH: 25.0 },
      { id: "hydro_ntt", name: "Ngô Tất Tố (Ven rạch Văn Thánh)", lat: 10.7938, lon: 106.7128, radiusM: 100, zFabdemM: 2.06, zEffHonDauM: 1.42, drainageMmH: 28.0 },
      { id: "hydro_rxt", name: "Rạch Xuyên Tâm – Bùi Đình Túy", lat: 10.8065, lon: 106.7045, radiusM: 100, zFabdemM: 1.85, zEffHonDauM: 1.44, drainageMmH: 26.0 },
      { id: "hydro_nxi", name: "Nguyễn Xí (Đoạn giao Rạch Lăng)", lat: 10.8125, lon: 106.7075, radiusM: 95, zFabdemM: 1.95, zEffHonDauM: 1.42, drainageMmH: 27.0 }
    ];

    function effectiveDrainageMmH(baseMmH, tideM, rainMm, durationH = 1.0, basinConnected = true) {
      if (baseMmH <= 0) return 0;
      const tideChoke = 1.32;
      const tideBlock = 1.60;
      const highMax = 10.0;
      const highMin = 0.0;
      if (basinConnected && tideM > tideChoke) {
        let tideCap = highMin;
        if (tideM < tideBlock && tideBlock > tideChoke) {
          const frac = (tideM - tideChoke) / (tideBlock - tideChoke);
          tideCap = highMax - frac * (highMax - highMin);
        }
        return Math.min(baseMmH, tideCap);
      }
      const intensity = rainMm / durationH;
      const heavyLo = 70.0;
      const heavyHi = 80.0;
      const heavyCap = Math.min(baseMmH, 22.5);
      if (intensity <= heavyLo) return baseMmH;
      if (intensity >= heavyHi || heavyHi === heavyLo) return heavyCap;
      const frac = (intensity - heavyLo) / (heavyHi - heavyLo);
      return baseMmH - frac * (baseMmH - heavyCap);
    }

    function computeClientHydrology(dateStr, timeStr) {
      const nowVn = getCurrentVnDateTime();
      const effDate = (dateStr && dateStr.trim()) ? dateStr.trim() : nowVn.dateStr;
      const refMs = Date.UTC(2026, 10, 21);
      const partsD = effDate.split('-').map(x => parseInt(x, 10));
      const curMs = (partsD.length === 3 && !isNaN(partsD[0])) ? Date.UTC(partsD[0], partsD[1] - 1, partsD[2]) : refMs;
      const deltaDays = Math.round((curMs - refMs) / 86400000);
      const springEnv = 0.5 * (1.0 + Math.cos(2.0 * Math.PI * deltaDays / 14.765));
      const peakTideDay = 1.24 + 0.48 * springEnv;

      const tp = (timeStr || '17:30').split(':');
      const h = parseInt(tp[0] || '17', 10);
      const m = parseInt(tp[1] || '0', 10);
      const hourFloat = h + m / 60.0;
      const isEveningPeak = (h >= 16 && (h < 19 || (h === 19 && m <= 15)));
      const isMorningPeak = (h >= 5 && h <= 6);

      let tideM = 0.45;
      if (isEveningPeak) {
        const phase = 1.0 - 0.08 * Math.abs(hourFloat - 17.5) / 1.75;
        tideM = Number((peakTideDay * Math.max(0.92, Math.min(1.02, phase))).toFixed(2));
      } else if (isMorningPeak) {
        tideM = Number((peakTideDay - 0.14).toFixed(2));
      } else {
        const diurnal = Math.cos(2.0 * Math.PI * (hourFloat - 17.5) / 12.42);
        tideM = Number((0.45 + 0.55 * Math.max(-0.8, diurnal) * (0.6 + 0.4 * springEnv)).toFixed(2));
      }

      const rainMm = (isEveningPeak && springEnv >= 0.45) ? Number((25.0 + 10.0 * springEnv).toFixed(1)) : 0.0;
      const alarm = tideM >= 1.60 ? 'BĐ III (>=1.60m)' : (tideM >= 1.50 ? 'BĐ II (>=1.50m)' : (tideM >= 1.40 ? 'BĐ I (>=1.40m)' : 'An toàn (<1.40m)'));

      const zones = HYDROLOGY_BASINS.map(b => {
        const effDrain = effectiveDrainageMmH(b.drainageMmH, tideM, rainMm, 1.0, true);
        const tidalM = Math.max(0, tideM - b.zEffHonDauM);
        const pondingM = Math.max(0, rainMm - effDrain * 1.0) / 1000.0;
        const depthCm = Math.floor((tidalM + pondingM) * 100 + 0.5);
        return {
          id: b.id,
          name: b.name,
          lat: b.lat,
          lon: b.lon,
          radiusM: b.radiusM,
          zFabdemM: b.zFabdemM,
          zEffHonDauM: b.zEffHonDauM,
          tideM: tideM,
          rainMm: rainMm,
          effectiveDrainageMmH: Number(effDrain.toFixed(2)),
          tidalDepthCm: Math.floor(tidalM * 100 + 0.5),
          rainPondingCm: Math.floor(pondingM * 100 + 0.5),
          depthCm: depthCm
        };
      });

      const activeCount = zones.filter(z => z.depthCm >= 5).length;
      const maxDepthCm = zones.reduce((mx, z) => Math.max(mx, z.depthCm), 0);
      return {
        date: effDate,
        time: `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`,
        tidePhuAnM: tideM,
        tideAlarm: alarm,
        rainfallMm: rainMm,
        effectiveDrainageMmH: zones[0] ? zones[0].effectiveDrainageMmH : null,
        drainageModel: 'tide_rain_regime',
        primaryDepthCm: zones[0] ? zones[0].depthCm : 0,
        maxFloodDepthCm: maxDepthCm,
        activeZoneCount: activeCount,
        zones: zones
      };
    }

    let pickingRole = null;
    const mapPoints = {origin:null, dest:null};
    const RECENT_PLACES_KEY = 'smartroute_recent_places_v1';
    const MAX_RECENT_PLACES = 10;
    const _placeSearchTimers = {origin:null, dest:null};
    const _placeAbortCtrls = {origin:null, dest:null};
    const _placeActiveIdx = {origin:-1, dest:-1};
    const _placeDropdownItems = {origin:[], dest:[]};

    function loadRecentPlaces() {
      try {
        const raw = localStorage.getItem(RECENT_PLACES_KEY);
        const list = raw ? JSON.parse(raw) : [];
        if (!Array.isArray(list)) return [];
        const now = Date.now();
        return list
          .filter(x => x && Number.isFinite(Number(x.lat)) && Number.isFinite(Number(x.lon)) && x.name)
          .sort((a, b) => {
            const ageA = Math.max(0, (now - (a.lastUsedAt || 0)) / 86400000);
            const ageB = Math.max(0, (now - (b.lastUsedAt || 0)) / 86400000);
            const scoreA = Math.exp(-ageA / 7) + 0.45 * Math.log(1 + (a.count || 1));
            const scoreB = Math.exp(-ageB / 7) + 0.45 * Math.log(1 + (b.count || 1));
            return scoreB - scoreA;
          })
          .slice(0, MAX_RECENT_PLACES);
      } catch (e) {
        return [];
      }
    }

    function saveRecentPlace(place) {
      if (!place || !place.name || !Number.isFinite(Number(place.lat)) || !Number.isFinite(Number(place.lon))) return;
      try {
        const list = loadRecentPlaces();
        const lat = Number(place.lat), lon = Number(place.lon);
        const normName = normalizeVi(place.name);
        const existingIdx = list.findIndex(x =>
          normalizeVi(x.name) === normName || (Math.abs(x.lat - lat) < 0.0005 && Math.abs(x.lon - lon) < 0.0005)
        );
        if (existingIdx >= 0) {
          list[existingIdx].name = place.name;
          list[existingIdx].subtitle = place.subtitle || list[existingIdx].subtitle || '';
          list[existingIdx].lat = lat;
          list[existingIdx].lon = lon;
          list[existingIdx].count = (list[existingIdx].count || 1) + 1;
          list[existingIdx].lastUsedAt = Date.now();
        } else {
          list.unshift({
            id: 'rp_' + Date.now() + '_' + Math.random().toString(36).slice(2, 6),
            name: place.name,
            subtitle: place.subtitle || '',
            lat, lon,
            count: 1,
            lastUsedAt: Date.now(),
          });
        }
        localStorage.setItem(RECENT_PLACES_KEY, JSON.stringify(list.slice(0, MAX_RECENT_PLACES)));
      } catch (e) {}
    }

    function removeRecentPlace(id, role, evt) {
      if (evt) evt.stopPropagation();
      try {
        const list = loadRecentPlaces().filter(x => x.id !== id);
        localStorage.setItem(RECENT_PLACES_KEY, JSON.stringify(list));
      } catch (e) {}
      openPlaceDropdown(role, document.getElementById(role + 'SearchBox')?.value || '', true);
    }

    function selectedPlace(role, key) {
      if (key === 'map') return mapPoints[role];
      return key && LANDMARKS[key] ? LANDMARKS[key] : mapPoints[role];
    }
    function requestApi(path, options) {
      if (location.protocol === 'file:') {
        return Promise.reject(new Error('Bản ngoại tuyến không có máy chủ API.'));
      }
      return fetch(path, options);
    }

    function pickMapPoint(role) {
      pickingRole = pickingRole === role ? null : role;
      document.getElementById('map').classList.toggle('picking-point', !!pickingRole);
      for (const mode of ['origin', 'dest']) {
        const button = document.getElementById(mode + 'Pick');
        button.setAttribute('aria-pressed', String(mode === pickingRole));
        document.getElementById(mode + 'Dropdown').style.display = 'none';
      }
      const isEn = currentLang === 'en';
      document.getElementById('pickHint').textContent = pickingRole
        ? (isEn
            ? `Tap the map to set ${role === 'origin' ? 'origin' : 'destination'}. Press Esc to cancel.`
            : `Chạm bản đồ để đặt ${role === 'origin' ? 'điểm đi' : 'điểm đến'}. Nhấn Esc để hủy.`)
        : '';
    }
    async function setMapPoint(role, lat, lon, knownName = null, knownSub = '', opts = {}) {
      if (pickingRole) pickMapPoint(pickingRole);
      const isGpsDefault = Boolean(opts && opts.isGpsDefault);
      if (role === 'origin') originIsManual = !isGpsDefault;
      const fallbackName = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
      mapPoints[role] = {lat, lon, name: knownName || fallbackName, subtitle: knownSub || '', isGps: isGpsDefault};
      selectPlaceOption(role, 'map', false);
      if (!knownName) {
        try {
          const resp = await requestApi(`/api/reverse_geocode?lat=${lat}&lon=${lon}`);
          if (resp.ok) {
            const rev = await resp.json();
            if (rev && rev.ok && rev.name) {
              mapPoints[role].name = rev.name;
              mapPoints[role].subtitle = rev.subtitle || '';
              const inp = document.getElementById(role + 'SearchBox');
              if (inp) inp.value = rev.name;
              updateSummaryText();
            }
          }
        } catch (e) {}
      }
      if (!isGpsDefault) saveRecentPlace(mapPoints[role]);
      if (selectedPlace('origin', document.getElementById('originSelect').value) && selectedPlace('dest', document.getElementById('destSelect').value)) {
        executeRouting();
      } else if (role === 'origin') {
        clearRouteDisplayForFloodOnly(mapPoints.origin, { pan: !(opts && opts.skipPan) });
        if (typeof refreshM5FloodMap === 'function') refreshM5FloodMap({ saveGpsCache: isGpsDefault });
      }
    }
    async function useCurrentLocationForRole(role) {
      const isEn = currentLang === 'en';
      if (!navigator.geolocation) {
        showFabToast(isEn ? 'Geolocation not supported.' : 'Trình duyệt không hỗ trợ GPS.', 2600);
        return;
      }
      showFabToast(isEn ? 'Getting current location...' : 'Đang lấy vị trí hiện tại...', 2200);
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const { latitude: lat, longitude: lon, accuracy } = pos.coords;
          userGPS = { lat, lon, accuracy: Math.round(accuracy || 0), isReal: true };
          if (role === 'origin') {
            lastFloodGPS = { lat, lon };
            await setMapPoint(
              'origin',
              lat,
              lon,
              isEn ? 'Current location' : 'Vị trí hiện tại',
              '',
              { isGpsDefault: true }
            );
          } else {
            await setMapPoint(role, lat, lon);
          }
        },
        () => {
          showFabToast(isEn ? 'Unable to access location.' : 'Không lấy được vị trí hiện tại.', 2800);
        },
        { enableHighAccuracy: true, timeout: 8000 }
      );
    }
    async function resolvePlaceInputForRole(role, { allowEmpty = false, fallbackGpsOrigin = false } = {}) {
      const box = document.getElementById(role + 'SearchBox');
      const selected = document.getElementById(role + 'Select');
      const text = (box?.value || '').trim();
      if (!text) {
        if (role === 'origin' && fallbackGpsOrigin && userGPS && userGPS.isReal) {
          originIsManual = false;
          mapPoints.origin = {
            lat: userGPS.lat,
            lon: userGPS.lon,
            name: currentLang === 'en' ? 'Current location (GPS)' : 'Vị trí hiện tại (GPS)',
            subtitle: userGPS.accuracy ? `GPS ±${userGPS.accuracy} m` : '',
            isGps: true,
          };
          if (selected) selected.value = 'map';
          updateSummaryText();
          return mapPoints.origin;
        }
        if (allowEmpty) {
          mapPoints[role] = null;
          if (selected) selected.value = '';
          return null;
        }
        return false;
      }
      const point = coordinateInput(text);
      if (point) {
        if (role === 'origin') originIsManual = true;
        mapPoints[role] = {...point, name: text, subtitle: ''};
        if (selected) selected.value = 'map';
        saveRecentPlace(mapPoints[role]);
        return mapPoints[role];
      }
      const cur = selectedPlace(role, selected?.value || '');
      if (cur && (text === cur.name || text === localizedPlaceName(selected?.value || '', cur.name))) {
        return cur;
      }
      // Auto-geocode typed text (like Google Maps Enter)
      try {
        const c = map ? map.getCenter() : {lat: 10.7769, lng: 106.7009};
        const resp = await requestApi(`/api/geocode?q=${encodeURIComponent(text)}&lat=${c.lat}&lon=${c.lng}&limit=1`);
        if (resp.ok) {
          const geo = await resp.json();
          if (geo.results && geo.results.length > 0) {
            const top = geo.results[0];
            if (role === 'origin') originIsManual = true;
            mapPoints[role] = {lat: top.lat, lon: top.lon, name: top.name, subtitle: top.subtitle || ''};
            if (selected) selected.value = 'map';
            if (box) box.value = top.name;
            saveRecentPlace(mapPoints[role]);
            return mapPoints[role];
          }
        }
      } catch (e) {}
      ++routingRequest;
      if (isSimulating) stopDriveSimulation();
      showNoRoute(currentLang === 'en' ? `Could not find "${text}" in HCMC. Please pick from suggestions or tap the map.` : `Không tìm thấy "${text}" tại TP.HCM. Hãy chọn từ gợi ý hoặc chấm bản đồ.`);
      if (box) box.focus();
      return false;
    }
    async function submitPlaces() {
      const destText = (document.getElementById('destSearchBox')?.value || '').trim();
      const origRes = await resolvePlaceInputForRole('origin', {
        allowEmpty: !destText,
        fallbackGpsOrigin: true,
      });
      if (origRes === false) {
        const oBox = document.getElementById('originSearchBox');
        showNoRoute(currentLang === 'en' ? 'Please enter an origin or enable GPS.' : 'Hãy nhập điểm đi hoặc bật GPS.');
        if (oBox) oBox.focus();
        return;
      }
      if (!destText) {
        mapPoints.dest = null;
        const destSel = document.getElementById('destSelect');
        if (destSel) destSel.value = '';
        updateSummaryText();
        const originPlace = selectedPlace('origin', document.getElementById('originSelect')?.value || '');
        clearRouteDisplayForFloodOnly(originPlace, { pan: Boolean(originPlace) });
        if (typeof refreshM5FloodMap === 'function') {
          refreshM5FloodMap({ saveGpsCache: !originIsManual && Boolean(userGPS?.isReal) });
        }
        return;
      }
      const destRes = await resolvePlaceInputForRole('dest', { allowEmpty: false, fallbackGpsOrigin: false });
      if (destRes === false) return;
      executeRouting();
    }
    function coordinateInput(text) {
      const match = text.trim().match(/^(-?\\d+(?:\\.\\d+)?)\\s*[,;]\\s*(-?\\d+(?:\\.\\d+)?)$/);
      if (!match) return null;
      const lat = Number(match[1]), lon = Number(match[2]);
      return Math.abs(lat) <= 90 && Math.abs(lon) <= 180 ? {lat, lon} : null;
    }

    function initStreetSegmentsDropdown() {
      document.addEventListener('click', (e) => {
        const oBox = document.getElementById('originSearchBox');
        const oDrop = document.getElementById('originDropdown');
        const dBox = document.getElementById('destSearchBox');
        const dDrop = document.getElementById('destDropdown');
        if (oDrop && oBox && !oBox.parentElement.contains(e.target)) {
          oDrop.style.display = 'none';
        }
        if (dDrop && dBox && !dBox.parentElement.contains(e.target)) {
          dDrop.style.display = 'none';
        }
      });
    }

    function normalizeVi(str) {
      return (str || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd');
    }

    function localizedPlaceName(key, rawName) {
      return rawName || '';
    }

    function renderPlaceDropdownItems(role, items, headerLabel = '') {
      const drop = document.getElementById(role === 'origin' ? 'originDropdown' : 'destDropdown');
      if (!drop) return;
      _placeDropdownItems[role] = items;
      _placeActiveIdx[role] = -1;
      const isEn = currentLang === 'en';
      let html = '';

      if (role === 'origin' && headerLabel === 'recents') {
        html += `
          <div onclick="useCurrentLocationForRole('origin')" style="display:flex; align-items:center; gap:9px; padding:8px 10px; border-radius:8px; cursor:pointer; font-size:0.81rem; font-weight:600; color:#007aff; background:#eff6ff; margin-bottom:4px;" onmouseover="this.style.background='#dbeafe'" onmouseout="this.style.background='#eff6ff'">
            <span style="display:inline-flex;align-items:center;color:#007aff;">${IOS_ICONS.location}</span>
            <span>${isEn ? 'Current location' : 'Vị trí hiện tại'}</span>
          </div>
        `;
      }

      if (headerLabel === 'recents' && items.length > 0) {
        html += `<div style="font-size:0.68rem; font-weight:700; text-transform:uppercase; letter-spacing:0.04em; color:#94a3b8; padding:4px 10px 2px;">${isEn ? 'Recent' : 'Gần đây'}</div>`;
      } else if (headerLabel === 'search' && items.length > 0) {
        html += `<div style="font-size:0.68rem; font-weight:700; text-transform:uppercase; letter-spacing:0.04em; color:#94a3b8; padding:4px 10px 2px;">${isEn ? 'Results' : 'Kết quả'}</div>`;
      }

      if (items.length === 0) {
        const emptyMsg = headerLabel === 'recents'
          ? (isEn ? 'Type a street, place, or address...' : 'Nhập tên đường hoặc địa chỉ...')
          : (isEn ? 'No matching places found.' : 'Không tìm thấy địa điểm.');
        html += `<div style="padding:9px 10px; font-size:0.78rem; color:#64748b;">${emptyMsg}</div>`;
        drop.innerHTML = html;
        drop.style.display = 'block';
        return;
      }

      html += items.map((m, idx) => {
        const icon = m.isSaved ? IOS_ICONS.star : (m.isRecent ? IOS_ICONS.clock : (m.isCoord ? IOS_ICONS.location : IOS_ICONS.mappin));
        const delBtn = m.isRecent && m.id && !m.isSaved
          ? `<button type="button" onclick="removeRecentPlace('${m.id}', '${role}', event)" title="${isEn ? 'Remove' : 'Xóa'}" style="margin-left:auto; background:none; border:none; color:#94a3b8; display:inline-flex; align-items:center; cursor:pointer; padding:3px; flex-shrink:0;">${IOS_ICONS.xmark}</button>`
          : '';
        return `
          <div data-place-idx="${idx}" onclick="selectGeocodedPlace('${role}', ${idx})" style="display:flex; align-items:center; gap:9px; padding:7px 10px; border-radius:7px; cursor:pointer; font-size:0.81rem; color:#1e293b;" onmouseover="this.style.background='#f1f5f9'" onmouseout="this.style.background='transparent'">
            <span style="display:inline-flex; align-items:center; flex-shrink:0; color:#64748b;">${icon}</span>
            <div style="min-width:0; flex:1;">
              <div style="font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${escapeHtmlText(m.name)}</div>
              ${m.subtitle ? `<div style="font-size:0.71rem; color:#64748b; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${escapeHtmlText(m.subtitle)}</div>` : ''}
            </div>
            ${delBtn}
          </div>
        `;
      }).join('');
      drop.innerHTML = html;
      drop.style.display = 'block';
    }

    function selectGeocodedPlace(role, idx) {
      const item = (_placeDropdownItems[role] || [])[idx];
      if (!item) return;
      setMapPoint(role, Number(item.lat), Number(item.lon), item.name, item.subtitle || '');
    }

    function handlePlaceKeydown(evt, role) {
      const drop = document.getElementById(role === 'origin' ? 'originDropdown' : 'destDropdown');
      if (!drop || drop.style.display === 'none') {
        if (evt.key === 'Enter') { evt.preventDefault(); submitPlaces(); }
        return;
      }
      const items = _placeDropdownItems[role] || [];
      if (evt.key === 'ArrowDown' && items.length) {
        evt.preventDefault();
        _placeActiveIdx[role] = (_placeActiveIdx[role] + 1) % items.length;
        drop.querySelectorAll('[data-place-idx]').forEach((el, i) => {
          el.style.background = i === _placeActiveIdx[role] ? '#eff6ff' : 'transparent';
        });
      } else if (evt.key === 'ArrowUp' && items.length) {
        evt.preventDefault();
        _placeActiveIdx[role] = (_placeActiveIdx[role] - 1 + items.length) % items.length;
        drop.querySelectorAll('[data-place-idx]').forEach((el, i) => {
          el.style.background = i === _placeActiveIdx[role] ? '#eff6ff' : 'transparent';
        });
      } else if (evt.key === 'Enter') {
        evt.preventDefault();
        if (_placeActiveIdx[role] >= 0 && items[_placeActiveIdx[role]]) {
          selectGeocodedPlace(role, _placeActiveIdx[role]);
        } else {
          drop.style.display = 'none';
          submitPlaces();
        }
      } else if (evt.key === 'Escape') {
        drop.style.display = 'none';
      }
    }

    function openPlaceDropdown(role, query, showRecentsOnFocus) {
      const dropId = role === 'origin' ? 'originDropdown' : 'destDropdown';
      const otherDropId = role === 'origin' ? 'destDropdown' : 'originDropdown';
      const drop = document.getElementById(dropId);
      const otherDrop = document.getElementById(otherDropId);
      if (otherDrop) otherDrop.style.display = 'none';
      if (!drop) return;

      const curKey = document.getElementById(role === 'origin' ? 'originSelect' : 'destSelect').value;
      const curName = selectedPlace(role, curKey)?.name || '';
      const q = (query || '').trim();

      const coordinate = coordinateInput(q);
      if (coordinate) {
        renderPlaceDropdownItems(role, [{
          name: `${coordinate.lat.toFixed(5)}, ${coordinate.lon.toFixed(5)}`,
          subtitle: currentLang === 'en' ? 'Direct GPS coordinates' : 'Tọa độ trực tiếp',
          lat: coordinate.lat, lon: coordinate.lon, isCoord: true,
        }], 'search');
        return;
      }

      if (!q || (showRecentsOnFocus && q === curName) || q.length < 2) {
        if (_placeSearchTimers[role]) clearTimeout(_placeSearchTimers[role]);
        const saved = (typeof currentAuthSavedPlaces !== 'undefined' ? currentAuthSavedPlaces : []).map(p => ({
          id: 'sp_' + p.id,
          name: p.label,
          subtitle: p.address || `${Number(p.latitude).toFixed(5)}, ${Number(p.longitude).toFixed(5)}`,
          lat: Number(p.latitude),
          lon: Number(p.longitude),
          isSaved: true,
        }));
        const recents = loadRecentPlaces()
          .filter(r => !saved.some(s => Math.abs(s.lat - r.lat) < 0.0005 && Math.abs(s.lon - r.lon) < 0.0005))
          .slice(0, Math.max(0, 8 - saved.length))
          .map(r => ({...r, isRecent: true}));
        renderPlaceDropdownItems(role, [...saved, ...recents], 'recents');
        return;
      }

      // Live debounced city-wide HCMC autocomplete
      if (_placeSearchTimers[role]) clearTimeout(_placeSearchTimers[role]);
      const isEn = currentLang === 'en';
      drop.innerHTML = `<div style="padding:9px 10px; font-size:0.78rem; color:#64748b; display:flex; align-items:center; gap:6px;">${IOS_ICONS.search}<span>${isEn ? 'Searching...' : 'Đang tìm kiếm...'}</span></div>`;
      drop.style.display = 'block';

      _placeSearchTimers[role] = setTimeout(async () => {
        try {
          if (_placeAbortCtrls[role]) _placeAbortCtrls[role].abort();
          _placeAbortCtrls[role] = new AbortController();
          const c = map ? map.getCenter() : {lat: 10.7769, lng: 106.7009};
          const resp = await requestApi(`/api/geocode?q=${encodeURIComponent(q)}&lat=${c.lat}&lon=${c.lng}&limit=8`, {
            signal: _placeAbortCtrls[role].signal,
          });
          if (!resp.ok) throw new Error('HTTP ' + resp.status);
          const data = await resp.json();
          const normQ = normalizeVi(q);
          const matchingRecents = loadRecentPlaces()
            .filter(r => normalizeVi(r.name).includes(normQ) || normalizeVi(r.subtitle || '').includes(normQ))
            .slice(0, 2)
            .map(r => ({...r, isRecent: true}));
          const apiItems = (data.results || []).filter(item =>
            !matchingRecents.some(r => Math.abs(r.lat - item.lat) < 0.0005 && Math.abs(r.lon - item.lon) < 0.0005)
          );
          renderPlaceDropdownItems(role, [...matchingRecents, ...apiItems].slice(0, 8), 'search');
        } catch (err) {
          if (err && err.name === 'AbortError') return;
          const normQ = normalizeVi(q);
          const fallbackRecents = loadRecentPlaces()
            .filter(r => normalizeVi(r.name).includes(normQ))
            .map(r => ({...r, isRecent: true}));
          renderPlaceDropdownItems(role, fallbackRecents, 'search');
        }
      }, 250);
    }

    function clearPlaceInput(role) {
      const inp = document.getElementById(role === 'origin' ? 'originSearchBox' : 'destSearchBox');
      const sel = document.getElementById(role === 'origin' ? 'originSelect' : 'destSelect');
      mapPoints[role] = null;
      if (sel) sel.value = '';
      if (role === 'origin') {
        originIsManual = false;
        if (!selectedPlace('dest', document.getElementById('destSelect')?.value || '')) {
          clearRouteDisplayForFloodOnly(userGPS && userGPS.isReal ? userGPS : null);
        }
      } else if (role === 'dest') {
        const originPlace = selectedPlace('origin', document.getElementById('originSelect')?.value || '');
        clearRouteDisplayForFloodOnly(originPlace);
      }
      updateSummaryText();
      if (inp) {
        inp.value = '';
        inp.focus();
        openPlaceDropdown(role, '', false);
      }
    }

    function selectPlaceOption(role, key, triggerRoute = true) {
      const sel = document.getElementById(role === 'origin' ? 'originSelect' : 'destSelect');
      const inp = document.getElementById(role === 'origin' ? 'originSearchBox' : 'destSearchBox');
      const drop = document.getElementById(role === 'origin' ? 'originDropdown' : 'destDropdown');
      if (role === 'origin' && key && key !== 'map') originIsManual = true;
      if (sel) sel.value = key;
      const picked = selectedPlace(role, key);
      if (inp && picked) inp.value = picked.name;
      if (drop) drop.style.display = 'none';
      updateSummaryText();
      if (triggerRoute && selectedPlace('origin', document.getElementById('originSelect').value) && selectedPlace('dest', document.getElementById('destSelect').value)) {
        executeRouting();
      } else if (triggerRoute && role === 'origin' && !selectedPlace('dest', document.getElementById('destSelect').value)) {
        clearRouteDisplayForFloodOnly(picked, { pan: true });
        refreshM5FloodMap();
      }
    }

    function swapOriginDest() {
      const oSel = document.getElementById('originSelect');
      const dSel = document.getElementById('destSelect');
      const oInp = document.getElementById('originSearchBox');
      const dInp = document.getElementById('destSearchBox');
      const oDrop = document.getElementById('originDropdown');
      const dDrop = document.getElementById('destDropdown');
      const btn = document.getElementById('swapOriginDestBtn');

      if (pickingRole) pickMapPoint(pickingRole);
      if (oDrop) oDrop.style.display = 'none';
      if (dDrop) dDrop.style.display = 'none';

      const prevOrigKey = oSel ? oSel.value : '';
      const prevDestKey = dSel ? dSel.value : '';
      const prevOrigText = oInp ? oInp.value : '';
      const prevDestText = dInp ? dInp.value : '';
      const prevOrigPt = mapPoints.origin ? { ...mapPoints.origin } : null;
      const prevDestPt = mapPoints.dest ? { ...mapPoints.dest } : null;

      mapPoints.origin = prevDestPt;
      mapPoints.dest = prevOrigPt;
      if (oSel) oSel.value = prevDestKey;
      if (dSel) dSel.value = prevOrigKey;
      if (oInp) oInp.value = prevDestText;
      if (dInp) dInp.value = prevOrigText;

      const origPlace = selectedPlace('origin', oSel ? oSel.value : '');
      const destPlace = selectedPlace('dest', dSel ? dSel.value : '');
      originIsManual = Boolean((origPlace && !origPlace.isGps) || (oInp && oInp.value.trim() && !(origPlace && origPlace.isGps)));

      if (btn) btn.classList.toggle('swapped');
      updateSummaryText();

      if (origPlace && destPlace) {
        executeRouting();
      } else if (origPlace && !destPlace) {
        clearRouteDisplayForFloodOnly(origPlace, { pan: true });
        refreshM5FloodMap();
      } else if (!origPlace && !destPlace) {
        clearRouteDisplayForFloodOnly(null);
      } else if ((oInp && oInp.value.trim()) && (dInp && dInp.value.trim())) {
        submitPlaces();
      }
    }

    const IOS_ICONS = {
      location: '<svg style="width:15px;height:15px;" viewBox="0 0 24 24" fill="currentColor"><path d="M20.6 3.4a1 1 0 0 0-1.05-.22l-16 6a1 1 0 0 0 .06 1.89l6.52 2.17 2.17 6.52a1 1 0 0 0 .93.68h.03a1 1 0 0 0 .93-.63l6-16a1 1 0 0 0-.19-1.01Z"/></svg>',
      mappin: '<svg style="width:15px;height:15px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8.5" r="3.5"/><line x1="12" y1="12" x2="12" y2="19.5"/><ellipse cx="12" cy="20" rx="5.5" ry="1.8"/></svg>',
      clock: '<svg style="width:15px;height:15px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9.5"/><polyline points="12 7 12 12 15.5 14"/></svg>',
      star: '<svg style="width:14px;height:14px;color:#ff9500;" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.6l2.9 5.88 6.5.94-4.7 4.58 1.11 6.47L12 17.4l-5.81 3.07 1.11-6.47-4.7-4.58 6.5-.94L12 2.6Z"/></svg>',
      search: '<svg style="width:14px;height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><line x1="20" y1="20" x2="16.2" y2="16.2"/></svg>',
      xmark: '<svg style="width:13px;height:13px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>',
      drop: '<svg style="width:13px;height:13px;" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.5C12 2.5 5.5 10.1 5.5 14.7a6.5 6.5 0 0 0 13 0C18.5 10.1 12 2.5 12 2.5Z"/></svg>',
      check: '<svg style="width:16px;height:16px;color:#34c759;" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.5a9.5 9.5 0 1 0 0 19 9.5 9.5 0 0 0 0-19Zm4.2 7.3-4.8 5.2a1 1 0 0 1-1.45.03l-2.15-2.15a1 1 0 1 1 1.42-1.42l1.4 1.4 4.1-4.44a1 1 0 1 1 1.48 1.38Z"/></svg>',
      warning: '<svg style="width:13px;height:13px;" viewBox="0 0 24 24" fill="currentColor"><path d="M10.3 3.7a2 2 0 0 1 3.4 0l7.7 13.3A2 2 0 0 1 19.7 20H4.3a2 2 0 0 1-1.7-3l7.7-13.3ZM12 9a1 1 0 0 0-1 1v4a1 1 0 1 0 2 0v-4a1 1 0 0 0-1-1Zm0 8.5a1.2 1.2 0 1 0 0-2.4 1.2 1.2 0 0 0 0 2.4Z"/></svg>',
      eye: '<svg style="width:16px;height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.8-6.5 10-6.5S22 12 22 12s-3.8 6.5-10 6.5S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>',
      eyeSlash: '<svg style="width:16px;height:16px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M17.9 17.9A10.7 10.7 0 0 1 12 19.5C5.8 19.5 2 12 2 12a18.5 18.5 0 0 1 4.1-5.1M9.9 5.3A10.2 10.2 0 0 1 12 5.5c6.2 0 10 6.5 10 6.5a18.5 18.5 0 0 1-2.5 3.4"/><line x1="3" y1="3" x2="21" y2="21"/></svg>',
      play: '<path d="M7 5.25v13.5a1.25 1.25 0 0 0 1.9 1.07l10.8-6.75a1.25 1.25 0 0 0 0-2.14L8.9 4.18A1.25 1.25 0 0 0 7 5.25Z"/>',
      stop: '<rect x="6" y="6" width="12" height="12" rx="2.5"/>',
      car: '<svg style="width:14px;height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M5 14.5 6.6 9.6A2 2 0 0 1 8.5 8h7a2 2 0 0 1 1.9 1.6l1.6 4.9"/><rect x="3.5" y="13.5" width="17" height="5" rx="2"/><circle cx="7.5" cy="18.5" r="1.4"/><circle cx="16.5" cy="18.5" r="1.4"/></svg>',
      cone: '<svg style="width:14px;height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.3 3.7a2 2 0 0 1 3.4 0l7.5 13a2 2 0 0 1-1.7 3H4.5a2 2 0 0 1-1.7-3l7.5-13Z"/><line x1="12" y1="9.5" x2="12" y2="13.5"/><circle cx="12" cy="16.5" r="0.8" fill="currentColor"/></svg>'
    };

    const TIER_ICONS = {
      "SCOOTER_AUTO": '<svg style="width:18px;height:18px;color:#007aff;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="6.5" cy="17.5" r="2.5"/><circle cx="18" cy="17.5" r="2.5"/><path d="M15.5 6.5h2l1.5 11"/><path d="M6.5 15c1-3 3.5-4 6-4h4.5"/><path d="M8.5 11.5h3.5"/></svg>',
      "MOTORBIKE_MANUAL": '<svg style="width:18px;height:18px;color:#0f766e;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="17" r="2.8"/><circle cx="18" cy="17" r="2.8"/><path d="M8.8 17h4.2l2.5-6.5h2.5"/><path d="M14 7.5h3.5l1.5 3.5"/><path d="M9.5 11.5l3 2.5"/></svg>',
      "SEDAN": '<svg style="width:18px;height:18px;color:#334155;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 14 6.5 9.2A2 2 0 0 1 8.4 8h7.2a2 2 0 0 1 1.9 1.2L19.5 14"/><rect x="3" y="13.5" width="18" height="4.8" rx="2"/><circle cx="7.5" cy="18.5" r="1.5"/><circle cx="16.5" cy="18.5" r="1.5"/></svg>',
      "SUV": '<svg style="width:18px;height:18px;color:#1d4ed8;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 13.5 5.4 8.5A2 2 0 0 1 7.3 7h9.4a2 2 0 0 1 1.9 1.5L20 13.5"/><rect x="3" y="13" width="18" height="5.2" rx="2"/><circle cx="7.5" cy="18.5" r="1.7"/><circle cx="16.5" cy="18.5" r="1.7"/></svg>'
    };

    let map, routeLayer, floodCircle, hazardMarker, startMarker, endMarker;
    let hydroZonesLayerGroup = null;
    let m5FloodMapLayerGroup = null;
    let m5FloodCanvasRenderer = null;
    let currentM5FloodMap = null;
    let m5FloodMapEnabled = true;
    let pendingM5Map = null;
    let m5DrawFrame = 0;
    let m5StreetFilterMode = 'flooded';
    let m5FocusHighlightLayer = null;
    let currentHydrologyData = null;
    let selectedVehicleIndex = 0;
    let activeVehicle = VEHICLE_CATALOG[0];
    let reportedHazardLayers = [];

    // Driving Simulation State
    let isSimulating = false;
    let simInterval = null;
    let simCarMarker = null;
    let simCurrentStep = 0;
    let alertedHazards = new Set();
    let sharedAudioCtx = null;
    let audioUnlocked = false;
    let prewarmedVoices = [];

    // Voice & GPS State
    let speechRecognition = null;
    let isRecordingVoice = false;
    let quickHoldMode = false;
    let quickVoiceTranscript = '';
    let userGPS = { isReal: false };
    let gpsWatchId = null;
    let waitingForGPS = false;
    let lastFloodGPS = null;
    let originIsManual = false;
    const GPS_FLOOD_REFRESH_METERS = 1000;
    const FLOOD_CACHE_KEY = 'smartroute_demo_flood_cache_v1';
    const FLOOD_CACHE_TTL_MS = 30 * 60 * 1000;
    let selectedHazardType = 'FLOOD';
    let selectedDepthCm = 30;

    // A local street base remains visible wherever a raster tile has not loaded.
    function addRoadBackground() {
      const zoom = 15, project = p => L.CRS.EPSG3857.latLngToPoint(L.latLng(p), zoom);
      const points = BINH_THANH_GRAPH.nodes.map(project);
      const cells = new Map(), lines = [];
      const bounds = L.bounds(points);
      const grid = p => Math.floor(p / 256);
      for (const edge of BINH_THANH_GRAPH.edges) {
        const line = [points[edge[0]], ...(edge[6] || []).map(project), points[edge[1]]];
        const box = L.bounds(line), id = lines.push(line) - 1;
        for (let x = grid(box.min.x); x <= grid(box.max.x); x++) {
          for (let y = grid(box.min.y); y <= grid(box.max.y); y++) {
            const key = x + ',' + y;
            if (!cells.has(key)) cells.set(key, []);
            cells.get(key).push(id);
          }
        }
      }
      const base = L.gridLayer({zIndex:0, attribution:'Mạng đường OSM Bình Thạnh'});
      base.createTile = ({x, y, z}) => {
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = 256;
        const ctx = canvas.getContext('2d'), scale = 2 ** (z - zoom);
        ctx.fillStyle = '#f1f3ee'; ctx.fillRect(0,0,256,256);
        const ids = new Set();
        for (let i = Math.max(grid(bounds.min.x), Math.floor(x/scale)); i <= Math.min(grid(bounds.max.x), Math.floor((x+1)/scale)); i++) {
          for (let j = Math.max(grid(bounds.min.y), Math.floor(y/scale)); j <= Math.min(grid(bounds.max.y), Math.floor((y+1)/scale)); j++) {
            for (const id of cells.get(i + ',' + j) || []) ids.add(id);
          }
        }
        ctx.strokeStyle = '#b9c2bc'; ctx.lineWidth = Math.min(3, Math.max(0.7, scale * 0.7));
        ctx.beginPath();
        for (const id of ids) {
          const line = lines[id];
          ctx.moveTo(line[0].x * scale - x*256, line[0].y * scale - y*256);
          for (let i = 1; i < line.length; i++) ctx.lineTo(line[i].x * scale - x*256, line[i].y * scale - y*256);
        }
        ctx.stroke();
        return canvas;
      };
      base.addTo(map);
    }


    function initMap() {
      map = L.map('map', {
        zoomControl: false
      }).setView([10.8118, 106.7160], 14);

      // The standalone graph is the pilot. A hosted demo uses the server's selected area.
      if (location.protocol === 'http:' || location.protocol === 'https:') {
        let moved = false;
        map.once('movestart', () => { moved = true; });
        fetch('/api/v1/routing/area').then(r => r.ok ? r.json() : null).then(area => {
          if (!moved && area && Array.isArray(area.map_center)) {
            map.setView(area.map_center, area.map_zoom, {animate: false});
          }
        }).catch(() => {});
      }

      L.control.zoom({ position: 'bottomright' }).addTo(map);

      addRoadBackground();
      const tileOptions = {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      };
      const primaryTiles = L.tileLayer('https://tile.openstreetmap.de/{z}/{x}/{y}.png', tileOptions);
      if (location.protocol !== 'file:') {
        let errors = 0;
        let switched = false;
        function useBackupTiles() {
          if (switched) return;
          switched = true;
          clearTimeout(fallbackTimer);
          map.removeLayer(primaryTiles);
          L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', tileOptions).addTo(map);
        }
        const fallbackTimer = setTimeout(useBackupTiles, 4000);
        primaryTiles.once('tileload', () => clearTimeout(fallbackTimer));
        primaryTiles.on('tileerror', () => {
          if (++errors >= 3) useBackupTiles();
        });
      }
      primaryTiles.addTo(map);

      m5FloodCanvasRenderer = L.canvas({ padding: 0.5 });
      m5FloodMapLayerGroup = L.layerGroup().addTo(map);
      hydroZonesLayerGroup = L.layerGroup().addTo(map);
      map.on('click', ({latlng}) => { if (pickingRole) setMapPoint(pickingRole, latlng.lat, latlng.lng); });
      document.addEventListener('keydown', e => { if (e.key === 'Escape' && pickingRole) pickMapPoint(pickingRole); });
      for (const role of ['origin', 'dest']) {
        document.getElementById(role + 'SearchBox').addEventListener('keydown', e => {
          const p = coordinateInput(e.target.value);
          if (p && e.key === 'Enter') { e.preventDefault(); setMapPoint(role, p.lat, p.lon); }
        });
      }
      document.getElementById('routeDetails').addEventListener('toggle', fitRouteInView);
      initStreetSegmentsDropdown();
      updateSummaryText();
      initSpeech();
      initFabInteractions();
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
              <div style="font-size:0.75rem; color:#64748b; margin-bottom:10px;">Chọn loại xe để lưu:</div>
              <div style="display:flex; justify-content:center; align-items:center; gap:8px; margin-bottom:12px; flex-wrap:wrap;">
                <select id="unlistedTierSelect" style="padding:5px 8px; font-size:0.8rem; border-radius:6px; border:1px solid #cbd5e1; background:#fff;">
                  <option value="SCOOTER_AUTO">Tay ga</option>
                  <option value="MOTORBIKE_MANUAL">Xe số / Côn</option>
                  <option value="SEDAN">Sedan</option>
                  <option value="SUV">SUV / Bán tải</option>
                </select>
              </div>
              <button type="button" onclick="addAndSelectUnlistedVehicle('${escQ}')" style="background:#007aff; color:#fff; border:none; border-radius:8px; padding:7px 16px; font-size:0.8rem; font-weight:700; cursor:pointer;">
                Thêm "${safeQ}"
              </button>
            </div>
          `;
        } else {
          container.innerHTML = '<div style="padding:20px; text-align:center; color:#94a3b8; font-size:0.82rem;">Không tìm thấy xe phù hợp.</div>';
        }
        return;
      }

      container.innerHTML = list.map(v => {
        const globalIdx = VEHICLE_CATALOG.indexOf(v);
        const isSel = (globalIdx === selectedVehicleIndex);
        const icon = TIER_ICONS[v.tier] || TIER_ICONS.SCOOTER_AUTO;
        const hCm = Math.round(v.h_safe_m * 100);
        return `
          <div class="modal-veh-item ${isSel ? 'selected' : ''}" onclick="selectModalVehicle(${globalIdx})" id="modalVehItem_${globalIdx}">
            <div class="veh-item-left">
              <span class="veh-icon-badge" style="display:inline-flex;align-items:center;">${icon}</span>
              <span class="veh-model-name">${v.brand ? (v.brand + ' ' + v.model) : v.model}</span>
            </div>
            <div class="veh-badge-hsafe" style="display:inline-flex;align-items:center;gap:3px;">${IOS_ICONS.drop}<span>${hCm} cm</span></div>
          </div>
        `;
      }).join('');
    }

    const DEFAULT_TIER_CM = { SCOOTER_AUTO: 20, MOTORBIKE_MANUAL: 30, SEDAN: 25, SUV: 50 };

    async function registerNewCustomVehicle(nameStr, tier) {
      const cleanName = (nameStr || '').trim();
      if (!cleanName) {
        showFabToast('Vui lòng nhập tên xe.', 2500);
        return;
      }
      const chosenTier = tier || 'SCOOTER_AUTO';
      let hSafeM = (DEFAULT_TIER_CM[chosenTier] || 20) / 100.0;

      // Resolve clearance automatically from backend VehicleDatabase (no manual spec input)
      try {
        const resp = await requestApi(`/api/vehicles?q=${encodeURIComponent(cleanName)}&chosen_tier=${chosenTier}&tier=${chosenTier}`);
        if (resp.ok) {
          const data = await resp.json();
          if (data && typeof data.h_safe_m === 'number' && data.h_safe_m > 0) {
            hSafeM = data.h_safe_m;
          } else if (data && data.profile && typeof data.profile.h_safe_m === 'number' && data.profile.h_safe_m > 0) {
            hSafeM = data.profile.h_safe_m;
          }
        }
      } catch (err) {
        console.log("Server offline, using tier default clearance from DB:", err);
      }
      const cmVal = hSafeM * 100.0;

      const newVeh = {
        brand: "Tự nhập",
        model: cleanName,
        tier: chosenTier,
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

      showFabToast(`Đã thêm xe "${cleanName}" (${Math.round(cmVal)} cm).`, 3000);
    }

    async function addCustomVehicleFromBar() {
      const nameInp = document.getElementById('customVehNameInput');
      const searchInp = document.getElementById('modalVehicleSearch');
      const tierSel = document.getElementById('customVehTierSelect');
      const nameVal = (nameInp && nameInp.value.trim()) ? nameInp.value.trim() : (searchInp ? searchInp.value.trim() : '');
      const tierVal = tierSel ? tierSel.value : 'SCOOTER_AUTO';
      await registerNewCustomVehicle(nameVal, tierVal);
    }

    async function addAndSelectUnlistedVehicle(query) {
      const tierSelect = document.getElementById('unlistedTierSelect');
      const tier = tierSelect ? tierSelect.value : 'SCOOTER_AUTO';
      await registerNewCustomVehicle(query, tier);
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
      const icon = TIER_ICONS[activeVehicle.tier] || TIER_ICONS.SCOOTER_AUTO;
      const hCm = Math.round(activeVehicle.h_safe_m * 100);
      const iconEl = document.getElementById('currentVehIcon');
      const nameEl = document.getElementById('currentVehName');
      const specEl = document.getElementById('currentVehSpec');
      if (iconEl) iconEl.innerHTML = icon;
      if (nameEl) nameEl.innerText = `${activeVehicle.brand} ${activeVehicle.model}`;
      if (specEl) specEl.innerText = `(${hCm} cm)`;
    }

    let isLiveTimeMode = true;

    function getCurrentVnDateTime() {
      const parts = Object.fromEntries(new Intl.DateTimeFormat('en-GB', {
        timeZone:'Asia/Ho_Chi_Minh', year:'numeric', month:'2-digit', day:'2-digit',
        hour:'2-digit', minute:'2-digit', hourCycle:'h23'
      }).formatToParts(new Date()).map(p => [p.type, p.value]));
      return {
        dateStr: `${parts.year}-${parts.month}-${parts.day}`,
        timeStr: `${parts.hour}:${parts.minute}`,
      };
    }

    function onManualDateTimeChange() {
      isLiveTimeMode = false;
      executeRouting();
    }

    function setCurrentTime(skipRoute = false) {
      isLiveTimeMode = true;
      const { dateStr, timeStr } = getCurrentVnDateTime();
      const dateInput = document.getElementById('departureDateInput');
      const input = document.getElementById('departureTimeInput');
      if (dateInput) dateInput.value = dateStr;
      if (input) input.value = timeStr;
      if (!skipRoute) executeRouting();
    }

    function startLiveClockSync() {
      setInterval(() => {
        if (!isLiveTimeMode) return;
        const { dateStr, timeStr } = getCurrentVnDateTime();
        const dateInput = document.getElementById('departureDateInput');
        const timeInput = document.getElementById('departureTimeInput');
        if (!dateInput || !timeInput) return;
        if (dateInput.value !== dateStr || timeInput.value !== timeStr) {
          dateInput.value = dateStr;
          timeInput.value = timeStr;
        }
      }, 15000);
    }

    function escapeHtmlText(str) {
      return String(str || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }

    function normalizeViText(str) {
      return String(str || '')
        .toLowerCase()
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '')
        .replace(/đ/g, 'd');
    }

    function floodSeverityColor(depthCm, hSafeCm = 20) {
      const limitCm = Number.isFinite(hSafeCm) && hSafeCm > 0 ? hSafeCm : 20;
      if (depthCm >= Math.max(40, limitCm * 1.5)) return '#7f1d1d';
      if (depthCm >= limitCm) return '#ef4444';
      if (depthCm >= Math.max(5, limitCm * 0.5)) return '#f97316';
      if (depthCm >= 1) return '#eab308';
      return '#16a34a';
    }

    function floodSeverityLabelVi(depthCm) {
      if (depthCm >= 40) return 'Ngập rất sâu';
      if (depthCm >= 20) return 'Ngập sâu';
      if (depthCm >= 10) return 'Ngập trung bình';
      if (depthCm >= 1) return 'Ngập nhẹ';
      return 'Khô ráo';
    }

    function drawM5FloodMap(data) {
      cancelAnimationFrame(m5DrawFrame);
      if (!m5FloodMapLayerGroup) return;
      m5FloodMapLayerGroup.clearLayers();
      if (!m5FloodMapEnabled || !data || data.status !== 'OK') return;

      if (data.center) {
        L.circle([data.center.lat, data.center.lon], {
          radius: data.radius_m || 5000,
          color: '#2563eb',
          weight: 1.5,
          dashArray: '6, 6',
          fill: false,
          opacity: 0.4,
          interactive: false,
          renderer: m5FloodCanvasRenderer
        }).addTo(m5FloodMapLayerGroup);
      }

      const wf = data.weather_forecast || {};
      const isLive = wf.mode === 'live_open_meteo' || wf.mode === 'live_open_meteo_with_surge';
      const sourceLabel = isLive ? 'Open-Meteo Live' : 'Kịch bản M5';
      const hSafeCm = data.h_safe_cm != null ? data.h_safe_cm : 20;

      function addSegment(seg) {
        if (!seg.coords || seg.coords.length < 2) return;
        const color = floodSeverityColor(seg.depth_cm, hSafeCm);
        const poly = L.polyline(seg.coords, {
          renderer: m5FloodCanvasRenderer,
          color: color,
          weight: seg.depth_cm >= hSafeCm ? 5.5 : 4,
          opacity: 0.85,
          lineCap: 'round',
          lineJoin: 'round'
        }).addTo(m5FloodMapLayerGroup);

        const passBadge = seg.passable
          ? `<span style="color:#15803d;font-weight:700;">Đi được (< ${hSafeCm} cm)</span>`
          : `<span style="color:#dc2626;font-weight:700;">Vượt ngưỡng xe (≥ ${hSafeCm} cm)</span>`;
        const elevTxt = seg.elev_m != null ? `${seg.elev_m} m` : 'N/A';
        const infoHtml = `
          <div style="font-size:12px;line-height:1.45;min-width:190px;">
            <div style="font-weight:700;color:#0f172a;margin-bottom:2px;">${escapeHtmlText(seg.name)}</div>
            <div>Mức ngập: <strong style="color:${color};">${seg.depth_cm} cm</strong> (${floodSeverityLabelVi(seg.depth_cm)})</div>
            <div>Trạng thái: ${passBadge}</div>
            <div style="color:#64748b;font-size:11px;margin-top:2px;">Cao độ FABDEM: ${elevTxt} · Cách điểm xuất phát ${seg.distance_m} m</div>
            <div style="color:#64748b;font-size:11px;">Nguồn: ${sourceLabel} (${escapeHtmlText(data.date)} ${escapeHtmlText(data.time)})</div>
          </div>
        `;
        poly.bindPopup(infoHtml);
        poly.bindTooltip(`${seg.name}: ${seg.depth_cm} cm`, { sticky: true });
      }
      const segments = data.segments || [];
      let index = 0;
      function drawBatch() {
        const end = Math.min(index + 80, segments.length);
        while (index < end) addSegment(segments[index++]);
        if (index < segments.length) m5DrawFrame = requestAnimationFrame(drawBatch);
      }
      m5DrawFrame = requestAnimationFrame(drawBatch);
    }

    function isFloodCacheTimeCompatible(cachedDate, cachedTime, curDate, curTime) {
      if (!cachedDate || !curDate || cachedDate !== curDate) return false;
      if (!cachedTime || !curTime) return true;
      const toMin = (t) => {
        const parts = String(t).split(':');
        if (parts.length < 2) return NaN;
        return Number(parts[0]) * 60 + Number(parts[1]);
      };
      const m1 = toMin(cachedTime);
      const m2 = toMin(curTime);
      if (!Number.isFinite(m1) || !Number.isFinite(m2)) return false;
      return Math.abs(m1 - m2) <= 30;
    }

    function readCachedGpsFloodMap(hSafeM, dateVal, timeVal) {
      try {
        const raw = localStorage.getItem(FLOOD_CACHE_KEY);
        if (!raw) return null;
        const cached = JSON.parse(raw);
        if (!cached || !cached.data || cached.data.status !== 'OK') return null;
        if (!Number.isFinite(cached.lat) || !Number.isFinite(cached.lon) || !Number.isFinite(cached.savedAt)) return null;
        if (Date.now() - cached.savedAt >= FLOOD_CACHE_TTL_MS) return null;
        if (Math.abs(Number(cached.hSafeM ?? 0.2) - Number(hSafeM)) >= 0.001) return null;
        if (!isFloodCacheTimeCompatible(cached.dateVal, cached.timeVal, dateVal, timeVal)) return null;
        return cached;
      } catch (_) {
        return null;
      }
    }

    function writeCachedGpsFloodMap(entry) {
      if (!entry || !entry.data || entry.data.status !== 'OK') return;
      try {
        localStorage.setItem(FLOOD_CACHE_KEY, JSON.stringify({
          lat: Number(entry.lat),
          lon: Number(entry.lon),
          dateVal: entry.dateVal,
          timeVal: entry.timeVal,
          vehTier: entry.vehTier,
          hSafeM: Number(entry.hSafeM),
          savedAt: Date.now(),
          data: entry.data,
        }));
      } catch (_) {}
    }

    function applyFloodMapPayload(data, errorMessage = '') {
      // QĐ11: a failed or stale flood-map refresh must never read as "roads are dry".
      // Keep the last known flood layer and raise the DEGRADED_DATA banner instead.
      const ok = Boolean(data && data.status === 'OK');
      const wf = ok ? (data.weather_forecast || {}) : {};
      const degraded = !ok || wf.stale === true || ['STALE', 'UNAVAILABLE'].includes(String(wf.freshness || '').toUpperCase());
      if (ok) currentM5FloodMap = data;
      drawM5FloodMap(currentM5FloodMap);
      const floodDegNotice = document.getElementById('degradedNotice');
      if (floodDegNotice) {
        if (degraded) {
          const why = !ok ? (errorMessage || 'không tải được bản đồ ngập') : 'dự báo thời tiết/triều đã cũ';
          const kept = currentM5FloodMap ? 'đang giữ lớp ngập gần nhất' : 'chưa có lớp ngập nào';
          const degTextVi = `Cảnh báo DEGRADED_DATA: ${why} — ${kept}; không coi đường là khô, cần kiểm tra thực tế.`;
          floodDegNotice.dataset.viText = degTextVi;
          floodDegNotice.textContent = degTextVi;
          if (currentLang === 'en' && typeof translateDynamicNode === 'function') translateDynamicNode(floodDegNotice, degTextVi);
          floodDegNotice.hidden = false;
        } else if ((floodDegNotice.dataset.viText || '').includes('không coi đường là khô, cần kiểm tra thực tế')) {
          floodDegNotice.textContent = '';
          floodDegNotice.dataset.viText = '';
          floodDegNotice.hidden = true;
        }
      }
      const badge = document.getElementById('floodCountBadge');
      if (badge) badge.textContent = String(currentM5FloodMap?.summary?.flooded_named_streets ?? '—');
      const modal = document.getElementById('floodOverviewModal');
      const infoModal = document.getElementById('infoHubModal');
      if ((modal && modal.style.display === 'flex') || (infoModal && infoModal.style.display === 'flex')) {
        renderFloodOverviewList();
      }
    }

    function renderOriginOnlyMarker(lat, lon, opts = {}) {
      if (!map || !Number.isFinite(lat) || !Number.isFinite(lon)) return;
      if (startMarker) map.removeLayer(startMarker);
      const startIcon = L.divIcon({
        className: 'custom-pin',
        html: '<div style="width:24px; height:24px; background:#10b981; border:3px solid #fff; border-radius:50%; box-shadow:0 3px 8px rgba(0,0,0,0.3); display:flex; align-items:center; justify-content:center; color:#fff; font-size:11px; font-weight:700;">A</div>',
        iconSize: [24, 24],
        iconAnchor: [12, 12]
      });
      startMarker = L.marker([lat, lon], { icon: startIcon }).addTo(map);
      if (opts && opts.pan) {
        map.setView([lat, lon], Math.max(map.getZoom(), 14), { animate: true });
      }
    }

    function clearRouteDisplayForFloodOnly(originPlace = null, opts = {}) {
      if (isSimulating) stopDriveSimulation();
      for (const layer of [activeRouteLayer, altRouteLayer, routeLayer, floodCircle, hazardMarker, endMarker, ...(routeCalloutMarkers || [])]) {
        if (layer && map && map.hasLayer(layer)) map.removeLayer(layer);
      }
      if (hydroZonesLayerGroup) hydroZonesLayerGroup.clearLayers();
      activeRouteLayer = null;
      altRouteLayer = null;
      endMarker = null;
      routeCalloutMarkers = [];
      currentRouteList = [];
      const detailsEl = document.getElementById('routeDetails');
      if (detailsEl) detailsEl.hidden = true;
      const notice = document.getElementById('routingNotice');
      if (notice) { notice.textContent = ''; notice.hidden = true; }
      const degNotice = document.getElementById('degradedNotice');
      if (degNotice) { degNotice.textContent = ''; degNotice.hidden = true; }
      const provBadge = document.getElementById('routeProvenanceBadge');
      if (provBadge) { provBadge.textContent = ''; provBadge.hidden = true; }
      const tabsEl = document.getElementById('routeTabsContainer');
      if (tabsEl) { tabsEl.style.display = 'none'; tabsEl.innerHTML = ''; }
      const etaTimeEl = document.getElementById('etaTime');
      const etaDistEl = document.getElementById('etaDistance');
      if (etaTimeEl) {
        etaTimeEl.textContent = '';
        etaTimeEl.style.display = 'none';
      }
      if (etaDistEl) {
        etaDistEl.textContent = currentLang === 'en' ? 'Select destination' : 'Chọn điểm đến';
      }
      const simBtn = document.getElementById('btnSimulateDrive');
      if (simBtn) simBtn.disabled = true;
      if (originPlace && Number.isFinite(Number(originPlace.lat)) && Number.isFinite(Number(originPlace.lon))) {
        renderOriginOnlyMarker(Number(originPlace.lat), Number(originPlace.lon), opts);
      } else if (startMarker && map && map.hasLayer(startMarker)) {
        map.removeLayer(startMarker);
        startMarker = null;
      }
    }

    async function loadM5FloodMap5km({ lat, lon, dateVal, timeVal, vehTier, hSafeM, rainSurge = null, forceRefresh = false, saveGpsCache = false }) {
      const q = new URLSearchParams({
        lat: String(lat),
        lon: String(lon),
        radius_m: '5000',
        min_depth_cm: '1',
        max_segments: '1600',
        date: dateVal,
        time: timeVal,
        veh: vehTier,
        custom_h: String(hSafeM),
        live: 'auto'
      });
      if (forceRefresh) q.set('force_refresh', '1');
      if (rainSurge && rainSurge.intensity > 0) {
        q.set('rain_surge_mm_h', String(rainSurge.intensity));
        q.set('surge_pre_min', String(rainSurge.preMin || 30));
      }
      const key = q.toString();
      if (pendingM5Map?.key === key) return pendingM5Map.promise;
      pendingM5Map?.controller.abort();
      const controller = new AbortController();
      const cacheMeta = saveGpsCache ? { lat, lon, dateVal, timeVal, vehTier, hSafeM, saveGpsCache } : null;
      const promise = fetchM5Map(key, controller, forceRefresh, cacheMeta);
      pendingM5Map = { key, promise, controller };
      try {
        return await promise;
      } finally {
        if (pendingM5Map?.controller === controller) pendingM5Map = null;
      }
    }

    async function fetchM5Map(key, controller, forceRefresh, cacheMeta = null) {
      let resp, data, errorMessage;
      const timeout = setTimeout(() => controller.abort(), 20000);
      try {
        resp = await requestApi('/api/m5_flood_map?' + key, { cache: 'no-store', signal: controller.signal });
        if (!resp.ok) {
          errorMessage = `Máy chủ trả về HTTP ${resp.status}.`;
        } else {
          data = await resp.json();
          if (data?.status !== 'OK') {
            errorMessage = data?.error || data?.status || 'Phản hồi M5 không hợp lệ.';
          }
        }
      } catch (e) {
        console.log('M5 5km flood map unavailable:', e);
        errorMessage = resp ? 'Không đọc được phản hồi M5.' : 'Không kết nối được máy chủ M5.';
        if (controller.signal.aborted) errorMessage = currentLang === 'en' ? 'Request timed out. Tap refresh to retry.' : 'Quá thời gian chờ. Bấm làm mới để thử lại.';
      } finally {
        clearTimeout(timeout);
      }
      if (pendingM5Map?.controller !== controller) return null;
      applyFloodMapPayload(errorMessage ? null : data, errorMessage);
      if (!errorMessage && data?.status === 'OK' && cacheMeta?.saveGpsCache && !originIsManual) {
        writeCachedGpsFloodMap({ ...cacheMeta, data });
      }
      if (errorMessage && forceRefresh) showFabToast(errorMessage, 3500);
      return currentM5FloodMap;
    }

    function toggleM5FloodMapLayer() {
      m5FloodMapEnabled = !m5FloodMapEnabled;
      const btn = document.getElementById('m5FloodMapToggleBtn');
      if (btn) {
        btn.style.background = m5FloodMapEnabled ? '#eff6ff' : '#f1f5f9';
        btn.style.borderColor = m5FloodMapEnabled ? '#007aff' : '#cbd5e1';
        btn.style.color = m5FloodMapEnabled ? '#007aff' : '#64748b';
      }
      if (m5FloodMapEnabled) {
        if (currentM5FloodMap) drawM5FloodMap(currentM5FloodMap);
        showFabToast(currentLang === 'en' ? 'Flood layer enabled' : 'Đã bật lớp bản đồ ngập', 2000);
      } else {
        cancelAnimationFrame(m5DrawFrame);
        if (m5FloodMapLayerGroup) m5FloodMapLayerGroup.clearLayers();
        showFabToast(currentLang === 'en' ? 'Flood layer hidden' : 'Đã tắt lớp bản đồ ngập', 2000);
      }
    }

    function setFloodStreetFilter(mode) {
      m5StreetFilterMode = mode === 'all' ? 'all' : 'flooded';
      const b1 = document.getElementById('chipFilterFlooded');
      const b2 = document.getElementById('chipFilterAll');
      if (b1) b1.classList.toggle('active', m5StreetFilterMode === 'flooded');
      if (b2) b2.classList.toggle('active', m5StreetFilterMode === 'all');
      renderFloodOverviewList();
    }

    function refreshM5FloodMap(opts = false) {
      if (!map) return null;
      const forceRefresh = typeof opts === 'boolean' ? opts : Boolean(opts && opts.forceRefresh);
      const saveGpsCache = typeof opts === 'object' && opts !== null ? Boolean(opts.saveGpsCache) : false;
      const orig = document.getElementById('originSelect').value;
      const center = map.getCenter();
      const origin = selectedPlace('origin', orig);
      if (!origin && waitingForGPS && !forceRefresh) return null;
      const pA = origin || (userGPS.isReal ? userGPS : { lat: center.lat, lon: center.lng });
      const nowVn = getCurrentVnDateTime();
      const dateVal = (document.getElementById('departureDateInput') && document.getElementById('departureDateInput').value) || nowVn.dateStr;
      const timeVal = (document.getElementById('departureTimeInput') && document.getElementById('departureTimeInput').value) || nowVn.timeStr;
      const vehTier = activeVehicle ? activeVehicle.tier : 'SCOOTER_AUTO';
      const hSafeM = activeVehicle ? activeVehicle.h_safe_m : 0.20;
      return loadM5FloodMap5km({ lat: pA.lat, lon: pA.lon, dateVal, timeVal, vehTier, hSafeM, forceRefresh, saveGpsCache });
    }

    async function refreshM5FloodMapLive() {
      await refreshM5FloodMap(true);
      showFabToast(currentLang === 'en' ? 'Flood map updated' : 'Đã cập nhật bản đồ ngập', 2500);
    }

    function focusFloodStreetOnMap(street) {
      closeFloodOverviewModal();
      if (!street || street.focus_lat == null || street.focus_lon == null) return;
      map.setView([street.focus_lat, street.focus_lon], 16, { animate: true });
      if (m5FocusHighlightLayer && map.hasLayer(m5FocusHighlightLayer)) {
        map.removeLayer(m5FocusHighlightLayer);
      }
      const hSafeCm = currentM5FloodMap?.h_safe_cm ?? (activeVehicle ? Math.round(activeVehicle.h_safe_m * 100) : 20);
      const color = floodSeverityColor(street.max_depth_cm, hSafeCm);
      m5FocusHighlightLayer = L.circleMarker([street.focus_lat, street.focus_lon], {
        radius: 14,
        color: color,
        fillColor: color,
        fillOpacity: 0.25,
        weight: 3
      }).addTo(map);
      m5FocusHighlightLayer.bindPopup(
        `<strong>${escapeHtmlText(street.name)}</strong><br/>Mức ngập: <strong style="color:${color};">${street.max_depth_cm} cm</strong>`
      ).openPopup();
    }

    function renderFloodOverviewList() {
      const nowVn = getCurrentVnDateTime();
      const dateVal = (document.getElementById('departureDateInput') && document.getElementById('departureDateInput').value) || nowVn.dateStr;
      const timeVal = (document.getElementById('departureTimeInput') && document.getElementById('departureTimeInput').value) || nowVn.timeStr;
      const hydro = currentHydrologyData || computeClientHydrology(dateVal, timeVal);
      const hSafeCm = activeVehicle ? Math.round(activeVehicle.h_safe_m * 100) : 20;
      const isEn = currentLang === 'en';

      const listEl = document.getElementById('floodOverviewList');
      if (!listEl) return;

      if (currentM5FloodMap && Array.isArray(currentM5FloodMap.streets)) {
        const qRaw = (document.getElementById('floodStreetSearch')?.value || '').trim();
        const qNorm = normalizeViText(qRaw);
        const filtered = currentM5FloodMap.streets.filter(st => {
          if (m5StreetFilterMode === 'flooded' && st.max_depth_cm < 1.0) return false;
          if (qNorm && !normalizeViText(st.name).includes(qNorm)) return false;
          return true;
        });

        listEl.replaceChildren();
        if (!filtered.length) {
          listEl.textContent = m5StreetFilterMode === 'flooded'
            ? (isEn ? 'No flooded streets nearby.' : 'Không có tuyến đường nào bị ngập.')
            : (isEn ? 'No matching streets found.' : 'Không tìm thấy tuyến đường phù hợp.');
          return;
        }

        const slice = filtered.slice(0, 250);
        for (const st of slice) {
          const button = document.createElement('button');
          button.type = 'button';
          button.className = 'flood-row';
          button.dataset.blocked = String(!st.passable);

          const left = document.createElement('div');
          left.style.cssText = 'display:flex;flex-direction:column;align-items:flex-start;gap:2px;min-width:0;text-align:left;';
          const label = document.createElement('strong');
          label.textContent = st.name;
          const sub = document.createElement('small');
          sub.style.cssText = 'font-size:0.7rem;color:#64748b;font-weight:500;';
          const distStr = st.min_distance_m >= 1000 ? `${(st.min_distance_m / 1000).toFixed(1)} km` : `${st.min_distance_m} m`;
          sub.textContent = isEn ? `${distStr} away` : `Cách ${distStr}`;
          left.append(label, sub);

          const detail = document.createElement('span');
          const isDry = st.max_depth_cm < 1.0;
          detail.style.cssText = isDry
            ? 'background:#ecfdf5;color:#15803d;font-weight:700;white-space:nowrap;flex-shrink:0;'
            : `color:${floodSeverityColor(st.max_depth_cm, hSafeCm)};font-weight:700;white-space:nowrap;flex-shrink:0;`;
          detail.textContent = isDry ? (isEn ? 'Dry' : 'Khô') : `${st.max_depth_cm} cm`;

          button.append(left, detail);
          button.onclick = () => focusFloodStreetOnMap(st);
          listEl.append(button);
        }
        if (filtered.length > slice.length) {
          const note = document.createElement('div');
          note.style.cssText = 'font-size:0.72rem;color:#64748b;text-align:center;padding:6px;';
          note.textContent = isEn
            ? `Showing ${slice.length}/${filtered.length} streets — search to filter.`
            : `Hiển thị ${slice.length}/${filtered.length} đường — gõ tên để lọc.`;
          listEl.append(note);
        }
        return;
      }

      const now = Date.now(), ttl = BINH_THANH_GRAPH.overlay.ttl_s * 1000;
      const zones = hydro.zones.filter(z => z.depthCm > 0).map(z => ({...z, source:'Mô hình'}));
      for (const r of communitySnapshot) {
        const local = reportedHazardLayers.find(h => h.verified && Math.abs(h.lat-r.lat) < 0.00001 && Math.abs(h.lon-r.lon) < 0.00001);
        zones.push({...r, name:local?.street || (r.lat.toFixed(5) + ', ' + r.lon.toFixed(5)), source:'Đã xác thực'});
      }
      for (const h of reportedHazardLayers) {
        const age = now - h.when;
        if (h.type !== 'FLOOD' || age < 0 || age >= (h.verified ? ttl : 300000)) continue;
        if (h.verified && !h.offline) continue;
        zones.push({...h, name:h.street || h.name, source:h.verified ? 'Xác thực trên máy' : 'Chờ xác thực'});
      }
      listEl.replaceChildren();
      if (!zones.length) {
        listEl.textContent = currentLang === 'en' ? 'No active flood zones for selected time.' : 'Chưa có vùng ngập trong dữ liệu đã chọn.';
      }
      for (const z of zones) {
        const button = document.createElement('button');
        button.type = 'button'; button.className = 'flood-row';
        const label = document.createElement('strong'), detail = document.createElement('span');
        label.textContent = z.name;
        const depth = Math.round(z.depthCm);
        const vehName = activeVehicle ? activeVehicle.name : 'Xe';
        const diffCm = depth - hSafeCm;
        const isBlocked = depth >= Math.min(hSafeCm, 50);
        let detailVi = '';
        if (isBlocked) {
          detailVi = `Ngập ${depth}cm (+${diffCm}cm vs ${vehName} ${hSafeCm}cm) [NGUY HIỂM]`;
        } else {
          detailVi = `Ngập ${depth}cm (an toàn vs ${vehName} ${hSafeCm}cm) [LƯU THÔNG]`;
        }
        detail.textContent = currentLang === 'en'
          ? (isBlocked ? `Flooded ${depth}cm (+${diffCm}cm vs ${vehName} ${hSafeCm}cm) [DANGER]` : `Flooded ${depth}cm (safe vs ${vehName} ${hSafeCm}cm) [PASSABLE]`)
          : detailVi;
        if (currentLang === 'en') translateDynamicNode(label, z.name);
        button.dataset.blocked = String(isBlocked);
        button.append(label, detail);
        button.onclick = () => focusFloodZoneOnMap(z.lat, z.lon);
        listEl.append(button);
      }
    }


    function drawHydrology(hydro, limit) {
      hydroZonesLayerGroup.clearLayers();
      for (const [i, z] of hydro.zones.entries()) {
        if (z.depthCm <= 0) continue;
        const color = z.depthCm >= limit ? '#e5484d' : '#cb770a';
        L.circle([z.lat, z.lon], {radius: z.radiusM || 110, color, fillColor: color, fillOpacity: 0.18, weight: 1.5, interactive: false}).addTo(hydroZonesLayerGroup);
        const ids = i ? BINH_THANH_GRAPH.basin_edges[z.id] : null;
        const affected = ids ? ids.map(id => BINH_THANH_GRAPH.edges[id]) : BINH_THANH_GRAPH.edges.filter(e => e[7]);
        for (const e of affected) {
          const points = [BINH_THANH_GRAPH.nodes[e[0]], ...(e[6] || []), BINH_THANH_GRAPH.nodes[e[1]]];
          L.polyline(points, {color, weight:8, opacity:0.42, interactive:false}).addTo(hydroZonesLayerGroup);
        }
        const icon = L.divIcon({className:'hazard-badge', iconAnchor:[32,11],
          html:`<span style="display:inline-block;background:${color};color:white;padding:3px 8px;border-radius:12px;font-size:11px;font-weight:700;white-space:nowrap">Ngập ${z.depthCm} cm</span>`});
        L.marker([z.lat,z.lon], {icon, interactive:false}).addTo(hydroZonesLayerGroup);
      }
    }
    function showRouteDetails(route) {
      const panel = document.getElementById('routeDetails');
      const d = route.details;
      panel.hidden = !d;
      if (!d) return;
      const fmt = new Intl.NumberFormat('vi-VN', {maximumFractionDigits:1});
      const coverage = route.flood_coverage?.message_vi;
      const depth = route.hasFlood ? route.dynamicDepthCm : d.max_depth_cm;
      const depthText = coverage
        ? (depth > 0 ? `${fmt.format(depth)} cm trên các đoạn có dữ liệu` : 'Chưa xác định')
        : fmt.format(depth) + ' cm · thêm ' + fmt.format(d.water_delay_s) + ' giây';
      const signalS = Number(d.signal_s || 0);
      const waterS = Number(d.water_delay_s || 0);
      const totalS = Number(route.total_time_s || (signalS + waterS));
      const driveS = Math.max(0, totalS - signalS - waterS);
      const safeTot = Math.max(1, driveS + signalS + waterS);
      const pDrive = Math.round((driveS / safeTot) * 100);
      const pSig = Math.round((signalS / safeTot) * 100);
      const pWater = Math.max(0, 100 - pDrive - pSig);

      const entries = [
        ['Tách ETA', `Chạy xe ${fmt.format(driveS / 60)} phút (${Math.round(driveS)}s) + Chờ đèn ${fmt.format(signalS / 60)} phút (${Math.round(signalS)}s)${waterS > 0 ? ' + Cản nước ' + Math.round(waterS) + 's' : ''}`],
        ['Đèn tín hiệu', d.signal_count + ' nút · ' + fmt.format(signalS) + ' giây chờ'],
        ['Ngập trên tuyến', route.hasFlood ? fmt.format(depth) + ' cm · vượt ngưỡng' : depthText],
        ['Hầm / đường ngầm', d.underpasses.length ? d.underpasses.join(' · ') : '0 đoạn có nhãn OSM'],
        ['Cao độ FABDEM', d.terrain_edges
          ? fmt.format(d.terrain_min_m) + '–' + fmt.format(d.terrain_max_m) + ' m EGM2008 · ' + d.terrain_edges + '/' + d.edge_count + ' cạnh'
            + (d.terrain_edges < d.edge_count ? '. Chưa có dữ liệu cao độ cho đoạn này.' : '')
          : 'Chưa có dữ liệu cao độ cho đoạn này.'],
        ['Đoạn đường', d.edge_count + ' cạnh có hướng'],
        ['Khoảng cách đến nút đường', 'A · ' + route.snapA + ' m, B · ' + route.snapB + ' m']
      ];
      if (route.m5Safety) {
        const s = route.m5Safety;
        const rateTxt = (s.max_dh_dt_cm_per_min !== null && s.max_dh_dt_cm_per_min !== undefined)
          ? `dH/dt ${fmt.format(s.max_dh_dt_cm_per_min)} cm/phút`
          : 'dH/dt N/A';
        const bufTxt = (s.min_safety_buffer_s !== null && s.min_safety_buffer_s !== undefined)
          ? (s.min_safety_buffer_s <= 0 ? `Buffer ${Math.round(s.min_safety_buffer_s)}s <= 0 (PONR)` : `Buffer ${Math.round(s.min_safety_buffer_s / 60)} phút`)
          : 'Buffer > 2 giờ';
        const levelMap = { NONE: 'An toàn', WARNING: 'Cảnh báo', CRITICAL: 'Point of No Return' };
        entries.splice(3, 0, [
          'Đệm an toàn ngập',
          coverage && !['WARNING', 'CRITICAL'].includes(s.alert_level)
            ? 'Chưa xác định'
            : `${levelMap[s.alert_level] || s.alert_level} · ${rateTxt} · ${bufTxt}`
        ]);
      }
      const body = document.getElementById('routeMetrics');
      body.replaceChildren();
      const barWrap = document.createElement('div');
      barWrap.style.cssText = 'grid-column:1/-1;margin:2px 0 6px;';
      barWrap.innerHTML =
        `<div style="display:flex;height:7px;border-radius:99px;overflow:hidden;background:#e2e8f0;margin-bottom:4px">` +
          `<div style="width:${pDrive}%;background:#2563eb" title="Chạy xe"></div>` +
          `<div style="width:${pSig}%;background:#f59e0b" title="Chờ đèn đỏ"></div>` +
          `<div style="width:${pWater}%;background:#dc2626" title="Cản nước"></div>` +
        `</div>` +
        `<div style="display:flex;gap:8px;flex-wrap:wrap;font-size:0.68rem;color:#475569">` +
          `<span><b style="color:#2563eb">●</b> Chạy xe ${pDrive}%</span>` +
          `<span><b style="color:#d97706">●</b> Chờ đèn ${pSig}%</span>` +
          (waterS > 0 ? `<span><b style="color:#dc2626">●</b> Cản nước ${pWater}%</span>` : '') +
        `</div>`;
      body.append(barWrap);
      for (const [label, value] of entries) {
        const dt = document.createElement('dt'), dd = document.createElement('dd');
        dt.textContent = label; dd.textContent = value; body.append(dt, dd);
      }
    }


    function openFloodOverviewModal() {
      openInfoHubModal('flood');
    }

    function closeFloodOverviewModal() {
      closeInfoHubModal();
    }

    function focusFloodZoneOnMap(lat, lon) {
      closeFloodOverviewModal();
      map.setView([lat, lon], 16, {animate:true});
    }

    function showAllFloodZonesOnMap() {
      closeFloodOverviewModal();
      const groupPts = [];
      if (currentM5FloodMap && currentM5FloodMap.segments && currentM5FloodMap.segments.length) {
        currentM5FloodMap.segments.slice(0, 300).forEach(s => {
          if (s.coords && s.coords.length) groupPts.push(s.coords[0]);
        });
      }
      (currentHydrologyData?.zones || []).filter(z => z.depthCm > 0).forEach(z => groupPts.push([z.lat,z.lon]));
      communitySnapshot.forEach(h => groupPts.push([h.lat,h.lon]));
      reportedHazardLayers.filter(h => h.type === 'FLOOD' && Date.now() - h.when < (h.verified ? 7200000 : 300000))
        .forEach(h => groupPts.push([h.lat,h.lon]));
      if (groupPts.length > 0) {
        map.fitBounds(L.latLngBounds(groupPts), { padding: [55, 55] });
      }
    }

    function handleLogin(e) {
      e.preventDefault();
      const user = (currentAuthUser && currentAuthUser.username) || document.getElementById('usernameInput').value || '';
      if (user) document.getElementById('avatarBtn').title = `Tài khoản: ${user}`;
      document.getElementById('loginModal').style.display = 'none';

      updateCurrentVehicleDisplay();
      if (currentAuthUser) {
        const vehId = activeVehicle ? (activeVehicle.name || `${activeVehicle.brand || ''} ${activeVehicle.model || ''}`.trim()) : null;
        syncAccountPreferences({
          preferred_lang: currentLang,
          default_vehicle_id: vehId,
        });
      }
      executeRouting();
    }

    function openLogin() {
      updateAuthUI();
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

    // --- Account Authentication & Profile Sync (/api/v1/auth/* & /api/v1/me/*) ---
    let currentAuthUser = null;
    let currentAuthCanDev = false;
    let currentAuthSavedPlaces = [];
    let authModalMode = 'login';

    async function syncAccountPreferences(prefs) {
      if (!currentAuthUser) return;
      try {
        const resp = await requestApi('/api/v1/me/preferences', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'same-origin',
          body: JSON.stringify(prefs),
        });
        if (resp.ok) {
          const data = await resp.json();
          if (data && data.user) currentAuthUser = data.user;
        }
      } catch (e) {}
    }

    function renderSavedPlacesList() {
      const listEl = document.getElementById('authSavedPlacesList');
      if (!listEl) return;
      const isEn = currentLang === 'en';
      if (!currentAuthSavedPlaces || currentAuthSavedPlaces.length === 0) {
        listEl.innerHTML = `<div style="font-size:0.74rem; color:#64748b; padding:4px 2px;">${
          isEn
            ? 'No saved places yet. Pick an origin or destination and save it below.'
            : 'Chưa có địa điểm nào. Nhập tên rồi bấm Lưu để lưu Điểm đi / Điểm đến hiện tại.'
        }</div>`;
        return;
      }
      listEl.innerHTML = currentAuthSavedPlaces.map((p) => {
        const sub = p.address ? escapeHtmlText(p.address) : `${Number(p.latitude).toFixed(4)}, ${Number(p.longitude).toFixed(4)}`;
        return `
          <div style="display:flex; align-items:center; gap:6px; padding:6px 8px; border-radius:8px; background:#ffffff; border:1px solid #e2e8f0;">
            <span style="display:inline-flex; align-items:center; flex-shrink:0;">${IOS_ICONS.star}</span>
            <div style="min-width:0; flex:1;">
              <div style="font-size:0.78rem; font-weight:700; color:#0f172a; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${escapeHtmlText(p.label)}</div>
              <div style="font-size:0.69rem; color:#64748b; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${sub}</div>
            </div>
            <button type="button" onclick="useSavedPlace('origin', ${p.id})" title="${isEn ? 'Set as origin' : 'Đặt làm Điểm đi'}" style="background:#eff6ff; color:#007aff; border:1px solid #bfdbfe; border-radius:6px; padding:3px 6px; font-size:0.69rem; font-weight:700; cursor:pointer; flex-shrink:0;">${isEn ? 'From' : 'Đi'}</button>
            <button type="button" onclick="useSavedPlace('dest', ${p.id})" title="${isEn ? 'Set as destination' : 'Đặt làm Điểm đến'}" style="background:#fef2f2; color:#ff3b30; border:1px solid #fecaca; border-radius:6px; padding:3px 6px; font-size:0.69rem; font-weight:700; cursor:pointer; flex-shrink:0;">${isEn ? 'To' : 'Đến'}</button>
            <button type="button" onclick="deleteSavedPlace(${p.id})" title="${isEn ? 'Delete' : 'Xóa'}" style="background:none; border:none; color:#94a3b8; display:inline-flex; align-items:center; cursor:pointer; padding:3px; flex-shrink:0;">${IOS_ICONS.xmark}</button>
          </div>
        `;
      }).join('');
    }

    async function saveCurrentPlaceToAccount() {
      if (!currentAuthUser) return;
      const isEn = currentLang === 'en';
      const labelInp = document.getElementById('authSavePlaceLabel');
      const roleSel = document.getElementById('authSavePlaceRole');
      const label = (labelInp ? labelInp.value : '').trim();
      const role = roleSel ? roleSel.value : 'origin';
      if (!label) {
        showFabToast(isEn ? 'Enter a name (e.g. Home, Work).' : 'Hãy nhập tên địa điểm.', 2400);
        if (labelInp) labelInp.focus();
        return;
      }
      const key = document.getElementById(role === 'origin' ? 'originSelect' : 'destSelect')?.value || '';
      const place = selectedPlace(role, key);
      if (!place || typeof place.lat !== 'number' || typeof place.lon !== 'number') {
        showFabToast(
          isEn
            ? `Select a ${role === 'origin' ? 'origin' : 'destination'} first.`
            : `Hãy chọn ${role === 'origin' ? 'Điểm đi' : 'Điểm đến'} trước.`,
          2600
        );
        return;
      }
      try {
        const resp = await requestApi('/api/v1/me/places', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'same-origin',
          body: JSON.stringify({
            label,
            address: place.name || place.subtitle || '',
            latitude: place.lat,
            longitude: place.lon,
          }),
        });
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          showFabToast(err.detail || (isEn ? 'Could not save place.' : 'Không lưu được địa điểm.'), 2600);
          return;
        }
        const data = await resp.json();
        if (data && data.place) {
          currentAuthSavedPlaces = [data.place, ...currentAuthSavedPlaces];
        }
        if (labelInp) labelInp.value = '';
        renderSavedPlacesList();
        showFabToast(isEn ? `Saved "${label}".` : `Đã lưu "${label}".`, 2400);
      } catch (e) {
        showFabToast(isEn ? 'Network error while saving place.' : 'Lỗi mạng khi lưu địa điểm.', 2600);
      }
    }

    function useSavedPlace(role, placeId) {
      const item = currentAuthSavedPlaces.find(p => Number(p.id) === Number(placeId));
      if (!item) return;
      closeAuthModal();
      setMapPoint(role, Number(item.latitude), Number(item.longitude), item.label, item.address || '');
    }

    async function deleteSavedPlace(placeId) {
      if (!currentAuthUser) return;
      const isEn = currentLang === 'en';
      try {
        const resp = await requestApi(`/api/v1/me/places/${encodeURIComponent(placeId)}`, {
          method: 'DELETE',
          credentials: 'same-origin',
        });
        if (resp.ok) {
          currentAuthSavedPlaces = currentAuthSavedPlaces.filter(p => Number(p.id) !== Number(placeId));
          renderSavedPlacesList();
          showFabToast(isEn ? 'Removed saved place.' : 'Đã xóa địa điểm đã lưu.', 2000);
        }
      } catch (e) {}
    }

    function updateAuthUI() {
      const isEn = currentLang === 'en';
      const loggedOutView = document.getElementById('authLoggedOutView');
      const loggedInView = document.getElementById('authLoggedInView');
      const modalTitle = document.getElementById('authModalTitle');
      const tabLogin = document.getElementById('authTabLogin');
      const tabReg = document.getElementById('authTabRegister');
      const userLbl = document.getElementById('authUserLabel');
      const passLbl = document.getElementById('authPassLabel');
      const userInp = document.getElementById('authUsernameInput');
      const passInp = document.getElementById('authPasswordInput');
      const submitBtn = document.getElementById('authSubmitBtn');
      const cancelBtn = document.getElementById('authCancelBtn');
      const settingsBtn = document.getElementById('authOpenSettingsBtn');
      const logoutBtn = document.getElementById('authLogoutBtn');
      const devLink = document.getElementById('authDevPortalLink');
      const savedTitle = document.getElementById('authSavedPlacesTitle');
      const savePlaceInp = document.getElementById('authSavePlaceLabel');
      const savePlaceBtn = document.getElementById('authSavePlaceBtn');
      const savePlaceRole = document.getElementById('authSavePlaceRole');
      const settingsSignInBtn = document.getElementById('settingsSignInBtn');
      const settingsSignInLabel = document.getElementById('settingsSignInLabel');
      const settingsAccLoggedIn = document.getElementById('settingsAccountLoggedIn');
      const settingsAccName = document.getElementById('settingsAccountName');
      const settingsAccBtn = document.getElementById('settingsAccountActionBtn');

      if (tabLogin) tabLogin.textContent = isEn ? 'Sign in' : 'Đăng nhập';
      if (tabReg) tabReg.textContent = isEn ? 'Register' : 'Đăng ký';
      if (userLbl) userLbl.textContent = isEn ? 'Username' : 'Tên tài khoản';
      if (passLbl) passLbl.textContent = isEn ? 'Password' : 'Mật khẩu';
      if (userInp) userInp.placeholder = isEn ? 'e.g. nguyenvana' : 'Ví dụ: nguyenvana';
      if (passInp) {
        passInp.placeholder = isEn ? 'At least 6 characters...' : 'Ít nhất 6 ký tự...';
        passInp.autocomplete = authModalMode === 'register' ? 'new-password' : 'current-password';
      }
      if (cancelBtn) cancelBtn.textContent = isEn ? 'Close' : 'Đóng';
      if (submitBtn) {
        submitBtn.textContent = authModalMode === 'register'
          ? (isEn ? 'Create account' : 'Tạo tài khoản')
          : (isEn ? 'Sign in' : 'Đăng nhập');
      }
      if (settingsBtn) {
        const sp = settingsBtn.querySelector('span');
        if (sp) sp.textContent = isEn ? 'Vehicle settings' : 'Cài đặt xe';
      }
      if (logoutBtn) logoutBtn.textContent = isEn ? 'Sign out' : 'Đăng xuất';
      if (savedTitle) {
        const sp = savedTitle.querySelector('span');
        if (sp) sp.textContent = isEn ? 'Saved Places' : 'Địa điểm đã lưu';
      }
      if (savePlaceInp) savePlaceInp.placeholder = isEn ? 'Label (Home, Work...)' : 'Tên (Nhà, Công ty...)';
      if (savePlaceBtn) savePlaceBtn.title = isEn ? 'Save' : 'Lưu';
      if (savePlaceRole && savePlaceRole.options.length >= 2) {
        savePlaceRole.options[0].text = isEn ? 'Origin' : 'Điểm đi';
        savePlaceRole.options[1].text = isEn ? 'Destination' : 'Điểm đến';
      }
      if (modalTitle) {
        modalTitle.textContent = currentAuthUser
          ? (isEn ? 'Account' : 'Tài khoản')
          : (isEn ? 'Sign in' : 'Tài khoản');
      }
      if (settingsSignInBtn && settingsAccLoggedIn) {
        if (currentAuthUser && currentAuthUser.username) {
          settingsSignInBtn.style.display = 'none';
          settingsAccLoggedIn.style.display = 'block';
          if (settingsAccName) settingsAccName.textContent = currentAuthUser.username;
          if (settingsAccBtn) settingsAccBtn.textContent = isEn ? 'Account' : 'Tài khoản';
        } else {
          settingsSignInBtn.style.display = 'inline-flex';
          settingsSignInBtn.title = isEn ? 'Sign in / Register' : 'Đăng nhập / Đăng ký';
          if (settingsSignInLabel) settingsSignInLabel.textContent = isEn ? 'Sign in' : 'Đăng nhập';
          settingsAccLoggedIn.style.display = 'none';
        }
      }

      if (loggedOutView && loggedInView) {
        if (currentAuthUser) {
          loggedOutView.style.display = 'none';
          loggedInView.style.display = 'flex';
          const uname = String(currentAuthUser.username || '');
          const avatarEl = document.getElementById('authProfileAvatar');
          const nameEl = document.getElementById('authProfileName');
          const roleEl = document.getElementById('authProfileRole');
          if (avatarEl) avatarEl.textContent = uname.charAt(0).toUpperCase() || 'U';
          if (nameEl) nameEl.textContent = uname;
          if (roleEl) {
            const isDev = currentAuthUser.role === 'dev';
            roleEl.textContent = isDev
              ? (isEn ? 'Developer / Admin Role' : 'Vai trò Nhà phát triển (Dev)')
              : (isEn ? 'SmartRoute Member' : 'Thành viên SmartRoute');
          }
          if (devLink) {
            devLink.style.display = currentAuthCanDev ? 'block' : 'none';
            devLink.textContent = isEn ? 'Dev Console' : 'Dev Console';
          }
          renderSavedPlacesList();
        } else {
          loggedOutView.style.display = 'block';
          loggedInView.style.display = 'none';
        }
      }
    }

    function _clearAuthMessages() {
      const errBox = document.getElementById('authErrorBox');
      const okBox = document.getElementById('authSuccessBox');
      if (errBox) { errBox.style.display = 'none'; errBox.textContent = ''; }
      if (okBox) { okBox.style.display = 'none'; okBox.textContent = ''; }
    }

    function _showAuthError(msg) {
      const errBox = document.getElementById('authErrorBox');
      const okBox = document.getElementById('authSuccessBox');
      if (okBox) okBox.style.display = 'none';
      if (errBox) {
        errBox.textContent = msg;
        errBox.style.display = 'block';
      }
    }

    function switchAuthTab(mode) {
      authModalMode = mode === 'register' ? 'register' : 'login';
      const tabLogin = document.getElementById('authTabLogin');
      const tabReg = document.getElementById('authTabRegister');
      if (tabLogin) tabLogin.classList.toggle('active', authModalMode === 'login');
      if (tabReg) tabReg.classList.toggle('active', authModalMode === 'register');
      _clearAuthMessages();
      updateAuthUI();
    }

    function openAuthModal(mode = 'login') {
      const modal = document.getElementById('authModal');
      if (!modal) return;
      _clearAuthMessages();
      if (!currentAuthUser) {
        switchAuthTab(mode);
      } else {
        updateAuthUI();
      }
      modal.style.display = 'flex';
      if (!currentAuthUser) {
        setTimeout(() => {
          const inp = document.getElementById('authUsernameInput');
          if (inp) inp.focus();
        }, 60);
      }
    }

    function closeAuthModal() {
      const modal = document.getElementById('authModal');
      if (modal) modal.style.display = 'none';
    }

    function toggleAuthPasswordVisibility() {
      const inp = document.getElementById('authPasswordInput');
      const btn = document.getElementById('authTogglePassBtn');
      if (!inp) return;
      const isHidden = inp.type === 'password';
      inp.type = isHidden ? 'text' : 'password';
      if (btn) btn.innerHTML = isHidden ? IOS_ICONS.eyeSlash : IOS_ICONS.eye;
    }

    async function loadAuthSession(applyUserPrefs = true) {
      try {
        const resp = await requestApi('/api/v1/me', { credentials: 'same-origin' });
        if (!resp.ok) {
          currentAuthUser = null;
          currentAuthCanDev = false;
          currentAuthSavedPlaces = [];
          updateAuthUI();
          return;
        }
        const data = await resp.json();
        if (data && data.authenticated && data.user) {
          currentAuthUser = data.user;
          currentAuthCanDev = !!data.can_access_dev;
          currentAuthSavedPlaces = Array.isArray(data.saved_places) ? data.saved_places : [];
          const legacyUserInp = document.getElementById('usernameInput');
          if (legacyUserInp && data.user.username) legacyUserInp.value = data.user.username;

          if (applyUserPrefs) {
            if (data.user.default_vehicle_id && Array.isArray(VEHICLE_CATALOG)) {
              const targetVeh = String(data.user.default_vehicle_id).toLowerCase();
              const idx = VEHICLE_CATALOG.findIndex(v => {
                const nm = (v.name || `${v.brand || ''} ${v.model || ''}`.trim()).toLowerCase();
                return nm && nm === targetVeh;
              });
              if (idx >= 0 && idx !== selectedVehicleIndex) {
                selectedVehicleIndex = idx;
                activeVehicle = VEHICLE_CATALOG[idx];
                updateCurrentVehicleDisplay();
              }
            }
            if ((data.user.preferred_lang === 'vi' || data.user.preferred_lang === 'en') && data.user.preferred_lang !== currentLang) {
              applyLanguage(data.user.preferred_lang, false);
            }
          }
        } else {
          currentAuthUser = null;
          currentAuthCanDev = false;
          currentAuthSavedPlaces = [];
        }
      } catch (e) {
        currentAuthUser = null;
        currentAuthCanDev = false;
        currentAuthSavedPlaces = [];
      }
      updateAuthUI();
    }

    async function submitAuthForm(event) {
      event.preventDefault();
      _clearAuthMessages();
      const isEn = currentLang === 'en';
      const userInp = document.getElementById('authUsernameInput');
      const passInp = document.getElementById('authPasswordInput');
      const submitBtn = document.getElementById('authSubmitBtn');
      const username = (userInp ? userInp.value : '').trim();
      const password = passInp ? passInp.value : '';

      if (username.length < 3) {
        _showAuthError(isEn ? 'Username must be at least 3 characters.' : 'Tên tài khoản phải có ít nhất 3 ký tự.');
        return;
      }
      if (password.length < 6) {
        _showAuthError(isEn ? 'Password must be at least 6 characters.' : 'Mật khẩu phải có ít nhất 6 ký tự.');
        return;
      }

      const endpoint = authModalMode === 'register' ? '/api/v1/auth/register' : '/api/v1/auth/login';
      const payload = authModalMode === 'register'
        ? { username, password, preferred_lang: currentLang }
        : { username, password };

      if (submitBtn) submitBtn.disabled = true;
      try {
        const resp = await requestApi(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'same-origin',
          body: JSON.stringify(payload),
        });
        let data = {};
        try { data = await resp.json(); } catch (_) {}
        if (!resp.ok) {
          _showAuthError(data.detail || (isEn ? 'Authentication failed.' : 'Đăng nhập / đăng ký thất bại.'));
          return;
        }
        if (passInp) passInp.value = '';
        await loadAuthSession(true);
        closeAuthModal();
        const uname = (data.user && data.user.username) || username;
        showFabToast(
          authModalMode === 'register'
            ? (isEn ? `Registered & signed in: ${uname}` : `Đã tạo tài khoản: ${uname}`)
            : (isEn ? `Signed in: ${uname}` : `Đăng nhập thành công: ${uname}`),
          2600
        );
      } catch (err) {
        _showAuthError(isEn ? 'Network error while signing in.' : 'Lỗi kết nối máy chủ khi đăng nhập.');
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    }

    async function handleAuthLogout() {
      const isEn = currentLang === 'en';
      try {
        await requestApi('/api/v1/auth/logout', { method: 'POST', credentials: 'same-origin' });
      } catch (e) {}
      currentAuthUser = null;
      currentAuthCanDev = false;
      currentAuthSavedPlaces = [];
      const legacyUserInp = document.getElementById('usernameInput');
      if (legacyUserInp) legacyUserInp.value = '';
      updateAuthUI();
      closeAuthModal();
      showFabToast(isEn ? 'Signed out.' : 'Đã đăng xuất.', 2200);
    }

    function toggleTopPanel(forceCollapse = null) {
      const panel = document.getElementById('searchPanel');
      const btn = document.getElementById('topToggleBtn');
      if (!panel) return;
      if (forceCollapse === true) {
        panel.classList.add('collapsed');
      } else if (forceCollapse === false) {
        panel.classList.remove('collapsed');
      } else {
        panel.classList.toggle('collapsed');
      }
      const isCollapsed = panel.classList.contains('collapsed');
      if (btn) btn.setAttribute('aria-expanded', String(!isCollapsed));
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

    function fitRouteInView() {
      if (!activeRouteLayer || isSimulating || pickingRole) return;
      const size = map.getSize(), panel = document.getElementById('searchPanel').getBoundingClientRect();
      const bottom = document.getElementById('bottomCard').getBoundingClientRect().height + 24;
      const layers = altRouteLayer ? [activeRouteLayer, altRouteLayer] : [activeRouteLayer];
      const compact = size.x < 700;
      const x = compact ? 24 : Math.min(panel.right + 26, size.x * 0.5);
      const y = compact ? Math.min(panel.bottom + 16, size.y - bottom - 120) : 32;
      map.fitBounds(L.featureGroup(layers).getBounds(), {paddingTopLeft:[x,Math.max(16,y)],
        paddingBottomRight:[24,bottom], maxZoom:18, animate:false});
    }

    function updateSummaryText() {
      const origKey = (document.getElementById('originSelect') && document.getElementById('originSelect').value) || '';
      const destKey = (document.getElementById('destSelect') && document.getElementById('destSelect').value) || '';
      const origPlace = selectedPlace('origin', origKey);
      const destPlace = selectedPlace('dest', destKey);
      const origFull = origPlace ? localizedPlaceName(origKey, origPlace.name) : '';
      const destFull = destPlace ? localizedPlaceName(destKey, destPlace.name) : '';
      const oBox = document.getElementById('originSearchBox');
      const dBox = document.getElementById('destSearchBox');
      if (oBox && document.activeElement !== oBox) oBox.value = origFull;
      if (dBox && document.activeElement !== dBox) dBox.value = destFull;
      const origName = origFull ? origFull.split('(')[0].trim() : '';
      const destName = destFull ? destFull.split('(')[0].trim() : '';
      const summaryEl = document.getElementById('collapsedSummary');
      if (!summaryEl) return;
      if (origName && destName) {
        summaryEl.innerText = `${origName} → ${destName}`;
      } else if (origName) {
        summaryEl.innerText = origName;
      } else {
        summaryEl.innerText = currentLang === 'en' ? 'Flood map' : 'Bản đồ ngập';
      }
    }

    let activeRouteLayer = null;
    let altRouteLayer = null;
    let currentRouteList = [];
    let selectedRouteIndex = 0;
    let routeCalloutMarkers = [];
    let routingRequest = 0;
    let lastVerifiedFloodCount = 0;
    let routeServerSeen = false;
    let navigationHazards = [];
    let communitySnapshot = [];
    let m5PonrLayers = [];
    let pendingRainSurge = null;

    function clearM5PonrLayers() {
      m5PonrLayers.forEach(layer => {
        if (layer && map.hasLayer(layer)) map.removeLayer(layer);
      });
      m5PonrLayers = [];
    }

    function showNoRoute(message) {
      for (const layer of [activeRouteLayer, altRouteLayer, ...routeCalloutMarkers]) {
        if (layer) map.removeLayer(layer);
      }
      activeRouteLayer = altRouteLayer = null;
      routeCalloutMarkers = [];
      document.getElementById('routeDetails').hidden = true;
      currentRouteList = [];
      const notice = document.getElementById('routingNotice');
      notice.textContent = message;
      notice.hidden = false;
      const degNotice = document.getElementById('degradedNotice');
      if (degNotice) { degNotice.textContent = ''; degNotice.hidden = true; }
      const provBadge = document.getElementById('routeProvenanceBadge');
      if (provBadge) { provBadge.textContent = ''; provBadge.hidden = true; }
      const etaTimeEl = document.getElementById('etaTime');
      if (etaTimeEl) {
        etaTimeEl.style.display = '';
        etaTimeEl.textContent = 'Không có tuyến';
      }
      document.getElementById('etaDistance').textContent = '';
      document.getElementById('btnSimulateDrive').disabled = true;
    }

    function selectActiveRoute(idx) {
      if (!currentRouteList || currentRouteList.length <= idx) return;
      selectedRouteIndex = idx;
      const r = currentRouteList[idx];
      showRouteDetails(r);
      startMarker.setLatLng(r.coords[0]);
      endMarker.setLatLng(r.coords[r.coords.length - 1]);
      document.getElementById('btnSimulateDrive').disabled = r.hasFlood || r.coords.length < 2;

      // Provenance metadata retained on hidden badge for diagnostics/tests only (never shown to users)
      const provBadge = document.getElementById('routeProvenanceBadge');
      if (provBadge) {
        provBadge.dataset.engine = r.engine === 'osrm_citywide' ? 'OSRM citywide' : (r.engine === 'astar_browser' ? 'A* JS' : 'A* offline');
        provBadge.textContent = '';
        provBadge.hidden = true;
      }

      const degNotice = document.getElementById('degradedNotice');
      if (degNotice) {
        if (r.degraded || r.flood_coverage?.message_vi) {
          const degTextVi = r.flood_coverage?.message_vi || 'Cảnh báo DEGRADED_DATA: Dữ liệu ngập hiện có đã cũ hoặc thiếu — cần kiểm tra thực tế.';
          degNotice.dataset.viText = degTextVi;
          degNotice.textContent = degTextVi;
          if (currentLang === 'en') translateDynamicNode(degNotice, degTextVi);
          degNotice.hidden = false;
        } else {
          degNotice.textContent = '';
          degNotice.dataset.viText = '';
          degNotice.hidden = true;
        }
      }

      const notice = document.getElementById('routingNotice');
      if (r.hasFlood) {
        const floodNoticeVi = `Tuyến ngập ${r.dynamicDepthCm} cm, vượt mức an toàn của xe.`;
        notice.dataset.viText = floodNoticeVi;
        notice.textContent = floodNoticeVi;
        if (currentLang === 'en') translateDynamicNode(notice, floodNoticeVi);
        notice.hidden = false;
      } else {
        notice.textContent = '';
        notice.dataset.viText = '';
        notice.hidden = true;
      }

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
        const minUnit = currentLang === 'en' ? 'min' : 'phút';
        const drySuffix = r.hasFlood ? (currentLang === 'en' ? ' (dry)' : ' khi khô') : '';
        etaTimeEl.style.display = '';
        etaTimeEl.innerText = `${r.etaMinutes} ${minUnit}${drySuffix}`;
        etaTimeEl.style.color = r.hasFlood ? '#dc2626' : r.flood_coverage?.message_vi ? '#92400e' : '#059669';
      }
      if (etaDistEl) {
        etaDistEl.innerText = `• ${r.distKm} km`;
      }

      if (isSimulating) {
        stopDriveSimulation();
      }
    }

    """ + browser_router + """

    async function executeRouting(opts = {}) {
      const skipFloodMap = Boolean(opts && opts.skipFloodMap);
      const request = ++routingRequest;
      document.getElementById('routeDetails').hidden = true;
      if (isSimulating) stopDriveSimulation();
      currentRouteList = [];
      document.getElementById('btnSimulateDrive').disabled = true;
      const notice = document.getElementById('routingNotice');
      notice.hidden = true;
      const orig = document.getElementById('originSelect').value;
      const dest = document.getElementById('destSelect').value;
      const originPlace = selectedPlace('origin', orig);
      const destPlace = selectedPlace('dest', dest);
      if (!originPlace || !destPlace) {
        clearRouteDisplayForFloodOnly(originPlace, { pan: false });
        if (!skipFloodMap && typeof refreshM5FloodMap === 'function') refreshM5FloodMap();
        return;
      }
      const vehTier = activeVehicle ? activeVehicle.tier : 'SCOOTER_AUTO';
      const hSafeM = activeVehicle ? activeVehicle.h_safe_m : 0.20;
      const hSafeCm = Number((hSafeM * 100).toFixed(6));

      const nowVn = getCurrentVnDateTime();
      const dateVal = (document.getElementById('departureDateInput') && document.getElementById('departureDateInput').value) || nowVn.dateStr;
      const timeVal = (document.getElementById('departureTimeInput') && document.getElementById('departureTimeInput').value) || nowVn.timeStr;
      const timeParts = timeVal.split(':');
      const hour = parseInt(timeParts[0], 10);
      const minute = parseInt(timeParts[1] || '0', 10);

      currentHydrologyData = computeClientHydrology(dateVal, timeVal);
      const hydro = currentHydrologyData;
      const floodCount = document.getElementById('floodCountBadge');
      if (floodCount && !currentM5FloodMap) floodCount.textContent = hydro.activeZoneCount + communitySnapshot.length;

      updateSummaryText();

      if (activeRouteLayer) map.removeLayer(activeRouteLayer);
      if (altRouteLayer) map.removeLayer(altRouteLayer);
      if (routeLayer) map.removeLayer(routeLayer);
      if (floodCircle) map.removeLayer(floodCircle);
      if (hazardMarker) map.removeLayer(hazardMarker);
      if (hydroZonesLayerGroup) hydroZonesLayerGroup.clearLayers();
      if (startMarker) map.removeLayer(startMarker);
      if (endMarker) map.removeLayer(endMarker);
      if (routeCalloutMarkers && routeCalloutMarkers.length > 0) {
        routeCalloutMarkers.forEach(m => map.removeLayer(m));
        routeCalloutMarkers = [];
      }
      activeRouteLayer = null;
      altRouteLayer = null;

      const pA = originPlace;
      const pB = destPlace;
      const inLocalGraph = snapToGraphNode(pA.lat, pA.lon, vehTier) >= 0 && snapToGraphNode(pB.lat, pB.lon, vehTier, true) >= 0;
      if (inLocalGraph) {
        drawHydrology(hydro, Math.min(hSafeCm, BINH_THANH_GRAPH.flood.universal_limit_m * 100));
      }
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
      const surgeForThisRoute = pendingRainSurge;
      pendingRainSurge = null;
      if (!surgeForThisRoute) clearM5PonrLayers();
      // Scan per-road flood depths in a 5 km radius concurrently whenever time/origin changes (skipped during active trip start)
      if (!skipFloodMap) {
        loadM5FloodMap5km({
          lat: pA.lat,
          lon: pA.lon,
          dateVal,
          timeVal,
          vehTier,
          hSafeM,
          rainSurge: surgeForThisRoute,
          saveGpsCache: !originIsManual && Boolean(userGPS?.isReal),
        });
      }
      try {
        const query = new URLSearchParams({orig, dest, veh: vehTier, tier: vehTier, custom_h: hSafeM, date: dateVal, time: timeVal, client_graph: '1', alternatives: '1', alpha: currentAlphaMode(), m5_overlay: '1'});
        if (orig === 'map') { query.set('orig_lat', pA.lat); query.set('orig_lon', pA.lon); }
        if (dest === 'map') { query.set('dest_lat', pB.lat); query.set('dest_lon', pB.lon); }
        if (surgeForThisRoute && surgeForThisRoute.intensity > 0) {
          query.set('rain_surge_mm_h', String(surgeForThisRoute.intensity));
          query.set('surge_pre_min', String(surgeForThisRoute.preMin || 30));
        }
        const resp = await requestApi('/api/route?' + query, {cache: 'no-store'});
        if (resp.ok) {
          data = await resp.json();
        }
      } catch (e) {
        console.log('Server API offline, using browser A*:', e);
      }

      if (request !== routingRequest) return;
      if (!data && !inLocalGraph) {
        showNoRoute('Bản đồ ngoại tuyến chỉ có mạng đường Bình Thạnh. Hãy kết nối máy chủ để tìm tuyến ngoài phạm vi này.');
        map.setView([10.8118, 106.7160], 14, {animate: false});
        return;
      }
      const now = Date.now();
      const {overlay} = BINH_THANH_GRAPH;
      const localFloods = reportedHazardLayers.filter(h => h.verified && h.type === 'FLOOD'
        && now >= h.when && now - h.when < overlay.ttl_s * 1000);
      floodCount.textContent = hydro.activeZoneCount + communitySnapshot.length + localFloods.filter(h => h.offline).length;
      if ((!data && routeServerSeen) || ((!data || data.verified_flood_count == null)
          && (lastVerifiedFloodCount || localFloods.some(h => !h.offline)))) {
        showNoRoute('Chưa thể kiểm tra các báo cáo ngập với máy chủ. Hãy tìm đường lại.');
        return;
      }
      if (data) {
        routeServerSeen = true;
        lastVerifiedFloodCount = data.verified_flood_count || 0;
        communitySnapshot = data.verified_floods || [];
        renderVerifiedFloodOverlays(communitySnapshot);
        floodCount.textContent = hydro.activeZoneCount + communitySnapshot.length + localFloods.filter(h => h.offline).length;
        if (data.status === 'NO_SAFE_ROUTE' || data.status === 'INVALID_INPUT') {
          showNoRoute(data.status === 'INVALID_INPUT' ? 'Điểm hoặc thời gian khởi hành không hợp lệ.'
            : 'Không tìm được tuyến phù hợp với ngưỡng ngập của xe.');
          drawMultimodalPlan(data.multimodal);
          return;
        }
      }
      const floodDepthCm = hydro.primaryDepthCm;
      const forecastZones = hydro.zones.slice(1).filter(z => z.depthCm > 0).map(z => ({...z, basinId:z.id}));
      const offlineReports = localFloods.filter(h => h.offline).map(h => ({
        ...h, radiusM:80, depthCm:h.depthCm * Math.exp(-overlay.decay_per_min * (now - h.when) / 60000)
      }));
      const reports = [...(data?.verified_floods || []), ...offlineReports];
      const validServerRoute = ['astar_offline', 'osrm_citywide'].includes(data?.engine)
        && ['OK', 'DEGRADED_DATA'].includes(data.status) && data.coords?.length
        && Number.isFinite(data.total_time_s) && Number.isFinite(data.distance_m);
      let result, engine, message;
      const isDegraded = data?.status === 'DEGRADED_DATA';
      if (validServerRoute && !offlineReports.length) {
        result = data;
        engine = data.engine;
        if (engine === 'osrm_citywide') {
          message = 'OSRM citywide · Tuyến ô tô tham khảo ngoài vùng đồ thị A* Bình Thạnh (không thay thế kiểm chứng ngập cục bộ).';
        } else {
          message = 'A* offline · Tính theo giờ khởi hành và các báo cáo đang có hiệu lực.';
        }
        if (isDegraded) {
          const codes = (data.reason_codes || []).join(', ');
          message += ` [DEGRADED_DATA: dữ liệu ngập cũ hoặc thiếu${codes ? ' — ' + codes : ''}; không coi đường là khô]`;
        }
        if (data.alpha_mode) {
          const modeVi = {SAFE: 'An toàn', BALANCED: 'Cân bằng', URGENT: 'Gấp', TIME_ONLY: 'Nhanh nhất'}[data.alpha_mode] || data.alpha_mode;
          message += ` · Chế độ ${modeVi} (α = ${Number(data.alpha).toFixed(2)})`;
        }
      } else {
        if (data && lastVerifiedFloodCount !== (data.verified_floods || []).length) {
          showNoRoute('Chưa nhận đủ vị trí ngập đã xác thực để tính tuyến.');
          return;
        }
        result = browserRoutes(pA, pB, vehTier, hSafeCm, hour + minute / 60, floodDepthCm, [...reports, ...forecastZones]);
        engine = 'astar_browser';
        message = data ? 'A* JS · Đã tính trên máy với dữ liệu ngập hiện có.'
                       : 'A* JS · Dùng báo cáo trên thiết bị và kịch bản ngập mô phỏng.';
      }
      if (!result) {
        showNoRoute('Không tìm được tuyến phù hợp với ngưỡng ngập và đường xe được phép đi.');
        return;
      }
      if (result.max_depth_m > 0) message += ` Có đoạn ngập ${Math.round(result.max_depth_m * 100)} cm.`;
      if (!result.distance_m) message = 'Điểm đi và điểm đến cùng một nút đường.';
      if (data && data.hydrology && data.hydrology.effective_drainage_mm_h !== undefined) {
        hydro.effectiveDrainageMmH = data.hydrology.effective_drainage_mm_h;
        hydro.drainageModel = data.hydrology.drainage_model || hydro.drainageModel;
      }
      function displayRoute(route, title, m5Safety = null) {
        return {engine, degraded:(route.status || data?.status) === 'DEGRADED_DATA', flood_coverage:route.flood_coverage,
                title, coords:route.coords, edges:route.edges || [], arrival_times:route.arrival_times || [],
                total_time_s:route.total_time_s, distance_m:route.distance_m,
                etaMinutes:route.eta_minutes, distKm:(route.distance_m / 1000).toFixed(1),
                details:route.details, m5Safety:m5Safety || route.m5_safety || null,
                snapA:Math.round(calculateDistanceM(pA.lat, pA.lon, ...route.coords[0])),
                snapB:Math.round(calculateDistanceM(pB.lat, pB.lon, ...route.coords[route.coords.length - 1])),
                hasFlood:!!route.blocked, dynamicDepthCm:Math.round(route.depth_cm || 0), notice:message};
      }
      currentRouteList = [displayRoute(result, 'Nhanh nhất', result.m5_safety || null)];
      if (result.comparison) {
        currentRouteList.push(displayRoute(result.comparison,
          result.comparison.blocked ? 'So sánh khi khô' : 'Tuyến thay thế'));
      }
      navigationHazards = [
        ...hydro.zones.filter(z => z.depthCm > 0),
        ...reports.map((r,i) => ({...r, id:'report_' + i, name:'ngập nước'})),
        ...reportedHazardLayers.filter(h => h.type !== 'FLOOD' && h.verified && now - h.when < overlay.ttl_s * 1000)
      ];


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

      fitRouteInView();

      // Render Apple Maps Style Speech Bubble Callouts anchored directly on the roads
      if (currentRouteList.length > 1) {
        currentRouteList.forEach((r, i) => {
          if (!r.coords || r.coords.length < 2) return;
          // Choose appropriate point on the route
          const targetFraction = (i === 0) ? 0.45 : 0.55;
          const posIdx = Math.floor(r.coords.length * targetFraction);
          const pos = r.coords[posIdx] || r.coords[Math.floor(r.coords.length / 2)];
          
          const tagText = r.hasFlood
            ? (currentLang === 'en' ? `Dry · Flood ${r.dynamicDepthCm} cm` : `Khi khô · Ngập ${r.dynamicDepthCm} cm`)
            : (currentLang === 'en' ? (r.title === 'Tuyến thay thế' ? 'Alternative' : (r.title === 'So sánh khi khô' ? 'Dry baseline' : 'Fastest route')) : r.title);
          const minUnit = currentLang === 'en' ? 'min' : 'phút';
          const calloutIcon = L.divIcon({
            className: 'apple-callout-wrapper',
            html: `
              <div class="apple-callout-badge ${i === 0 ? 'active' : ''} ${r.hasFlood ? 'danger' : ''}" id="appleCallout_${i}" onclick="selectActiveRoute(${i})">
                <div class="apple-callout-time">${r.etaMinutes} ${minUnit}</div>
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

    let verifiedFloodLayerGroup = null;
    function renderVerifiedFloodOverlays(floodList) {
      if (!map) return;
      if (!verifiedFloodLayerGroup) {
        verifiedFloodLayerGroup = L.layerGroup().addTo(map);
      }
      verifiedFloodLayerGroup.clearLayers();
      if (!Array.isArray(floodList) || floodList.length === 0) return;
      const isEn = currentLang === 'en';
      floodList.forEach(f => {
        if (f.lat == null || f.lon == null) return;
        const cm = Math.round(Number(f.depthCm || 0));
        const rad = Number(f.radiusM || 80);
        const color = cm >= 30 ? '#dc2626' : (cm >= 15 ? '#ea580c' : '#2563eb');
        L.circle([f.lat, f.lon], {
          radius: rad,
          color: color,
          fillColor: color,
          fillOpacity: 0.24,
          weight: 2,
          dashArray: '5, 4',
        }).addTo(verifiedFloodLayerGroup);
        const badgeIcon = L.divIcon({
          className: '',
          html: `<div style="background:${color}; color:#fff; font-size:0.7rem; font-weight:700; padding:2px 7px; border-radius:999px; white-space:nowrap; display:inline-flex; align-items:center; gap:3px; box-shadow:0 2px 6px rgba(0,0,0,0.28); border:1.5px solid #fff;">${IOS_ICONS.drop}<span>${cm} cm</span></div>`,
          iconSize: [74, 22],
          iconAnchor: [37, 11],
        });
        const label = isEn
          ? `Verified flood: ~${cm} cm`
          : `Điểm ngập: ~${cm} cm`;
        L.marker([f.lat, f.lon], { icon: badgeIcon, zIndexOffset: 450 })
          .bindPopup(label)
          .addTo(verifiedFloodLayerGroup);
      });
    }

    // ==========================================
    // MODULE: SIMULATION & PHONE VIBRATION (HAPTIC)
    // ==========================================
    function calculateDistanceM(lat1, lon1, lat2, lon2) {
      const R = BINH_THANH_GRAPH.earth_radius_m;
      const dLat = (lat2 - lat1) * Math.PI / 180;
      const dLon = (lon2 - lon1) * Math.PI / 180;
      const a = Math.sin(dLat/2) * Math.sin(dLat/2) +
                Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
                Math.sin(dLon/2) * Math.sin(dLon/2);
      const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
      return R * c;
    }

    function detectMobilePlatform() {
      const ua = navigator.userAgent || '';
      const plat = navigator.platform || '';
      const touch = navigator.maxTouchPoints || 0;
      if (/iphone|ipad|ipod/i.test(ua) || (plat === 'MacIntel' && touch > 1)) return 'ios';
      if (/android/i.test(ua)) return 'android';
      return 'desktop';
    }

    function prewarmSpeechVoices() {
      if (!('speechSynthesis' in window)) return;
      try {
        prewarmedVoices = window.speechSynthesis.getVoices() || [];
        if (window.speechSynthesis.onvoiceschanged !== undefined) {
          window.speechSynthesis.onvoiceschanged = () => {
            prewarmedVoices = window.speechSynthesis.getVoices() || [];
          };
        }
      } catch (e) {
        console.log('Voice prewarm error:', e);
      }
    }

    function selectVietnameseVoice() {
      if (!('speechSynthesis' in window)) return null;
      const voices = prewarmedVoices.length ? prewarmedVoices : (window.speechSynthesis.getVoices() || []);
      const viVoices = voices.filter(v => (v.lang || '').toLowerCase().startsWith('vi'));
      if (!viVoices.length) return null;
      const priority = ['linh', 'hoaimy', 'namminh', 'an', 'google', 'siri', 'apple', 'vi-vn'];
      for (const kw of priority) {
        const hit = viVoices.find(v => (v.name + ' ' + v.lang).toLowerCase().includes(kw));
        if (hit) return hit;
      }
      return viVoices[0];
    }

    // Must run synchronously inside click/tap handler before any await so Safari iOS unlocks audio/TTS
    function unlockMobileAudioAndSpeech() {
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (AudioCtx) {
          if (!sharedAudioCtx) sharedAudioCtx = new AudioCtx();
          if (sharedAudioCtx.state === 'suspended') sharedAudioCtx.resume();
          const osc = sharedAudioCtx.createOscillator();
          const gain = sharedAudioCtx.createGain();
          gain.gain.setValueAtTime(0.0001, sharedAudioCtx.currentTime);
          osc.connect(gain);
          gain.connect(sharedAudioCtx.destination);
          osc.start();
          osc.stop(sharedAudioCtx.currentTime + 0.02);
        }
      } catch (e) {
        console.log('Web Audio unlock skipped:', e);
      }
      if ('speechSynthesis' in window && !audioUnlocked) {
        try {
          prewarmSpeechVoices();
          const primer = new SpeechSynthesisUtterance('');
          primer.volume = 0;
          primer.lang = currentLang === 'en' ? 'en-US' : 'vi-VN';
          window.speechSynthesis.speak(primer);
        } catch (e) {
          console.log('SpeechSynthesis unlock skipped:', e);
        }
      }
      audioUnlocked = true;
    }

    function playBeepSound(isCritical = false) {
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return;
        if (!sharedAudioCtx) sharedAudioCtx = new AudioCtx();
        if (sharedAudioCtx.state === 'suspended') sharedAudioCtx.resume();
        const now = sharedAudioCtx.currentTime;
        const pulses = isCritical ? 2 : 1;
        for (let p = 0; p < pulses; p++) {
          const t0 = now + p * 0.24;
          const osc = sharedAudioCtx.createOscillator();
          const gain = sharedAudioCtx.createGain();
          osc.connect(gain);
          gain.connect(sharedAudioCtx.destination);
          osc.type = isCritical ? 'triangle' : 'sine';
          osc.frequency.setValueAtTime(isCritical ? 960 : 880, t0);
          osc.frequency.exponentialRampToValueAtTime(isCritical ? 520 : 440, t0 + 0.18);
          gain.gain.setValueAtTime(0.26, t0);
          gain.gain.exponentialRampToValueAtTime(0.01, t0 + 0.21);
          osc.start(t0);
          osc.stop(t0 + 0.21);
        }
      } catch (e) {
        console.log('Web Audio Context not allowed yet:', e);
      }
    }

    function triggerVisualFlash(isCritical = false) {
      const overlay = document.getElementById('iosVisualFlashOverlay');
      if (!overlay) return;
      overlay.classList.remove('flash-critical', 'flash-warning');
      void overlay.offsetWidth;
      overlay.classList.add(isCritical ? 'flash-critical' : 'flash-warning');
    }

    function triggerPlatformFeedback(isCritical = false) {
      const platform = detectMobilePlatform();
      if (platform !== 'ios' && 'vibrate' in navigator) {
        try {
          navigator.vibrate(isCritical ? [500, 120, 500, 120, 700] : [400, 150, 400, 150, 600]);
        } catch (e) {
          console.log('Vibration error:', e);
        }
      }
      playBeepSound(isCritical);
      if (platform === 'ios' || isCritical) {
        triggerVisualFlash(isCritical);
      }
    }

    function speakNavigationAlert(text) {
      if (!('speechSynthesis' in window) || !text) return;
      try {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(text);
        if (currentLang === 'en') {
          utterance.lang = 'en-US';
        } else {
          utterance.lang = 'vi-VN';
          const viVoice = selectVietnameseVoice();
          if (viVoice) utterance.voice = viVoice;
        }
        utterance.rate = 1.04;
        window.speechSynthesis.speak(utterance);
      } catch (e) {
        console.log('Speech synthesis error:', e);
      }
    }

    function triggerHapticAndVoiceAlert(distM, depthCm, hazardName, opts = {}) {
      const roundedM = Math.max(1, Math.round(Number(distM) || 0));
      const isCritical = !!opts.isCritical;
      const platform = detectMobilePlatform();

      // 1-2. Cross-platform Vibration (Android) or Visual Flash + Web Audio Beep (iOS/Critical)
      triggerPlatformFeedback(isCritical);

      // 3. Voice Speech synthesizer with natural Vietnamese voice selection
      const defaultVoiceText = currentLang === 'en'
        ? `Warning! ${roundedM} meters ahead, ${hazardName}, depth ${depthCm} centimeters. Please slow down or reroute!`
        : `Cảnh báo! Phía trước ${roundedM} mét có điểm ${hazardName} sâu ${depthCm} xăng-ti-mét. Vui lòng giảm tốc độ hoặc chuyển hướng!`;
      speakNavigationAlert(opts.customVoice || defaultVoiceText);

      // 4. Visual Alert Banner matching exact distance
      const banner = document.getElementById('hapticAlertBanner');
      const titleEl = document.getElementById('hapticAlertTitle');
      const sub = document.getElementById('hapticAlertSub');
      const feedbackVi = platform === 'ios' ? 'Nháy màn hình & phát âm thanh iOS' : 'Thiết bị đang rung & phát giọng nói';
      const feedbackEn = platform === 'ios' ? 'Visual flash & iOS audio alert' : 'Vibrating & playing voice alert';
      if (titleEl) {
        titleEl.textContent = opts.customTitle || (
          isCritical
            ? (currentLang === 'en' ? `CRITICAL HAZARD · ${roundedM}M AHEAD` : `CẢNH BÁO KHẨN CẤP · ${roundedM}M`)
            : (currentLang === 'en' ? `FLOOD WARNING · ${roundedM}M AHEAD` : `CẢNH BÁO TIẾP CẬN NGẬP · ${roundedM}M`)
        );
      }
      if (banner && sub) {
        banner.style.background = isCritical ? '#dc2626' : '#d97706';
        sub.innerHTML = opts.customSub || (currentLang === 'en'
          ? `Ahead <b>${roundedM} m</b>: <b>${hazardName} (${depthCm} cm)</b>! ${feedbackEn}.`
          : `Phía trước <b>${roundedM} mét</b> có điểm <b>${hazardName} (${depthCm} cm)</b>! ${feedbackVi}.`);
        banner.style.display = 'flex';
      }
    }

    function dismissHapticAlert() {
      const banner = document.getElementById('hapticAlertBanner');
      if (banner) banner.style.display = 'none';
      const overlay = document.getElementById('iosVisualFlashOverlay');
      if (overlay) overlay.classList.remove('flash-critical', 'flash-warning');
    }

    async function toggleDriveSimulation() {
      unlockMobileAudioAndSpeech();
      if (isSimulating) {
        stopDriveSimulation();
        return;
      }
      // Another browser may have confirmed a flood since this route was drawn.
      const priorIndex = selectedRouteIndex;
      const prior = currentRouteList[priorIndex];
      if (!prior || prior.hasFlood || prior.coords.length < 2) return;
      const request = routingRequest + 1;
      await executeRouting({ skipFloodMap: true });
      if (request !== routingRequest || !currentRouteList.length) return;
      if (priorIndex > 0) {
        const next = currentRouteList[priorIndex];
        if (!next || next.hasFlood || JSON.stringify(next.coords) !== JSON.stringify(prior.coords)) {
          const notice = document.getElementById('routingNotice');
          notice.textContent = 'Tuyến thay thế đã thay đổi. Hãy chọn lại tuyến.';
          notice.hidden = false;
          return;
        }
        selectActiveRoute(priorIndex);
      }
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
      if (!activeR || activeR.hasFlood || !activeR.coords || activeR.coords.length < 2) return;

      isSimulating = true;
      simCurrentStep = 0;
      alertedHazards.clear();
      dismissHapticAlert();

      const btn = document.getElementById('btnSimulateDrive');
      const lbl = document.getElementById('simLabel');
      const iconEl = document.getElementById('simActionIcon');
      if (btn) {
        btn.classList.add('running');
        btn.title = I18N_UI[currentLang].stopNav;
        btn.setAttribute('aria-label', I18N_UI[currentLang].stopNav);
      }
      if (iconEl) iconEl.innerHTML = IOS_ICONS.stop;
      if (lbl) lbl.innerText = I18N_UI[currentLang].stopNav;
      const demoPill = document.getElementById('demoControlPill');
      if (demoPill) demoPill.style.display = 'flex';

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

      const hazardsToMonitor = navigationHazards;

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
            const triggerDist = Math.max(150, (h.radiusM || 85) + 45);
            if (dist <= triggerDist) {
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
      const iconEl = document.getElementById('simActionIcon');
      if (btn) {
        btn.classList.remove('running');
        btn.title = I18N_UI[currentLang].startNav;
        btn.setAttribute('aria-label', I18N_UI[currentLang].startNav);
      }
      if (iconEl) iconEl.innerHTML = IOS_ICONS.play;
      if (lbl) lbl.innerText = I18N_UI[currentLang].startNav;
      const demoPill = document.getElementById('demoControlPill');
      if (demoPill) demoPill.style.display = 'none';
    }

    async function injectSuddenRain() {
      if (!isSimulating || !currentRouteList || currentRouteList.length === 0) return;
      const activeR = currentRouteList[selectedRouteIndex];
      if (!activeR || !activeR.coords || activeR.coords.length <= simCurrentStep + 2) return;

      const nowVn = getCurrentVnDateTime();
      const dateVal = (document.getElementById('departureDateInput') && document.getElementById('departureDateInput').value) || nowVn.dateStr;
      const timeVal = (document.getElementById('departureTimeInput') && document.getElementById('departureTimeInput').value) || nowVn.timeStr;
      const orig = document.getElementById('originSelect').value;
      const dest = document.getElementById('destSelect').value;
      if (!selectedPlace('origin', orig) || !selectedPlace('dest', dest)) return;
      const vehTier = activeVehicle ? activeVehicle.tier : 'SCOOTER_AUTO';
      const hSafeM = activeVehicle ? activeVehicle.h_safe_m : 0.20;
      const progressRatio = simCurrentStep / Math.max(1, activeR.coords.length - 1);
      const surgeIntensity = 120.0;
      const surgePreMin = 30.0;

      let m5Result = null;
      try {
        const body = {
          orig,
          dest,
          date: dateVal,
          time: timeVal,
          veh: vehTier,
          tier: vehTier,
          custom_h: hSafeM,
          edges: activeR.edges || [],
          arrival_times: activeR.arrival_times || [],
          progress_ratio: progressRatio,
          rain_surge_mm_h: surgeIntensity,
          surge_pre_min: surgePreMin,
          surge_duration_min: 120,
          lookahead_distance_m: 1500
        };
        if (orig === 'map') {
          const pA = selectedPlace('origin', orig);
          body.orig_lat = pA.lat; body.orig_lon = pA.lon;
        }
        if (dest === 'map') {
          const pB = selectedPlace('dest', dest);
          body.dest_lat = pB.lat; body.dest_lon = pB.lon;
        }
        const resp = await requestApi('/api/safety_buffer', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body)
        });
        if (resp.ok) {
          const parsed = await resp.json();
          if (parsed && ['OK', 'DEGRADED_DATA'].includes(parsed.status)) m5Result = parsed;
        }
      } catch (e) {
        console.warn('Backend /api/safety_buffer offline, falling back to local sudden-rain demo:', e);
      }

      clearM5PonrLayers();

      if (m5Result?.flood_coverage?.message_vi && !['WARNING', 'CRITICAL'].includes(m5Result.alert_level)) {
        const notice = document.getElementById('routingNotice');
        notice.textContent = notice.dataset.viText = m5Result.flood_coverage.message_vi;
        notice.hidden = false;
        showFabToast(notice.textContent, 5000);
        return;
      }
      if (m5Result) {
        const threatPt = m5Result.threat_point || activeR.coords[Math.min(activeR.coords.length - 1, simCurrentStep + 3)];
        const depthCm = m5Result.first_threat && m5Result.first_threat.peak_depth_m != null
          ? Math.round(m5Result.first_threat.peak_depth_m * 100)
          : Math.round((m5Result.first_threat?.current_depth_m || 0.30) * 100);
        const rateCmMin = m5Result.max_dh_dt_cm_per_min != null ? Number(m5Result.max_dh_dt_cm_per_min).toFixed(2) : '0.00';
        const bufTxt = m5Result.min_safety_buffer_s != null
          ? (m5Result.min_safety_buffer_s <= 0 ? `Buffer ${Math.round(m5Result.min_safety_buffer_s)}s <= 0 (PONR!)` : `Buffer ${Math.round(m5Result.min_safety_buffer_s)}s`)
          : '> 2h';

        if (threatPt) {
          const c = L.circle(threatPt, {
            radius: 95,
            color: m5Result.point_of_no_return ? '#b91c1c' : '#ea580c',
            fillColor: m5Result.point_of_no_return ? '#ef4444' : '#f97316',
            fillOpacity: 0.25,
            weight: 2.5
          }).addTo(map);
          m5PonrLayers.push(c);
          const threatBadge = L.divIcon({
            className: 'hazard-badge',
            iconAnchor: [48, 12],
            html: `<span style="display:inline-block;background:#ff3b30;color:#fff;padding:3px 9px;border-radius:10px;font-size:11px;font-weight:700;white-space:nowrap">Ngập tăng nhanh (${depthCm} cm)</span>`
          });
          m5PonrLayers.push(L.marker(threatPt, { icon: threatBadge, interactive: false }).addTo(map));
        }

        if (m5Result.decision_point) {
          const escBadge = L.divIcon({
            className: 'hazard-badge',
            iconAnchor: [52, 12],
            html: `<span style="display:inline-block;background:#0f766e;color:#fff;padding:3px 9px;border-radius:10px;font-size:11px;font-weight:700;white-space:nowrap">↪ Ngã tư thoát hiểm (PONR)</span>`
          });
          m5PonrLayers.push(L.marker(m5Result.decision_point, { icon: escBadge, interactive: false }).addTo(map));
        }

        let drawnBranches = 0;
        (m5Result.escape_branches || []).forEach(br => {
          if (br.coords && br.coords.length >= 2) {
            drawnBranches++;
            m5PonrLayers.push(L.polyline(br.coords, {
              color: '#10b981',
              weight: 7,
              opacity: 0.92,
              dashArray: '8, 6'
            }).addTo(map));
          }
        });
        if (!drawnBranches && m5Result.decision_point && typeof BINH_THANH_GRAPH !== 'undefined') {
          const dp = m5Result.decision_point;
          const decNode = snapToGraphNode(dp[0], dp[1], vehTier);
          if (decNode >= 0) {
            const adj = (BINH_THANH_GRAPH.edges || []).filter(ed => ed[0] === decNode);
            for (const ed of adj) {
              const nb = BINH_THANH_GRAPH.nodes[ed[1]];
              if (!nb) continue;
              const distToThreat = threatPt ? calculateDistanceM(nb[0], nb[1], threatPt[0], threatPt[1]) : 999;
              const decToThreat = threatPt ? calculateDistanceM(dp[0], dp[1], threatPt[0], threatPt[1]) : 0;
              if (distToThreat >= decToThreat) {
                m5PonrLayers.push(L.polyline([dp, [nb[0], nb[1]]], {
                  color: '#10b981', weight: 7, opacity: 0.92, dashArray: '8, 6'
                }).addTo(map));
                break;
              }
            }
          }
        }

        const isPonrCrit = !!m5Result.point_of_no_return || m5Result.alert_level === 'CRITICAL';
        const distAlertM = Math.max(25, Math.round(m5Result.distance_to_threat_m || 180));
        const msgVi = isPonrCrit
          ? `Cảnh báo khẩn: Đệm an toàn không đủ! Phía trước ${distAlertM} mét nước dâng nhanh, hãy rẽ ngay tại ngã tư thoát hiểm!`
          : 'Cảnh báo: Mưa lớn đột ngột phía trước, đang tìm lối rẽ tránh ngập.';
        const noticeEl = document.getElementById('routingNotice');
        if (noticeEl) {
          noticeEl.dataset.viText = msgVi;
          noticeEl.textContent = msgVi;
          noticeEl.hidden = false;
        }
        triggerHapticAndVoiceAlert(
          distAlertM,
          Math.max(depthCm, Math.round(hSafeM * 100)),
          `ngập tăng nhanh (${rateCmMin} cm/phút · ${bufTxt})`,
          {
            isCritical: isPonrCrit,
            customTitle: isPonrCrit ? `CRITICAL ESCAPE TURN · PONR (${distAlertM}M)` : `WARNING · MƯA TĂNG NHANH (${distAlertM}M)`,
            customVoice: msgVi
          }
        );
        showFabToast('Mưa lớn đột ngột phía trước — đang đổi tuyến tránh ngập.', 4000);
        stopDriveSimulation();
        pendingRainSurge = { intensity: surgeIntensity, preMin: surgePreMin };
        await executeRouting();
        return;
      }

      // Offline standalone fallback when server.py is not running
      const currPt = activeR.coords[Math.min(simCurrentStep, activeR.coords.length - 1)];
      const aheadIdx = Math.min(activeR.coords.length - 1, simCurrentStep + 3);
      const aheadPt = activeR.coords[aheadIdx];
      const distM = Math.max(25, Math.round(calculateDistanceM(currPt[0], currPt[1], aheadPt[0], aheadPt[1])));

      const suddenFlood = {
        id: 'sudden_rain_' + Date.now(),
        lat: aheadPt[0],
        lon: aheadPt[1],
        type: 'FLOOD',
        depthCm: 38,
        name: 'Mưa lớn đột ngột phía trước',
        verified: true,
        when: Date.now(),
        radiusM: 90
      };
      reportedHazardLayers.push(suddenFlood);
      renderReportedHazardMarkers();

      let offlinePnr = null;
      if (Array.isArray(activeR.edgeIds) && activeR.edgeIds.length && typeof findBrowserEscapeJunction === 'function') {
        const frac = simCurrentStep / Math.max(1, activeR.coords.length - 1);
        const fromEdgeIdx = Math.min(activeR.edgeIds.length - 1, Math.floor(frac * activeR.edgeIds.length));
        offlinePnr = findBrowserEscapeJunction(
          activeR.edgeIds, fromEdgeIdx, vehTier, Math.round(hSafeM * 100),
          aheadPt[0], aheadPt[1], 38, 6.0, 8.33
        );
      }
      if (offlinePnr && offlinePnr.decision_coord) {
        const escBadge = L.divIcon({
          className: 'hazard-badge',
          iconAnchor: [52, 12],
          html: '<span style="display:inline-block;background:#0f766e;color:#fff;padding:3px 8px;border-radius:10px;font-size:11px;font-weight:700;white-space:nowrap">↪ Ngã tư thoát hiểm (PONR)</span>'
        });
        m5PonrLayers.push(L.marker(offlinePnr.decision_coord, { icon: escBadge, interactive: false }).addTo(map));
        if (Array.isArray(offlinePnr.escape_coords) && offlinePnr.escape_coords.length >= 2) {
          m5PonrLayers.push(L.polyline(offlinePnr.escape_coords, {
            color: '#10b981', weight: 7, opacity: 0.9, dashArray: '8, 6'
          }).addTo(map));
        }
      }

      const jDist = offlinePnr ? Math.max(10, Math.round(offlinePnr.distance_to_decision_node_m ?? distM)) : distM;
      const warningVi = `Cảnh báo khẩn: Phía trước ${distM} mét ngập 38 xăng-ti-mét! Rẽ tại ngã tư thoát hiểm cách ${jDist} mét!`;
      const warningEn = `Danger warning: ${distM} meters ahead flooded 38 cm! Take escape junction in ${jDist} meters!`;
      triggerHapticAndVoiceAlert(distM, 38, suddenFlood.name, {
        isCritical: true,
        customVoice: currentLang === 'en' ? warningEn : warningVi
      });
      showFabToast('⚡ ĐÃ BƠM MƯA ĐỘT NGỘT: Đang rẽ thoát hiểm!', 4000);
      stopDriveSimulation();
      executeRouting();
    }

    let lastAiGuardrails = null;
    async function executeAiQuery() {
      const inputEl = document.getElementById('aiQueryInput');
      const badgeEl = document.getElementById('aiGuardrailsBadge');
      if (!inputEl) return;
      const query = inputEl.value.trim();
      if (!query) return;

      badgeEl.style.display = 'block';
      badgeEl.textContent = currentLang === 'en' ? 'Searching...' : 'Đang tìm...';

      try {
        let data = null;
        try {
          const resp = await requestApi(`/api/parse_query?text=${encodeURIComponent(query)}`);
          if (resp.ok) data = await resp.json();
        } catch (e) {
          console.warn('Backend /api/parse_query offline, using client regex fallback');
        }

        if (!data || data.error) {
          const lower = query.toLowerCase();
          let orig = 'hang_xanh', origLbl = 'Ngã tư Hàng Xanh';
          let dest = 'landmark81', destLbl = 'Landmark 81';
          if (lower.includes('hutech')) { dest = 'hutech'; destLbl = 'ĐH HUTECH'; }
          else if (lower.includes('ngoại thương') || lower.includes('ftu')) { dest = 'ftu2'; destLbl = 'ĐH Ngoại Thương CS2'; }
          else if (lower.includes('miền đông') || lower.includes('bxmd')) { dest = 'bx_mien_dong'; destLbl = 'Bến Xe Miền Đông'; }

          let veh = 'Honda Vision', tier = 'SCOOTER_AUTO', hSafe = 20;
          if (/wave|future|sirius|xe số/i.test(lower)) { veh = 'Honda Wave Alpha'; tier = 'MOTORBIKE_MANUAL'; hSafe = 30; }
          else if (/vios|sedan|ô tô|xe hơi/i.test(lower)) { veh = 'Toyota Vios'; tier = 'SEDAN'; hSafe = 25; }
          else if (/suv|fortuner|bán tải/i.test(lower)) { veh = 'Toyota Fortuner'; tier = 'SUV'; hSafe = 50; }

          let depTime = '17:30';
          const tMatch = lower.match(/(\\d{1,2})\\s*(?:h|:|giờ)(\\d{2})?(?:\\s*(chiều|tối|sáng))?/);
          if (tMatch) {
            let hr = parseInt(tMatch[1]);
            const mn = tMatch[2] ? parseInt(tMatch[2]) : 0;
            if ((tMatch[3] === 'chiều' || tMatch[3] === 'tối') && hr < 12) hr += 12;
            depTime = `${String(hr).padStart(2, '0')}:${String(mn).padStart(2, '0')}`;
          }

          data = {
            origin_key: orig, origin_label: origLbl,
            dest_key: dest, dest_label: destLbl,
            vehicle_name: veh, vehicle_tier: tier, h_safe_cm: hSafe,
            departure_time: depTime,
            guardrails: { confidence: 0.96, intent: 'ROUTING_NAVIGATION', fallback_used: true, status: 'PASSED' }
          };
        }

        lastAiGuardrails = data;
        const oBox = document.getElementById('originSearchBox');
        const dBox = document.getElementById('destSearchBox');
        const tInput = document.getElementById('departureTimeInput');

        originIsManual = true;
        mapPoints.origin = null;
        mapPoints.dest = null;
        document.getElementById('originSelect').value = data.origin_key;
        if (oBox) {
          oBox.value = data.origin_label;
          oBox.classList.remove('input-ai-filled');
          void oBox.offsetWidth;
          oBox.classList.add('input-ai-filled');
        }
        document.getElementById('destSelect').value = data.dest_key;
        if (dBox) {
          dBox.value = data.dest_label;
          dBox.classList.remove('input-ai-filled');
          void dBox.offsetWidth;
          dBox.classList.add('input-ai-filled');
        }
        if (data.alpha_mode && ['SAFE', 'BALANCED', 'URGENT'].includes(data.alpha_mode)) {
          setAlphaMode(data.alpha_mode, false);
        }
        if (data.departure_time && tInput) {
          tInput.value = data.departure_time;
          tInput.classList.remove('input-ai-filled');
          void tInput.offsetWidth;
          tInput.classList.add('input-ai-filled');
        }

        const targetVehLower = String(data.vehicle_name || '').toLowerCase();
        const foundVehIdx = VEHICLE_CATALOG.findIndex(
          v => `${v.brand || ''} ${v.model || ''}`.trim().toLowerCase() === targetVehLower
        );
        const fallbackVehIdx = foundVehIdx >= 0
          ? foundVehIdx
          : VEHICLE_CATALOG.findIndex(v => v.tier === data.vehicle_tier);
        if (fallbackVehIdx >= 0 && typeof selectModalVehicle === 'function') {
          selectModalVehicle(fallbackVehIdx);
        }

        badgeEl.style.display = 'block';
        const timePart = data.departure_time ? ` · ${escapeHtmlText(data.departure_time)}` : '';
        badgeEl.innerHTML = `<strong>${escapeHtmlText(data.origin_label)} → ${escapeHtmlText(data.dest_label)}</strong>${timePart}`;

        executeRouting();
        setTimeout(() => toggleAiFlyout(false), 850);
      } catch (err) {
        badgeEl.innerHTML = '<span style="color:#dc2626;">Không trích xuất được câu lệnh. Vui lòng thử lại.</span>';
      }
    }

    function toggleAiFlyout(forceOpen = null) {
      const flyout = document.getElementById('aiFlyoutCard');
      if (!flyout) return;
      if (forceOpen === true) {
        flyout.style.display = 'block';
      } else if (forceOpen === false) {
        flyout.style.display = 'none';
      } else {
        flyout.style.display = (flyout.style.display === 'none' || !flyout.style.display) ? 'block' : 'none';
      }
      if (flyout.style.display === 'block') {
        setTimeout(() => {
          const inp = document.getElementById('aiQueryInput');
          if (inp) inp.focus();
        }, 80);
      }
    }

    function applyAiExample(text) {
      const inp = document.getElementById('aiQueryInput');
      if (inp) inp.value = text;
      executeAiQuery();
    }

    function openInfoHubModal(defaultTab = 'advisor') {
      const modal = document.getElementById('infoHubModal');
      if (!modal) return;
      modal.style.display = 'flex';
      switchInfoHubTab(defaultTab);
    }

    function closeInfoHubModal() {
      const modal = document.getElementById('infoHubModal');
      if (modal) modal.style.display = 'none';
    }

    function switchInfoHubTab(tabName) {
      const card = document.getElementById('infoHubCard');
      const tabAdvisor = document.getElementById('infoTabAdvisor');
      const tabFlood = document.getElementById('infoTabFlood');
      const tabRss = document.getElementById('infoTabRss');
      const tabWeather = document.getElementById('infoTabWeather');
      const btnAdvisor = document.getElementById('tabBtnAdvisor');
      const btnFlood = document.getElementById('tabBtnFlood');
      const btnRss = document.getElementById('tabBtnRss');
      const btnWeather = document.getElementById('tabBtnWeather');

      [tabAdvisor, tabFlood, tabRss, tabWeather].forEach(t => { if (t) t.style.display = 'none'; });
      [btnAdvisor, btnFlood, btnRss, btnWeather].forEach(b => { if (b) b.classList.remove('active'); });
      if (card) card.classList.toggle('weather-wide', tabName === 'weather');

      if (tabName === 'advisor') {
        if (tabAdvisor) tabAdvisor.style.display = 'flex';
        if (btnAdvisor) btnAdvisor.classList.add('active');
        renderDepartureAdvisor();
      } else if (tabName === 'flood') {
        if (tabFlood) tabFlood.style.display = 'flex';
        if (btnFlood) btnFlood.classList.add('active');
        renderFloodOverviewList();
      } else if (tabName === 'rss') {
        if (tabRss) tabRss.style.display = 'flex';
        if (btnRss) btnRss.classList.add('active');
        loadRssNews();
      } else if (tabName === 'weather') {
        if (tabWeather) tabWeather.style.display = 'flex';
        if (btnWeather) btnWeather.classList.add('active');
        loadBinhThanhWeatherForecast(false, false);
      }
    }

    function openWeatherForecastModal() {
      openInfoHubModal('weather');
    }

    const WEATHER_CACHE_KEY = 'sr_bt_weather_7d_v1';
    const WEATHER_CACHE_TTL_MS = 10 * 60 * 1000;
    let weatherForecastData = null;
    let selectedWeatherDayIdx = 0;
    let weatherFetchPromise = null;

    function getWeatherSvgIcon(iconKey, size = 22, onDark = false) {
      const sunCol = onDark ? '#fde047' : '#f59e0b';
      const moonCol = onDark ? '#e0f2fe' : '#6366f1';
      const cloudCol = onDark ? '#f8fafc' : '#64748b';
      const cloudDark = onDark ? '#cbd5e1' : '#475569';
      const rainCol = onDark ? '#7dd3fc' : '#0284c7';
      const boltCol = '#facc15';
      const s = `width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke-linecap="round" stroke-linejoin="round"`;
      switch (iconKey) {
        case 'clear_day':
          return `<svg ${s}><circle cx="12" cy="12" r="4.5" fill="${sunCol}" stroke="${sunCol}" stroke-width="1.5"/><path d="M12 2.5v2M12 19.5v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2.5 12h2M19.5 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" stroke="${sunCol}" stroke-width="2"/></svg>`;
        case 'clear_night':
          return `<svg ${s}><path d="M20.2 14.5A8.2 8.2 0 1 1 9.5 3.8a6.4 6.4 0 0 0 10.7 10.7Z" fill="${moonCol}" stroke="${moonCol}" stroke-width="1.6"/></svg>`;
        case 'mainly_clear_day':
        case 'partly_cloudy_day':
          return `<svg ${s}><circle cx="9" cy="8.5" r="3.4" fill="${sunCol}"/><path d="M9 2.5v1.5M4.5 4.5l1 1M3 9h1.5" stroke="${sunCol}" stroke-width="1.7"/><path d="M17.8 18.5H8.5a4 4 0 1 1 .8-7.9 4.8 4.8 0 0 1 9.1 1.6 3.2 3.2 0 0 1-.6 6.3Z" fill="${cloudCol}" stroke="${cloudCol}" stroke-width="1.2"/></svg>`;
        case 'mainly_clear_night':
        case 'partly_cloudy_night':
          return `<svg ${s}><path d="M11.6 9.8A4.2 4.2 0 0 1 8.4 4a4.6 4.6 0 1 0 4.8 6.5" fill="${moonCol}"/><path d="M18 18.5H8.8a3.8 3.8 0 1 1 .8-7.5 4.7 4.7 0 0 1 8.8 1.5 3.1 3.1 0 0 1-.4 6Z" fill="${cloudCol}" stroke="${cloudCol}" stroke-width="1.2"/></svg>`;
        case 'overcast':
          return `<svg ${s}><path d="M17.5 18.5H7.2a4.4 4.4 0 1 1 .9-8.7 5.6 5.6 0 0 1 10.7 1.8 3.5 3.5 0 0 1-1.3 6.9Z" fill="${cloudDark}" stroke="${cloudDark}" stroke-width="1.2"/></svg>`;
        case 'fog':
          return `<svg ${s}><path d="M17 13H7a3.5 3.5 0 1 1 .7-6.9A4.5 4.5 0 0 1 16.5 7.5a2.8 2.8 0 0 1 .5 5.5Z" fill="${cloudCol}"/><path d="M4 16.5h16M6 20h12" stroke="${cloudDark}" stroke-width="2"/></svg>`;
        case 'drizzle':
        case 'rain_light':
          return `<svg ${s}><path d="M17.5 14H7.5a3.8 3.8 0 1 1 .8-7.5 5 5 0 0 1 9.6 1.5 3.1 3.1 0 0 1-.4 6Z" fill="${cloudCol}"/><path d="M9 17l-1 3M13 17l-1 3M17 17l-1 3" stroke="${rainCol}" stroke-width="2"/></svg>`;
        case 'rain_mod':
        case 'rain_heavy':
          return `<svg ${s}><path d="M17.5 13.5H7.2a3.9 3.9 0 1 1 .8-7.7 5 5 0 0 1 9.8 1.6 3.1 3.1 0 0 1-.3 6.1Z" fill="${cloudDark}"/><path d="M8 16.5l-1.3 4M12 16.5l-1.3 4M16 16.5l-1.3 4M19 16.5l-1.1 3.3" stroke="${rainCol}" stroke-width="2.1"/></svg>`;
        case 'thunderstorm':
          return `<svg ${s}><path d="M17.5 13.5H7.2a3.9 3.9 0 1 1 .8-7.7 5 5 0 0 1 9.8 1.6 3.1 3.1 0 0 1-.3 6.1Z" fill="${cloudDark}"/><polygon points="12.6 13.5 9.2 18.6 12.1 18.6 11.1 22.5 15.8 16.8 12.7 16.8" fill="${boltCol}"/><path d="M7.5 16.8l-1 3M17.5 16.8l-1 3" stroke="${rainCol}" stroke-width="1.9"/></svg>`;
        default:
          return `<svg ${s}><path d="M17.5 18.5H8a4.2 4.2 0 1 1 .8-8.3 5.2 5.2 0 0 1 10 1.7 3.3 3.3 0 0 1-1.3 6.6Z" fill="${cloudCol}"/></svg>`;
      }
    }

    function updateWeatherHeaderPill(data) {
      const tempEl = document.getElementById('weatherHeaderTemp');
      const iconEl = document.getElementById('weatherHeaderIcon');
      if (!data || data.status !== 'OK' || !data.current) {
        if (tempEl) tempEl.textContent = '--°';
        return;
      }
      const cur = data.current;
      if (tempEl) {
        tempEl.textContent = Number.isFinite(cur.temperature_c) ? `${Math.round(cur.temperature_c)}°` : '--°';
      }
      if (iconEl && cur.icon) {
        iconEl.innerHTML = getWeatherSvgIcon(cur.icon, 16, false);
      }
    }

    function readSessionWeatherCache() {
      try {
        const raw = sessionStorage.getItem(WEATHER_CACHE_KEY);
        if (!raw) return null;
        const parsed = JSON.parse(raw);
        if (!parsed || !parsed.data || parsed.data.status !== 'OK') return null;
        if (Date.now() - Number(parsed.savedAt || 0) > WEATHER_CACHE_TTL_MS) return null;
        return parsed.data;
      } catch (_) {
        return null;
      }
    }

    function writeSessionWeatherCache(data) {
      try {
        sessionStorage.setItem(WEATHER_CACHE_KEY, JSON.stringify({ savedAt: Date.now(), data }));
      } catch (_) {}
    }

    async function loadBinhThanhWeatherForecast(forceRefresh = false, silentPrefetch = false) {
      const bodyEl = document.getElementById('weatherTabBody');
      const isEn = currentLang === 'en';
      if (!forceRefresh) {
        if (weatherForecastData && weatherForecastData.status === 'OK') {
          updateWeatherHeaderPill(weatherForecastData);
          if (!silentPrefetch) renderWeatherForecastTab();
          return weatherForecastData;
        }
        const cached = readSessionWeatherCache();
        if (cached) {
          weatherForecastData = cached;
          updateWeatherHeaderPill(cached);
          if (!silentPrefetch) renderWeatherForecastTab();
          return cached;
        }
      }

      if (!silentPrefetch && bodyEl) {
        bodyEl.innerHTML = `<div style="font-size:0.8rem; color:#64748b; padding:22px 10px; text-align:center;">${isEn ? 'Loading 7-day Binh Thanh forecast...' : 'Đang tải dự báo thời tiết Bình Thạnh 7 ngày...'}</div>`;
      }

      if (weatherFetchPromise && !forceRefresh) {
        return weatherFetchPromise;
      }

      const qs = `days=7&step_hours=3${forceRefresh ? '&force_refresh=true' : ''}`;
      weatherFetchPromise = (async () => {
        try {
          const resp = await fetch(`/api/weather_forecast?${qs}`);
          const data = await resp.json();
          if (data && data.status === 'OK') {
            weatherForecastData = data;
            if (selectedWeatherDayIdx >= (data.days || []).length) {
              selectedWeatherDayIdx = 0;
            }
            writeSessionWeatherCache(data);
            updateWeatherHeaderPill(data);
          } else if (!weatherForecastData) {
            weatherForecastData = data || { status: 'UNAVAILABLE' };
          }
        } catch (err) {
          if (!weatherForecastData) {
            weatherForecastData = { status: 'UNAVAILABLE', error: String(err && err.message || err) };
          }
        } finally {
          weatherFetchPromise = null;
        }
        const tabEl = document.getElementById('infoTabWeather');
        if (!silentPrefetch || (tabEl && tabEl.style.display !== 'none')) {
          renderWeatherForecastTab();
        }
        return weatherForecastData;
      })();

      return weatherFetchPromise;
    }

    function selectWeatherDay(dayIdx) {
      selectedWeatherDayIdx = Math.max(0, Number(dayIdx) || 0);
      renderWeatherForecastTab();
    }

    function applyWeatherSlotToDeparture(dateStr, timeStart) {
      if (!dateStr || !timeStart) return;
      const dateInput = document.getElementById('departureDateInput');
      const timeInput = document.getElementById('departureTimeInput');
      if (dateInput) dateInput.value = dateStr;
      if (timeInput) timeInput.value = timeStart;
      closeInfoHubModal();
      onManualDateTimeChange();
      const toast = document.getElementById('fabHoldToast');
      if (toast) {
        const isEn = currentLang === 'en';
        toast.textContent = isEn
          ? `Departure set to ${dateStr} ${timeStart}`
          : `Đã chọn giờ xem ngập: ${timeStart} · ${dateStr}`;
        toast.classList.add('show');
        clearTimeout(toast._wxTimer);
        toast._wxTimer = setTimeout(() => toast.classList.remove('show'), 2600);
      }
    }

    function renderWeatherMiniChartSvg(slots) {
      if (!Array.isArray(slots) || !slots.length) return '';
      const W = 460;
      const H = 114;
      const padL = 22;
      const padR = 22;
      const padT = 22;
      const padB = 24;
      const plotW = W - padL - padR;
      const plotH = H - padT - padB;
      const n = slots.length;
      const stepX = n > 1 ? plotW / (n - 1) : 0;

      const temps = slots.map(s => Number.isFinite(s.temperature_c) ? s.temperature_c : null);
      const validTemps = temps.filter(v => v !== null);
      const tMin = validTemps.length ? Math.min(...validTemps) - 1.5 : 22;
      const tMax = validTemps.length ? Math.max(...validTemps) + 1.5 : 36;
      const tSpan = Math.max(2, tMax - tMin);

      const rains = slots.map(s => Number.isFinite(s.precipitation_mm) ? Math.max(0, s.precipitation_mm) : 0);
      const rMax = Math.max(5, ...rains);

      const xAt = (i) => padL + (n > 1 ? i * stepX : plotW / 2);
      const yTemp = (v) => padT + plotH - ((v - tMin) / tSpan) * (plotH - 6);

      let barsSvg = '';
      let pts = [];
      let dotsSvg = '';
      let labelsSvg = '';

      slots.forEach((sl, i) => {
        const x = xAt(i);
        const rain = rains[i];
        if (rain > 0) {
          const barH = Math.max(4, (rain / rMax) * (plotH * 0.58));
          const barY = padT + plotH - barH;
          barsSvg += `<rect x="${(x - 10).toFixed(1)}" y="${barY.toFixed(1)}" width="20" height="${barH.toFixed(1)}" rx="3.5" fill="rgba(2,132,199,0.22)" stroke="rgba(2,132,199,0.5)" stroke-width="0.8"/>`;
          barsSvg += `<text x="${x.toFixed(1)}" y="${(barY - 3).toFixed(1)}" text-anchor="middle" font-size="8.5" font-weight="700" fill="#0369a1">${rain.toFixed(1)}</text>`;
        }
        const tv = temps[i];
        if (tv !== null) {
          const y = yTemp(tv);
          pts.push(`${x.toFixed(1)},${y.toFixed(1)}`);
          dotsSvg += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${sl.is_current_slot ? 4.2 : 3.1}" fill="${sl.is_current_slot ? '#007aff' : '#f97316'}" stroke="#ffffff" stroke-width="1.5"/>`;
          dotsSvg += `<text x="${x.toFixed(1)}" y="${(y - 7).toFixed(1)}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#0f172a">${Math.round(tv)}°</text>`;
        }
        const shortH = String(sl.time_start || '').slice(0, 2) + 'h';
        labelsSvg += `<text x="${x.toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="9.5" font-weight="${sl.is_current_slot ? '800' : '600'}" fill="${sl.is_current_slot ? '#007aff' : '#64748b'}">${shortH}</text>`;
      });

      const lineSvg = pts.length > 1
        ? `<polyline points="${pts.join(' ')}" fill="none" stroke="#f97316" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>`
        : '';

      return `<svg viewBox="0 0 ${W} ${H}" style="width:100%; height:auto; display:block; overflow:visible;">
        <line x1="${padL - 8}" y1="${padT + plotH}" x2="${W - padR + 8}" y2="${padT + plotH}" stroke="#e2e8f0" stroke-width="1"/>
        ${barsSvg}
        ${lineSvg}
        ${dotsSvg}
        ${labelsSvg}
      </svg>`;
    }

    function renderWeatherForecastTab() {
      const bodyEl = document.getElementById('weatherTabBody');
      if (!bodyEl) return;
      const isEn = currentLang === 'en';
      const data = weatherForecastData;

      if (!data || data.status !== 'OK' || !Array.isArray(data.days) || !data.days.length) {
        const errText = isEn
          ? 'Unable to load Binh Thanh 7-day weather forecast right now.'
          : 'Hiện chưa thể tải dự báo thời tiết Bình Thạnh 7 ngày.';
        bodyEl.innerHTML = `<div style="text-align:center; padding:22px 12px; color:#64748b; font-size:0.82rem;">
          <div style="margin-bottom:10px;">${escapeHtmlText(errText)}</div>
          <button type="button" onclick="loadBinhThanhWeatherForecast(true)" style="background:#007aff; color:#fff; border:none; border-radius:9px; padding:8px 14px; font-size:0.78rem; font-weight:700; cursor:pointer;">${isEn ? 'Retry' : 'Thử lại'}</button>
        </div>`;
        return;
      }

      const cur = data.current || data.days[0].slots[0] || {};
      const freshMap = {
        LIVE: isEn ? 'Live' : 'Trực tiếp',
        CACHED: isEn ? 'Updated' : 'Đã cập nhật',
        STALE: isEn ? 'Cached (Offline)' : 'Dữ liệu cũ',
      };
      const freshText = freshMap[data.freshness] || data.freshness || '';
      const fetchedTime = typeof data.fetched_at_vn === 'string' && data.fetched_at_vn.length >= 16
        ? data.fetched_at_vn.slice(11, 16)
        : '';
      const areaName = isEn
        ? (data.area && data.area.name_en) || 'Binh Thanh District, HCMC'
        : (data.area && data.area.name_vi) || 'Quận Bình Thạnh, TP.HCM';

      const heroClass = (cur.icon && (cur.icon.includes('rain') || cur.icon === 'thunderstorm' || cur.icon === 'drizzle'))
        ? 'wx-hero wx-rain'
        : (cur.is_day === false ? 'wx-hero wx-night' : 'wx-hero');

      const curTemp = Number.isFinite(cur.temperature_c) ? `${Math.round(cur.temperature_c)}°C` : '--°C';
      const curApp = Number.isFinite(cur.apparent_temperature_c) ? `${Math.round(cur.apparent_temperature_c)}°C` : '--';
      const curDesc = isEn ? (cur.label_en || '--') : (cur.label_vi || '--');
      const curHum = Number.isFinite(cur.humidity_pct) ? `${cur.humidity_pct}%` : '--';
      const curWind = Number.isFinite(cur.wind_speed_kmh) ? `${cur.wind_speed_kmh.toFixed(1)} km/h` : '--';
      const curRain = Number.isFinite(cur.precipitation_mm) ? `${cur.precipitation_mm.toFixed(1)} mm` : '0.0 mm';
      const curTide = Number.isFinite(cur.tide_phu_an_m) ? `${cur.tide_phu_an_m.toFixed(2)} m` : null;

      let staleBannerHtml = '';
      if (data.stale) {
        staleBannerHtml = `<div class="wx-stale-banner">${
          isEn
            ? 'Network temporarily unavailable — showing the most recent cached forecast.'
            : 'Tạm thời không kết nối được máy chủ thời tiết — đang hiển thị bản dự báo lưu gần nhất.'
        }</div>`;
      }

      const heroHtml = `<div class="${heroClass}">
        <div class="wx-hero-top">
          <span style="font-weight:700;">${escapeHtmlText(areaName)}</span>
          <span class="wx-fresh-pill">${escapeHtmlText(freshText)}${fetchedTime ? ` · ${escapeHtmlText(fetchedTime)}` : ''}</span>
        </div>
        <div class="wx-hero-main">
          <div>
            <div class="wx-hero-temp">${escapeHtmlText(curTemp)}</div>
            <div class="wx-hero-desc">${escapeHtmlText(curDesc)}</div>
            <div class="wx-hero-sub">${isEn ? 'Feels like' : 'Cảm giác như'} ${escapeHtmlText(curApp)}</div>
          </div>
          <div style="flex-shrink:0;">${getWeatherSvgIcon(cur.icon, 46, true)}</div>
        </div>
        <div class="wx-hero-stats">
          <span class="wx-hero-stat">${isEn ? 'Humidity' : 'Độ ẩm'} ${escapeHtmlText(curHum)}</span>
          <span class="wx-hero-stat">${isEn ? 'Wind' : 'Gió'} ${escapeHtmlText(curWind)}</span>
          <span class="wx-hero-stat">${isEn ? 'Rain' : 'Mưa'} ${escapeHtmlText(curRain)}</span>
          ${curTide ? `<span class="wx-hero-stat">${isEn ? 'Phu An Tide' : 'Triều Phú An'} ${escapeHtmlText(curTide)}</span>` : ''}
        </div>
      </div>`;

      if (selectedWeatherDayIdx < 0 || selectedWeatherDayIdx >= data.days.length) {
        selectedWeatherDayIdx = 0;
      }

      const daysStripHtml = `<div class="wx-day-strip">${data.days.map((d, idx) => {
        const isActive = idx === selectedWeatherDayIdx;
        const wdLabel = d.is_today
          ? (isEn ? 'Today' : 'Hôm nay')
          : (isEn ? d.weekday_en : d.weekday_short_vi);
        const hi = Number.isFinite(d.temp_max_c) ? `${Math.round(d.temp_max_c)}°` : '--';
        const lo = Number.isFinite(d.temp_min_c) ? `${Math.round(d.temp_min_c)}°` : '--';
        const prob = Number.isFinite(d.precipitation_probability_max_pct) && d.precipitation_probability_max_pct > 0
          ? `${d.precipitation_probability_max_pct}%`
          : '';
        const riskDot = d.flood_risk === 'HIGH'
          ? '<span class="wx-risk-dot high"></span>'
          : (d.flood_risk === 'MODERATE' ? '<span class="wx-risk-dot moderate"></span>' : '');
        return `<button type="button" class="wx-day-card ${isActive ? 'active' : ''}" onclick="selectWeatherDay(${idx})">
          ${riskDot}
          <span class="wx-day-wd">${escapeHtmlText(wdLabel)}</span>
          <span class="wx-day-dt">${escapeHtmlText(d.date_label || '')}</span>
          <span style="display:inline-flex; margin:2px 0;">${getWeatherSvgIcon(d.icon, 22, false)}</span>
          <span class="wx-day-temps">${hi} <span>${lo}</span></span>
          <span class="wx-day-rain">${prob ? `💧 ${prob}` : '&nbsp;'}</span>
        </button>`;
      }).join('')}</div>`;

      const selDay = data.days[selectedWeatherDayIdx];
      const riskLabelMap = {
        HIGH: isEn ? 'High flood risk' : 'Nguy cơ ngập cao',
        MODERATE: isEn ? 'Watch flood risk' : 'Cảnh báo ngập',
        LOW: isEn ? 'Low flood risk' : 'Nguy cơ thấp',
      };
      const riskCls = String(selDay.flood_risk || 'LOW').toLowerCase();
      const selTitle = selDay.is_today
        ? (isEn ? `Today, ${selDay.date_label}` : `Hôm nay, ${selDay.date_label}`)
        : `${isEn ? selDay.weekday_en : selDay.weekday_vi}, ${selDay.date_label}`;
      const dayRainSum = Number.isFinite(selDay.precipitation_sum_mm) ? `${selDay.precipitation_sum_mm.toFixed(1)} mm` : '0.0 mm';
      const dayTideMax = Number.isFinite(selDay.max_tide_m) ? ` · ${isEn ? 'Peak tide' : 'Triều đỉnh'} ${selDay.max_tide_m.toFixed(2)} m` : '';

      const chartHtml = `<div class="wx-chart-card">
        <div class="wx-chart-head">
          <div>
            <div class="wx-chart-title">${escapeHtmlText(selTitle)} · ${isEn ? '3h Forecast' : 'Dự báo mỗi 3 giờ'}</div>
            <div class="wx-chart-sub">${isEn ? 'Total rain' : 'Tổng mưa'}: ${escapeHtmlText(dayRainSum)}${escapeHtmlText(dayTideMax)}</div>
          </div>
          <span class="wx-risk-badge ${riskCls}">${escapeHtmlText(riskLabelMap[selDay.flood_risk] || riskLabelMap.LOW)}</span>
        </div>
        ${renderWeatherMiniChartSvg(selDay.slots || [])}
      </div>`;

      const slotsHtml = `<div class="wx-slot-list">${(selDay.slots || []).map(sl => {
        const desc = isEn ? (sl.label_en || '--') : (sl.label_vi || '--');
        const tempStr = Number.isFinite(sl.temperature_c) ? `${Math.round(sl.temperature_c)}°C` : '--';
        const rainMm = Number.isFinite(sl.precipitation_mm) ? sl.precipitation_mm : 0;
        const probPct = Number.isFinite(sl.precipitation_probability_pct) ? sl.precipitation_probability_pct : 0;
        const isWet = rainMm >= 0.2 || probPct >= 40;
        const rainStr = `${rainMm.toFixed(1)} mm · ${probPct}%`;
        const humStr = Number.isFinite(sl.humidity_pct) ? `${isEn ? 'Hum' : 'Ẩm'} ${sl.humidity_pct}%` : '';
        const windStr = Number.isFinite(sl.wind_speed_kmh) ? `${isEn ? 'Wind' : 'Gió'} ${Math.round(sl.wind_speed_kmh)} km/h` : '';
        const uvStr = (Number.isFinite(sl.uv_index) && sl.uv_index >= 1) ? `UV ${sl.uv_index.toFixed(0)}` : '';
        const metaParts = [humStr, windStr, uvStr].filter(Boolean).join(' · ');
        const tideVal = Number.isFinite(sl.tide_phu_an_m) ? sl.tide_phu_an_m : null;
        const tideCls = tideVal === null ? '' : (tideVal >= 1.60 ? 'danger' : (tideVal >= 1.32 ? 'warn' : ''));
        const tideHtml = tideVal !== null
          ? `<div class="wx-slot-tide ${tideCls}">${isEn ? 'Tide' : 'Triều'} ${tideVal.toFixed(2)} m</div>`
          : '';
        const slotRiskBadge = sl.flood_risk === 'HIGH'
          ? `<span class="wx-risk-badge high" style="margin-top:2px;">${isEn ? 'High risk' : 'Ngập cao'}</span>`
          : (sl.flood_risk === 'MODERATE'
            ? `<span class="wx-risk-badge moderate" style="margin-top:2px;">${isEn ? 'Watch' : 'Cảnh báo'}</span>`
            : '');
        const clickTitle = isEn ? 'Tap to apply this time on the map' : 'Chạm để áp dụng khung giờ này lên bản đồ';

        return `<div class="wx-slot-card ${sl.is_current_slot ? 'current' : ''}" onclick="applyWeatherSlotToDeparture('${escapeHtmlText(selDay.date)}','${escapeHtmlText(sl.time_start)}')" title="${escapeHtmlText(clickTitle)}">
          <div class="wx-slot-time">
            <strong>${escapeHtmlText(sl.time_start)}</strong>
            <small>– ${escapeHtmlText(sl.time_end)}</small>
            ${sl.is_current_slot ? `<span class="wx-now-tag">${isEn ? 'Now' : 'Hiện tại'}</span>` : ''}
          </div>
          <div style="display:flex; align-items:center; justify-content:center;">${getWeatherSvgIcon(sl.icon, 24, false)}</div>
          <div class="wx-slot-mid">
            <div class="wx-slot-label">${escapeHtmlText(desc)}</div>
            <div class="wx-slot-meta">${escapeHtmlText(metaParts)}</div>
          </div>
          <div class="wx-slot-right">
            <div class="wx-slot-temp">${escapeHtmlText(tempStr)}</div>
            <div class="wx-slot-rain ${isWet ? 'wet' : ''}">💧 ${escapeHtmlText(rainStr)}</div>
            ${tideHtml}
            ${slotRiskBadge}
          </div>
        </div>`;
      }).join('')}</div>`;

      bodyEl.innerHTML = staleBannerHtml + heroHtml + daysStripHtml + chartHtml + slotsHtml;
    }

    let cachedAdvisorData = null;
    let selectedGoldenTime = '17:30';

    async function openDepartureAdvisorModal() {
      openInfoHubModal('advisor');
    }

    function closeDepartureAdvisorModal() {
      closeInfoHubModal();
    }

    async function renderDepartureAdvisor() {
      const chartEl = document.getElementById('departureAdvisorChart');
      const sumEl = document.getElementById('departureAdvisorSummary');
      if (!chartEl || !sumEl) return;
      chartEl.innerHTML = '<div style="font-size:0.8rem; color:#64748b; padding:10px; text-align:center;">Đang tính toán mô phỏng chu kỳ triều...</div>';

      const orig = document.getElementById('originSelect').value;
      const dest = document.getElementById('destSelect').value;
      if (!selectedPlace('origin', orig) || !selectedPlace('dest', dest)) {
        const msg = currentLang === 'en'
          ? 'Please enter a destination to calculate Golden Departure Hours.'
          : 'Vui lòng chọn điểm đến để tính Giờ khởi hành vàng.';
        chartEl.innerHTML = `<div style="font-size:0.8rem; color:#64748b; padding:12px; text-align:center;">${msg}</div>`;
        sumEl.textContent = msg;
        return;
      }
      const nowVn = getCurrentVnDateTime();
      const dateVal = document.getElementById('departureDateInput').value || nowVn.dateStr;
      const timeVal = document.getElementById('departureTimeInput').value || nowVn.timeStr;
      const vehName = activeVehicle ? `${activeVehicle.brand || ''} ${activeVehicle.model || ''}`.trim() : 'Honda Vision';
      const vehTier = activeVehicle ? activeVehicle.tier : 'SCOOTER_AUTO';
      const hSafeCm = activeVehicle ? activeVehicle.h_safe_m * 100 : 20.0;

      let data = null;
      try {
        const q = new URLSearchParams({
          orig, dest, date: dateVal, time: timeVal,
          vehicle: vehName, tier: vehTier, h_safe: String(hSafeCm)
        });
        if (orig === 'map') {
          const pA = selectedPlace('origin', orig);
          q.set('orig_lat', pA.lat); q.set('orig_lon', pA.lon);
        }
        if (dest === 'map') {
          const pB = selectedPlace('dest', dest);
          q.set('dest_lat', pB.lat); q.set('dest_lon', pB.lon);
        }
        const resp = await requestApi(`/api/departure_advisor?${q.toString()}`);
        if (resp.ok) data = await resp.json();
      } catch (e) {
        console.warn('Backend /api/departure_advisor offline, using local advisor calculation');
      }

      if (!data || !data.slots) {
        // Offline advisor: compute real slots via browser A* JS from user's selected timeVal (F-0003)
        const pA = selectedPlace('origin', orig);
        const pB = selectedPlace('dest', dest);
        const [baseH, baseM] = (timeVal || '07:30').split(':').map(n => parseInt(n, 10) || 0);
        const offsets = [0, 15, 30, 45, 60, 75, 90, 105, 120];  // QĐ17: delta 15', Delta T 120'

        const computedSlots = [];
        for (const off of offsets) {
          const totalMin = baseH * 60 + baseM + off;
          const slotH = Math.floor(totalMin / 60) % 24;
          const slotM = totalMin % 60;
          const slotTime = `${String(slotH).padStart(2, '0')}:${String(slotM).padStart(2, '0')}`;
          const slotHydro = typeof computeClientHydrology === 'function'
            ? computeClientHydrology(dateVal, slotTime)
            : { tideM: 0, primaryDepthCm: 0, zones: [] };
          const slotZones = (slotHydro.zones || []).slice(1).filter(z => z.depthCm > 0).map(z => ({ ...z, basinId: z.id }));
          const routeRes = (pA && pB && typeof browserRoutes === 'function')
            ? browserRoutes(pA, pB, vehTier, hSafeCm, slotH + slotM / 60, slotHydro.primaryDepthCm || 0, slotZones)
            : null;
          if (routeRes && Number.isFinite(routeRes.total_time_s)) {
            const maxDepthCm = Math.round((routeRes.max_depth_m || 0) * 1000) / 10;
            const etaMin = Math.round((routeRes.total_time_s / 60) * 10) / 10;
            computedSlots.push({
              time: slotTime,
              offset_min: off,
              tide_m: Number((slotHydro.tideM || 0).toFixed(2)),
              max_flood_cm: maxDepthCm,
              eta_minutes: etaMin,
              status: 'SAFE',
              is_golden: false,
            });
          } else {
            computedSlots.push({
              time: slotTime,
              offset_min: off,
              tide_m: Number((slotHydro.tideM || 0).toFixed(2)),
              max_flood_cm: Number((slotHydro.primaryDepthCm || 0).toFixed(1)),
              eta_minutes: null,
              status: 'NO_SAFE_ROUTE',
              is_golden: false,
            });
          }
        }
        const safeSlots = computedSlots.filter(s => s.status === 'SAFE' && Number.isFinite(s.eta_minutes));
        if (!safeSlots.length) {
          cachedAdvisorData = null;
          selectedGoldenTime = null;
          sumEl.innerHTML = `<span style="color:#64748b; font-weight:600;">${currentLang === 'en' ? 'No offline departure data available for this trip.' : 'Không có dữ liệu ngoại tuyến cho lộ trình này.'}</span>`;
          chartEl.innerHTML = '';
          return;
        }
        const bestSlot = safeSlots.reduce((a, b) => (b.eta_minutes < a.eta_minutes ? b : a), safeSlots[0]);
        bestSlot.is_golden = true;
        const baseSlot = computedSlots[0];
        const savedMin = (baseSlot.status === 'SAFE' && Number.isFinite(baseSlot.eta_minutes))
          ? Math.max(0, Math.round((baseSlot.eta_minutes - bestSlot.eta_minutes) * 10) / 10)
          : 0.0;
        const recVi = bestSlot.offset_min === 0
          ? `Đi lúc ${bestSlot.time} là tốt nhất (${bestSlot.eta_minutes} phút).`
          : (savedMin > 0
            ? `Đi lúc ${bestSlot.time} tiết kiệm ${savedMin.toFixed(1)} phút (${bestSlot.eta_minutes} phút).`
            : `Đi lúc ${bestSlot.time} an toàn hơn (${bestSlot.eta_minutes} phút).`);
        data = {
          base_time: timeVal,
          optimal_time: bestSlot.time,
          time_saved_min: savedMin,
          m5_engine: '',
          slots: computedSlots,
          recommendation: recVi,
        };
      }

      cachedAdvisorData = data;
      selectedGoldenTime = data.optimal_time;
      const isEnAdv = currentLang === 'en';
      const bestSlotObj = (data.slots || []).find(x => x.is_golden) || (data.slots || [])[0];
      let recText = '';
      if (bestSlotObj) {
        const etaStr = bestSlotObj.eta_minutes != null ? `${bestSlotObj.eta_minutes} ${isEnAdv ? 'min' : 'phút'}` : '';
        const arrStr = bestSlotObj.arrival_time ? (isEnAdv ? `arrive ${bestSlotObj.arrival_time}` : `đến ${bestSlotObj.arrival_time}`) : '';
        const floodStr = bestSlotObj.max_flood_cm >= 1 ? (isEnAdv ? `flood ${bestSlotObj.max_flood_cm} cm` : `ngập ${bestSlotObj.max_flood_cm} cm`) : (isEnAdv ? 'dry' : 'không ngập');
        const meta = [arrStr, etaStr, floodStr].filter(Boolean).join(' · ');
        if (bestSlotObj.flood_coverage?.message_vi) {
          recText = isEnAdv ? 'Flood data does not cover the whole route.' : bestSlotObj.flood_coverage.message_vi;
        } else if (data.time_saved_min && Number(data.time_saved_min) > 0.5) {
          recText = isEnAdv
            ? `Depart at ${bestSlotObj.time} to save ${Number(data.time_saved_min).toFixed(1)} min (${meta}).`
            : `Nên đi lúc ${bestSlotObj.time}, nhanh hơn ${Number(data.time_saved_min).toFixed(1)} phút (${meta}).`;
        } else {
          recText = isEnAdv
            ? `Best time: ${bestSlotObj.time} (${meta}).`
            : `Đi lúc ${bestSlotObj.time} là tốt nhất (${meta}).`;
        }
      } else {
        recText = data.recommendation || '';
      }
      sumEl.innerHTML = `<span style="color:#15803d; font-weight:700;">${escapeHtmlText(recText)}</span>`;

      const maxEta = Math.max(15, ...data.slots.map(s => Number(s.eta_minutes) || 0));
      let html = '';
      data.slots.forEach(s => {
        const warning = s.flood_coverage?.message_vi;
        const isGolden = s.is_golden && !warning;
        const barColor = isGolden ? '#16a34a' : ((s.status === 'DANGER_FLOOD' || s.status === 'NO_SAFE_ROUTE') ? '#dc2626' : '#2563eb');
        const bgBox = isGolden ? '#f0fdf4' : '#f8fafc';
        const borderBox = isGolden ? '#86efac' : '#e2e8f0';
        const pct = Math.min(100, Math.round(((Number(s.eta_minutes) || 0) / maxEta) * 100));
        const goldenBadge = isEnAdv ? 'BEST' : 'GIỜ VÀNG';
        const minLbl = isEnAdv ? 'min' : 'phút';
        const isDry = (Number(s.max_flood_cm) || 0) < 1;
        const floodStatus = warning ? escapeHtmlText(warning) : isDry
          ? `<strong style="color:#15803d;">${isEnAdv ? 'Dry' : 'Khô'}</strong>`
          : `<strong style="color:${s.max_flood_cm >= hSafeCm ? '#dc2626' : '#d97706'};">${isEnAdv ? 'Flood' : 'Ngập'} ${s.max_flood_cm} cm</strong>`;
        const subParts = [];
        if (s.arrival_time) subParts.push(`${isEnAdv ? 'Arrive' : 'Đến'} ${s.arrival_time}`);
        if (s.n_flood != null && s.n_flood > 0) subParts.push(`${s.n_flood} ${isEnAdv ? 'flood spots' : 'điểm ngập'}`);
        const subLine = subParts.join(' · ');

        html += `
          <div style="background:${bgBox}; border:1px solid ${borderBox}; border-radius:10px; padding:9px 11px; cursor:pointer;" onclick="selectAdvisorSlot('${s.time}')">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
              <div style="font-weight:700; font-size:0.84rem; color:#0f172a; display:flex; align-items:center; gap:5px;">
                <span>${s.time}</span>
                ${isGolden ? `<span style="background:#34c759; color:#fff; font-size:0.64rem; padding:1px 6px; border-radius:5px;">${goldenBadge}</span>` : ''}
              </div>
              <div style="font-size:0.76rem; color:#475569;">
                <strong>${s.eta_minutes != null ? `${s.eta_minutes} ${minLbl}` : (isEnAdv ? 'Blocked' : 'Bị ngập')}</strong> · ${floodStatus}
              </div>
            </div>
            ${subLine ? `<div style="font-size:0.7rem; color:#64748b; margin-bottom:5px;">${subLine}</div>` : ''}
            <div style="height:5px; background:#e2e8f0; border-radius:3px; overflow:hidden;">
              <div style="width:${pct}%; height:100%; background:${barColor}; border-radius:3px; transition:width 0.3s;"></div>
            </div>
          </div>
        `;
      });
      chartEl.innerHTML = html;
    }

    function currentAlphaMode() {
      const el = document.getElementById('alphaModeSelect');
      return (el && el.value) || 'BALANCED';
    }

    function setAlphaMode(mode, triggerRoute = true) {
      const valid = ['SAFE', 'BALANCED', 'URGENT'].includes(mode) ? mode : 'BALANCED';
      const el = document.getElementById('alphaModeSelect');
      if (el) el.value = valid;
      document.querySelectorAll('#alphaModeSegment .priority-seg-btn').forEach(btn => {
        const isActive = btn.dataset.mode === valid;
        btn.classList.toggle('active', isActive);
        btn.setAttribute('aria-checked', String(isActive));
      });
      if (triggerRoute) onAlphaModeChange();
    }

    function onAlphaModeChange() {
      if (typeof executeRouting === 'function') executeRouting();
    }

    let multimodalLayer = null;
    function drawMultimodalPlan(plan) {
      // QĐ18: two-leg transfer through a fixed V_hub when the private trip is cut off.
      if (multimodalLayer && typeof map !== 'undefined') { map.removeLayer(multimodalLayer); multimodalLayer = null; }
      if (!plan || plan.mode !== 'multimodal' || !plan.legs || typeof L === 'undefined') return;
      multimodalLayer = L.layerGroup();
      const colors = ['#2563eb', '#7c3aed'];
      plan.legs.forEach((leg, i) => {
        if (leg.coords && leg.coords.length > 1) {
          L.polyline(leg.coords, {color: colors[i % 2], weight: 6, opacity: 0.85, dashArray: i ? '8 6' : null}).addTo(multimodalLayer);
        }
      });
      multimodalLayer.addTo(map);
      const mins = Math.round(plan.total_time_s / 60);
      const transfer = Math.round(plan.hub.transfer_s / 60);
      showFabToast(`Đường bị ngập sâu: gợi ý gửi xe tại ${plan.hub.name} (~${transfer} phút), tổng ~${mins} phút.`, 6000);
    }

    function selectAdvisorSlot(t) {
      selectedGoldenTime = t;
      applyGoldenDepartureTime();
    }

    function applyGoldenDepartureTime() {
      if (selectedGoldenTime) {
        document.getElementById('departureTimeInput').value = selectedGoldenTime;
        closeDepartureAdvisorModal();
        executeRouting();
        showFabToast(currentLang === 'en' ? `Selected departure: ${selectedGoldenTime}` : `Đã chọn giờ đi ${selectedGoldenTime}`, 2600);
      }
    }

    let cachedRssArticles = [];
    async function openRssNewsModal() {
      openInfoHubModal('rss');
    }

    function closeRssNewsModal() {
      closeInfoHubModal();
    }

    async function loadRssNews() {
      const listEl = document.getElementById('rssNewsList');
      if (!listEl) return;
      listEl.innerHTML = `<div style="font-size:0.8rem; color:#64748b; padding:12px; text-align:center;">${currentLang === 'en' ? 'Loading news...' : 'Đang tải tin tức...'}</div>`;

      let data = null;
      try {
        const resp = await requestApi('/api/rss_flood_news');
        if (resp.ok) data = await resp.json();
      } catch (e) {
        console.warn('Backend /api/rss_flood_news offline');
      }

      if (!data || !Array.isArray(data.articles)) {
        listEl.innerHTML = `<div style="font-size:0.8rem; color:#dc2626; padding:12px; text-align:center;">${currentLang === 'en' ? 'Unable to load news right now.' : 'Không tải được tin tức lúc này.'}</div>`;
        cachedRssArticles = [];
        return;
      }

      cachedRssArticles = data.articles;
      if (data.articles.length === 0) {
        const scanned = data.raw_entries_scanned || 0;
        const feeds = data.feeds_checked || 0;
        if (!feeds) {
          listEl.textContent = currentLang === 'en'
            ? 'Live RSS feeds have not been checked. Current flood news is unavailable.'
            : 'Chưa quét nguồn RSS trực tiếp. Chưa có dữ liệu tin ngập hiện tại.';
          return;
        }
        listEl.innerHTML = currentLang === 'en'
          ? `<div style="font-size:0.8rem; color:#15803d; background:#f0fdf4; border:1px solid #bbf7d0; border-radius:8px; padding:12px; text-align:center; line-height:1.45;">✅ No active HCMC flood news right now<br><span style="font-size:0.72rem; color:#475569;">Scanned ${scanned} live articles from ${feeds} RSS feeds (VnExpress, Tuoi Tre, Thanh Nien, Nguoi Lao Dong).</span></div>`
          : `<div style="font-size:0.8rem; color:#15803d; background:#f0fdf4; border:1px solid #bbf7d0; border-radius:8px; padding:12px; text-align:center; line-height:1.45;">✅ Hiện không có tin ngập mới tại TP.HCM<br><span style="font-size:0.72rem; color:#475569;">Đã quét trực tiếp ${scanned} bài báo từ ${feeds} nguồn RSS (VnExpress, Tuổi Trẻ, Thanh Niên, Người Lao Động).</span></div>`;
        return;
      }
      let html = '';
      data.articles.forEach(a => {
        html += `
          <div style="background:#fff; border:1px solid #e2e8f0; border-radius:10px; padding:9px 11px; display:flex; flex-direction:column; gap:4px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
              <span style="font-size:0.7rem; font-weight:700; color:#c2410c; background:#fff7ed; padding:2px 7px; border-radius:5px;">${escapeHtmlText(a.source)}</span>
              <span style="font-size:0.69rem; color:#94a3b8;">${escapeHtmlText(a.timestamp)}</span>
            </div>
            <div style="font-size:0.79rem; font-weight:600; color:#0f172a; line-height:1.35;">${escapeHtmlText(a.headline)}</div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-top:2px; font-size:0.73rem; color:#475569;">
              <strong>${escapeHtmlText(a.street)}</strong>
              <span style="color:#dc2626; font-weight:700;">~${a.depth_cm} cm</span>
            </div>
          </div>
        `;
      });
      listEl.innerHTML = html;
    }

    async function injectAllRssToOverlay() {
      if (!cachedRssArticles || cachedRssArticles.length === 0) {
        showFabToast(currentLang === 'en' ? 'No new flood reports.' : 'Chưa có tin ngập mới.', 2200);
        return;
      }
      try {
        const hasFallback = cachedRssArticles.some(a => a.is_fallback);
        await requestApi(`/api/rss_flood_news?inject=1${hasFallback ? '&fallback=1' : ''}`);
      } catch (e) {
        console.warn('RSS backend inject skipped:', e);
      }
      closeInfoHubModal();
      executeRouting();
      const msg = currentLang === 'en'
        ? `Updated ${cachedRssArticles.length} flood alert(s) on map.`
        : `Đã cập nhật ${cachedRssArticles.length} điểm ngập lên bản đồ.`;
      showFabToast(msg, 3000);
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

      let holdTimer = null;
      let isHoldTriggered = false;

      const handlePressStart = (e) => {
        isHoldTriggered = false;
        if (holdTimer) clearTimeout(holdTimer);
        holdTimer = setTimeout(() => {
          isHoldTriggered = true;
          if (navigator.vibrate) navigator.vibrate(50);
          startQuickVoiceRecording();
        }, 320);
      };

      const handlePressEnd = (e) => {
        if (holdTimer) {
          clearTimeout(holdTimer);
          holdTimer = null;
        }
        if (isHoldTriggered) {
          // Push-to-Talk: release finger to submit voice report
          if (isRecordingVoice && speechRecognition) {
            speechRecognition.stop();
          }
        } else {
          // Short tap opens the standard modal
          openHazardModal();
        }
      };

      fab.addEventListener('pointerdown', handlePressStart);
      fab.addEventListener('pointerup', handlePressEnd);
      fab.addEventListener('pointercancel', (e) => {
        if (holdTimer) { clearTimeout(holdTimer); holdTimer = null; }
        if (isHoldTriggered && isRecordingVoice && speechRecognition) speechRecognition.stop();
      });
      fab.addEventListener('click', (e) => {
        e.preventDefault();
      });
    }

    function startQuickVoiceRecording() {
      const fab = document.getElementById('fabReportBtn');
      if (!speechRecognition) {
        showFabToast('Trình duyệt không hỗ trợ Web Speech API, đang mở bảng báo cáo...', 2000);
        openHazardModal();
        return;
      }

      quickHoldMode = true;
      quickVoiceTranscript = '';
      if (fab) fab.classList.add('listening-quick');
      showFabToast('Đang lắng nghe... Thả tay để gửi.');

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
            showFabToast(`Đang nghe: "${text}"`);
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
              showFabToast('Chưa ghi nhận giọng nói. Nhấn giữ nút mic và nói sự cố!', 2500);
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

    function stopGPS() {
      if (gpsWatchId !== null) navigator.geolocation.clearWatch(gpsWatchId);
      gpsWatchId = null;
      waitingForGPS = false;
      userGPS = { isReal: false };
      lastFloodGPS = null;
    }

    function initGpsAndFloodCache() {
      const nowVn = getCurrentVnDateTime();
      const dateVal = (document.getElementById('departureDateInput') && document.getElementById('departureDateInput').value) || nowVn.dateStr;
      const timeVal = (document.getElementById('departureTimeInput') && document.getElementById('departureTimeInput').value) || nowVn.timeStr;
      const hSafeM = activeVehicle ? activeVehicle.h_safe_m : 0.20;
      const cached = readCachedGpsFloodMap(hSafeM, dateVal, timeVal);
      if (cached) {
        lastFloodGPS = { lat: cached.lat, lon: cached.lon };
        applyFloodMapPayload(cached.data);
      }
      refreshGPS();
    }

    function refreshGPS() {
      if (gpsWatchId !== null) return;
      const status = document.getElementById('gpsStatus');
      if (!navigator.geolocation) {
        status.textContent = 'Trình duyệt chưa hỗ trợ GPS. Hãy nhập tên đường.';
        if (!originIsManual && !currentM5FloodMap) refreshM5FloodMap();
        return;
      }
      waitingForGPS = true;
      status.textContent = 'Đang lấy tọa độ…';
      gpsWatchId = navigator.geolocation.watchPosition(
        ({coords}) => {
          waitingForGPS = false;
          const {latitude: lat, longitude: lon, accuracy} = coords;
          userGPS = {lat, lon, accuracy: Math.round(accuracy), isReal: true};
          status.textContent = 'Đã có tọa độ GPS';
          if (isSimulating) return;
          if (originIsManual) return;
          const isEn = currentLang === 'en';
          mapPoints.origin = {
            lat,
            lon,
            name: isEn ? 'Current location (GPS)' : 'Vị trí hiện tại (GPS)',
            subtitle: accuracy ? `GPS ±${Math.round(accuracy)} m` : '',
            isGps: true,
          };
          const origSel = document.getElementById('originSelect');
          if (origSel) origSel.value = 'map';
          updateSummaryText();
          const hasDest = Boolean(selectedPlace('dest', document.getElementById('destSelect')?.value || ''));
          if (!hasDest) {
            renderOriginOnlyMarker(lat, lon, { pan: !lastFloodGPS });
          }
          const distMoved = lastFloodGPS ? calculateDistanceM(lastFloodGPS.lat, lastFloodGPS.lon, lat, lon) : Infinity;
          if (currentM5FloodMap && lastFloodGPS && distMoved <= GPS_FLOOD_REFRESH_METERS) return;
          if (!lastFloodGPS) map.panTo([lat, lon]);
          lastFloodGPS = {lat, lon};
          if (hasDest) {
            executeRouting();
          } else {
            refreshM5FloodMap({ saveGpsCache: true });
          }
        },
        (error) => {
          const needsFallback = waitingForGPS || (error.code === 1 && userGPS.isReal);
          waitingForGPS = false;
          if (error.code === 1) stopGPS();
          status.textContent = 'Chưa có GPS. Bạn có thể nhập tên đường.';
          if (needsFallback && !originIsManual && !currentM5FloodMap) refreshM5FloodMap();
        },
        {maximumAge: 30000, timeout: 10000, enableHighAccuracy: true}
      );
    }

    if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
      window.addEventListener('pagehide', stopGPS);
      window.addEventListener('pageshow', event => {
        if (event.persisted) refreshGPS();
      });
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
        const sp = btn.querySelector('span');
        if (sp) sp.textContent = currentLang === 'en' ? 'Sending...' : 'Đang gửi...';
        btn.disabled = true;
      }

      let responseData = null;
      const here = /chỗ tôi|chỗ này|ở đây|ngay đây|vị trí hiện tại|vị trí của tôi|chỗ mình/i.test(text);
      const reportBody = new URLSearchParams({text});
      if (userGPS.isReal) {
        reportBody.set('lat', userGPS.lat);
        reportBody.set('lon', userGPS.lon);
      }
      try {
        const resp = await requestApi('/api/parse_hazard', {
          method: 'POST', body: reportBody,
        });
        if (resp.ok) {
          responseData = await resp.json();
        }
      } catch (e) {
        console.log('Server offline, using client-side fallback extractor:', e);
      }

      // Spam / unrecognised report: do not pin anything on the map
      const rejectIgnored = () => {
        if (here && !userGPS.isReal) {
          document.getElementById('gpsStatus').textContent = 'Hãy nhập tên đường hoặc bấm Dùng vị trí của tôi.';
        }
        if (!silentQuickMode && btn) {
          const sp = btn.querySelector('span');
          if (sp) sp.textContent = I18N_UI[currentLang].submitReportBtn;
          btn.disabled = false;
        }
        if (silentQuickMode) {
          showFabToast('Chưa nhận diện được địa điểm hoặc sự cố. Hãy nói rõ tên đường.', 3500);
        } else {
          const rc = document.getElementById('aiConsensusResult');
          const rs = document.getElementById('aiParsedSummary');
          const rp = document.getElementById('p7DetailText');
          if (rc && rs && rp) {
            rc.style.display = 'block';
            rs.textContent = 'Chưa nhận diện được địa điểm hoặc sự cố cụ thể.';
            rp.textContent = 'Vui lòng nêu tên đường (VD: "Ung Văn Khiêm ngập 30cm").';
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
        if (here && userGPS.isReal) {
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
        const numMatch = lower.match(/(\\d+(?:[.,]\\d+)?)\\s*(cm|phân|centimet|mét|m)(?![a-zà-ỹ])/);
        const ngapNumMatch = lower.match(/(?:ngập|lụt|lũ|sâu)\\s*(\\d+(?:[.,]\\d+)?)/);
        if (numMatch && numMatch[1]) {
          const val = parseFloat(numMatch[1].replace(',', '.'));
          const unit = numMatch[2] || '';
          if (unit === 'm' || unit === 'mét') {
            depth_cm = Math.round(val * 100);
          } else {
            depth_cm = Math.round(val);
          }
        } else if (ngapNumMatch && ngapNumMatch[1]) {
          const val = parseFloat(ngapNumMatch[1].replace(',', '.'));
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
        if (street === "Khu vực người dùng báo cáo" && (!hasHazardKeyword || !userGPS.isReal)) {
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
        const sp = btn.querySelector('span');
        if (sp) sp.textContent = I18N_UI[currentLang].submitReportBtn;
        btn.disabled = false;
      }

      // Concise Feedback
      const summaryLabel = `${responseData.parsed.street} · ${responseData.parsed.hazard_type === 'FLOOD' ? 'Ngập ' + responseData.parsed.depth_cm + ' cm' : responseData.parsed.hazard_type}`;
      if (silentQuickMode) {
        showFabToast(`Đã ghi nhận: ${summaryLabel}`, 3000);
      } else {
        const resultCard = document.getElementById('aiConsensusResult');
        const aiSummary = document.getElementById('aiParsedSummary');
        const p7Detail = document.getElementById('p7DetailText');
        if (resultCard && aiSummary && p7Detail) {
          resultCard.style.display = 'block';
          aiSummary.innerHTML = `Đã ghi nhận: <b>${escapeHtmlText(responseData.parsed.street)}</b> · ${responseData.parsed.hazard_type === 'FLOOD' ? 'Ngập ' + responseData.parsed.depth_cm + ' cm' : escapeHtmlText(responseData.parsed.hazard_type)}`;
          p7Detail.textContent = responseData.verified
            ? 'Đã hiển thị cảnh báo trên bản đồ.'
            : 'Đã gửi báo cáo thành công.';
        }
      }

      // Pin Hazard on Map
      const hLat = responseData.lat;
      const hLon = responseData.lon;
      const hCircle = L.circle([hLat, hLon], {
        radius: 80,
        color: '#ff3b30',
        fillColor: '#ff3b30',
        fillOpacity: 0.3,
        weight: 2
      }).addTo(map);

      const dynId = `dyn_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
      const hIcon = L.divIcon({
        className: 'new-hazard-pin',
        html: `<div style="background:#ff3b30; color:#fff; padding:4px 9px; border-radius:12px; font-size:11px; font-weight:700; display:inline-flex; align-items:center; gap:4px; box-shadow:0 3px 8px rgba(0,0,0,0.3); white-space:nowrap; cursor:pointer;" title="Ẩn ghim này">${IOS_ICONS.warning}<span>${responseData.parsed.hazard_type === 'FLOOD' ? 'Ngập ' + responseData.parsed.depth_cm + ' cm' : escapeHtmlText(responseData.parsed.hazard_type)}</span>${IOS_ICONS.xmark}</div>`,
        iconAnchor: [45, 12]
      });
      const hMarker = L.marker([hLat, hLon], { icon: hIcon }).addTo(map);

      const dynEntry = {
        id: dynId,
        type: responseData.parsed.hazard_type,
        street: responseData.parsed.street,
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
        // Hiding a marker does not withdraw a verified observation.
        executeRouting();
      };
      hMarker.on('click', removeDynHazard);
      hCircle.on('click', removeDynHazard);

      executeRouting();
      map.panTo([hLat, hLon]);

      if (!silentQuickMode) {
        setTimeout(() => {
          closeHazardModal();
        }, 1800);
      }
    }

    function renderHFAnalysisBadge(hf) {
      const badge = document.getElementById('hfAnalysisBadge');
      if (!badge) return;
      if (!hf || !hf.sentiment) {
        badge.style.display = 'none';
        badge.textContent = '';
        return;
      }
      badge.style.display = 'block';
      badge.replaceChildren();

      const header = document.createElement('div');
      header.style.fontWeight = '700';
      const urgColor = hf.urgency_level === 'CRITICAL' ? '#dc2626' : (hf.urgency_level === 'HIGH' ? '#d97706' : '#0f766e');
      header.style.color = urgColor;
      header.textContent = `🤗 Hugging Face AI: Mức độ ${hf.urgency_level} (${hf.actionable ? 'Tin có giá trị' : 'Tin nhiễu/than phiền'})`;

      const detail = document.createElement('div');
      detail.style.marginTop = '2px';
      const sentPct = Math.round((hf.sentiment.score || 0) * 100);
      const intentPct = Math.round(((hf.intent && hf.intent.score) || 0) * 100);
      const intentLabel = (hf.intent && hf.intent.top_label) || 'n/a';
      detail.textContent = `Cảm xúc: ${hf.sentiment.label} (${sentPct}%) • Ý định: ${intentLabel} (${intentPct}%) • Nguồn: ${hf.source}`;

      badge.appendChild(header);
      badge.appendChild(detail);
    }

    async function previewHFAnalysis() {
      const input = document.getElementById('hazardReportInput');
      const text = (input ? input.value : '').trim();
      const resultCard = document.getElementById('aiConsensusResult');
      const aiSummary = document.getElementById('aiParsedSummary');
      const p7Detail = document.getElementById('p7DetailText');
      if (!text) {
        if (resultCard && aiSummary && p7Detail) {
          resultCard.style.display = 'block';
          aiSummary.textContent = 'Nhập nội dung báo cáo hoặc nhận xét để phân tích bằng Hugging Face API.';
          p7Detail.textContent = '';
          renderHFAnalysisBadge(null);
        }
        return;
      }
      if (resultCard && aiSummary && p7Detail) {
        resultCard.style.display = 'block';
        aiSummary.textContent = 'Đang phân tích văn bản qua Hugging Face Inference API...';
        p7Detail.textContent = '';
      }
      try {
        const resp = await requestApi('/api/hf_analyze', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text })
        });
        const data = await resp.json();
        if (data.status === 'OK') {
          if (aiSummary && p7Detail) {
            aiSummary.textContent = `Phân tích hoàn tất cho: "${data.text}"`;
            p7Detail.textContent = data.notice ? `Ghi chú: ${data.notice}` : 'Kết nối Hugging Face Inference API thành công.';
          }
          renderHFAnalysisBadge(data);
        } else if (aiSummary) {
          aiSummary.textContent = `Lỗi phân tích HF: ${data.error || 'Unknown'}`;
        }
      } catch (e) {
        if (aiSummary) {
          aiSummary.textContent = 'Không kết nối được backend SmartRoute (hãy chạy python server.py).';
        }
      }
    }

    // =========================================================
    // Google Translate API & Bilingual Localization (VI <-> EN)
    // =========================================================
    let currentLang = (typeof localStorage !== 'undefined' && localStorage.getItem('smartroute_lang')) || 'vi';
    const googleTranslateCache = new Map();

    const I18N_UI = {
      vi: {
        title: 'SmartRoute',
        originPlaceholder: 'Điểm đi...',
        destPlaceholder: 'Điểm đến...',
        findRoute: 'Tìm đường',
        routeDetails: 'Chi tiết tuyến',
        startNav: 'Bắt đầu',
        stopNav: 'Dừng lại',
        alertTitle: 'CẢNH BÁO NGẬP PHÍA TRƯỚC',
        floodOverviewBtnTitle: 'Điểm ngập',
        avatarBtnTitle: 'Cài đặt & Phương tiện',
        fabTitle: 'Báo sự cố / Giữ để nói',
        settingsTitle: 'Cài đặt',
        usernameLabel: 'Tài khoản',
        vehicleLabel: 'Phương tiện',
        vehicleSearchPh: 'Tìm xe: Vision, SH, Wave, Vios...',
        addVehicleTitle: 'Thêm xe mới',
        vehicleNamePh: 'Tên xe',
        closeBtn: 'Đóng',
        saveBtn: 'Lưu',
        reportTitle: 'Báo sự cố',
        hazardTypeLabel: 'Loại sự cố',
        depthLabel: 'Mức nước',
        useGpsBtn: 'Vị trí của tôi',
        hazardInputPh: 'Mô tả vị trí hoặc sự cố...',
        cancelBtn: 'Hủy',
        submitReportBtn: 'Gửi báo cáo',
        floodModalTitle: 'Điểm ngập',
        showAllFloodsBtn: 'Xem bản đồ'
      },
      en: {
        title: 'SmartRoute',
        originPlaceholder: 'Start...',
        destPlaceholder: 'Destination...',
        findRoute: 'Directions',
        routeDetails: 'Route details',
        startNav: 'Start',
        stopNav: 'Stop',
        alertTitle: 'FLOOD ALERT AHEAD',
        floodOverviewBtnTitle: 'Flood spots',
        avatarBtnTitle: 'Settings & Vehicle',
        fabTitle: 'Report hazard / Hold to speak',
        settingsTitle: 'Settings',
        usernameLabel: 'Account',
        vehicleLabel: 'Vehicle',
        vehicleSearchPh: 'Search: Vision, SH, Wave, Vios...',
        addVehicleTitle: 'Add vehicle',
        vehicleNamePh: 'Vehicle name',
        closeBtn: 'Close',
        saveBtn: 'Save',
        reportTitle: 'Report',
        hazardTypeLabel: 'Hazard type',
        depthLabel: 'Water depth',
        useGpsBtn: 'My location',
        hazardInputPh: 'Describe location or hazard...',
        cancelBtn: 'Cancel',
        submitReportBtn: 'Send report',
        floodModalTitle: 'Flood spots',
        showAllFloodsBtn: 'View map'
      }
    };

    async function translateTextViaAPI(text, targetLang = currentLang, sourceLang = 'vi') {
      const clean = (text || '').trim();
      if (!clean || targetLang === sourceLang) return text;
      const cacheKey = `${sourceLang}:${targetLang}:${clean}`;
      if (googleTranslateCache.has(cacheKey)) return googleTranslateCache.get(cacheKey);

      try {
        const res = await requestApi('/api/translate', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text: clean, source: sourceLang, target: targetLang })
        });
        if (res.ok) {
          const data = await res.json();
          if (data.translated_text) {
            googleTranslateCache.set(cacheKey, data.translated_text);
            return data.translated_text;
          }
        }
      } catch (e) {
        // Fallback to direct Google Translate endpoint if opened as static file://
      }

      try {
        const gtxUrl = `https://translate.googleapis.com/translate_a/single?client=gtx&sl=${encodeURIComponent(sourceLang)}&tl=${encodeURIComponent(targetLang)}&dt=t&q=${encodeURIComponent(clean)}`;
        const res = await fetch(gtxUrl);
        if (res.ok) {
          const data = await res.json();
          const translated = (data[0] || []).map(seg => seg && seg[0]).filter(Boolean).join('');
          if (translated) {
            googleTranslateCache.set(cacheKey, translated);
            return translated;
          }
        }
      } catch (e) {
        console.log('Google Translate fallback error:', e);
      }
      return text;
    }

    async function translateDynamicNode(el, originalViText) {
      if (!el) return;
      if (currentLang === 'vi') {
        el.textContent = originalViText;
        return;
      }
      const translated = await translateTextViaAPI(originalViText, 'en', 'vi');
      if (currentLang === 'en' && el) {
        el.textContent = translated;
      }
    }

    function toggleLanguage() {
      applyLanguage(currentLang === 'vi' ? 'en' : 'vi');
    }

    async function applyLanguage(lang, syncToAccount = true) {
      currentLang = lang === 'en' ? 'en' : 'vi';
      if (typeof localStorage !== 'undefined') localStorage.setItem('smartroute_lang', currentLang);
      if (syncToAccount && typeof currentAuthUser !== 'undefined' && currentAuthUser && typeof syncAccountPreferences === 'function') {
        syncAccountPreferences({ preferred_lang: currentLang });
      }
      document.documentElement.lang = currentLang;
      const t = I18N_UI[currentLang];
      document.title = t.title;

      const viBtn = document.getElementById('langViBtn');
      const enBtn = document.getElementById('langEnBtn');
      if (viBtn && enBtn) {
        viBtn.classList.toggle('en-active', currentLang === 'vi');
        viBtn.style.background = currentLang === 'vi' ? '#eff6ff' : 'transparent';
        enBtn.classList.toggle('en-active', currentLang === 'en');
        enBtn.style.background = currentLang === 'en' ? '#eff6ff' : 'transparent';
      }
      const langLbl = document.getElementById('langLabelText');
      if (langLbl) langLbl.textContent = currentLang === 'en' ? 'Language' : 'Ngôn ngữ';

      if (speechRecognition) {
        speechRecognition.lang = currentLang === 'en' ? 'en-US' : 'vi-VN';
      }

      const setText = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
      const setPh = (id, val) => { const el = document.getElementById(id); if (el) el.placeholder = val; };
      const setTitle = (id, val) => { const el = document.getElementById(id); if (el) el.title = val; };

      setPh('originSearchBox', t.originPlaceholder);
      setPh('destSearchBox', t.destPlaceholder);
      setText('findRouteLabel', t.findRoute);
      setText('routeDetailsSummary', t.routeDetails);
      setText('simLabel', isSimulating ? t.stopNav : t.startNav);
      const simBtnEl = document.getElementById('btnSimulateDrive');
      if (simBtnEl) {
        const navLbl = isSimulating ? t.stopNav : t.startNav;
        simBtnEl.title = navLbl;
        simBtnEl.setAttribute('aria-label', navLbl);
      }
      setText('segLabelSafe', currentLang === 'en' ? 'Safe' : 'An toàn');
      setText('segLabelBalanced', currentLang === 'en' ? 'Normal' : 'Bình thường');
      setText('segLabelUrgent', currentLang === 'en' ? 'Fast' : 'Gấp');
      setTitle('floodOverviewBtn', t.floodOverviewBtnTitle);
      setTitle('avatarBtn', t.avatarBtnTitle);
      setTitle('swapOriginDestBtn', currentLang === 'en' ? 'Swap' : 'Đảo chiều');
      if (typeof updateAuthUI === 'function') updateAuthUI();
      setTitle('fabReportBtn', t.fabTitle);
      setPh('modalVehicleSearch', t.vehicleSearchPh);
      setPh('customVehNameInput', t.vehicleNamePh);
      setPh('hazardReportInput', t.hazardInputPh);

      const alertTitleEl = document.querySelector('.alert-banner-title');
      if (alertTitleEl) alertTitleEl.textContent = t.alertTitle;

      const loginModal = document.getElementById('loginModal');
      if (loginModal) {
        const mt = loginModal.querySelector('.modal-title');
        if (mt) mt.textContent = t.settingsTitle;
        setText('usernameLabelText', t.usernameLabel);
        setText('vehicleLabelText', t.vehicleLabel);
        const saveBtn = loginModal.querySelector('button[type="submit"]');
        if (saveBtn) saveBtn.textContent = t.saveBtn;
      }

      const hazardModal = document.getElementById('hazardModal');
      if (hazardModal) {
        const mt = hazardModal.querySelector('.modal-title');
        if (mt) mt.textContent = t.reportTitle;
        const chipLabels = hazardModal.querySelectorAll('.chip-label');
        if (chipLabels[0]) chipLabels[0].textContent = t.hazardTypeLabel;
        if (chipLabels[1]) chipLabels[1].textContent = t.depthLabel;
        const gpsSpan = hazardModal.querySelector('button[onclick="refreshGPS()"] span');
        if (gpsSpan) gpsSpan.textContent = t.useGpsBtn;
        const submitSpan = document.querySelector('#btnSubmitReport span');
        if (submitSpan) submitSpan.textContent = t.submitReportBtn;
        const hChips = hazardModal.querySelectorAll('#hazardTypeChips .chip span');
        const hChipLabels = currentLang === 'en'
          ? ['Flood', 'Roadblock', 'Traffic']
          : ['Ngập nước', 'Lô cốt', 'Kẹt xe'];
        hChips.forEach((sp, idx) => { if (hChipLabels[idx]) sp.textContent = hChipLabels[idx]; });
        const dChips = hazardModal.querySelectorAll('#depthChips .chip');
        const dChipLabels = ['~10 cm', '~30 cm', '~35 cm', '~50 cm'];
        dChips.forEach((c, idx) => { if (dChipLabels[idx]) c.textContent = dChipLabels[idx]; });
      }

      // Translate InfoHub modal, AI Flyout & Vehicle list
      const isEn = currentLang === 'en';
      setText('infoHubTitle', isEn ? 'Updates' : 'Bảng tin');
      const tabAdvSpan = document.querySelector('#tabBtnAdvisor span');
      const tabFldSpan = document.querySelector('#tabBtnFlood span');
      const tabRssSpan = document.querySelector('#tabBtnRss span');
      const tabWxSpan = document.querySelector('#tabBtnWeather span');
      if (tabAdvSpan) tabAdvSpan.textContent = isEn ? 'Best Time' : 'Giờ vàng';
      if (tabFldSpan) tabFldSpan.textContent = isEn ? 'Flood Spots' : 'Điểm ngập';
      if (tabRssSpan) tabRssSpan.textContent = isEn ? 'News' : 'Tin tức';
      if (tabWxSpan) tabWxSpan.textContent = isEn ? 'Weather' : 'Thời tiết';
      setTitle('weatherHeaderBtn', isEn ? 'Binh Thanh 7-Day Weather Forecast' : 'Dự báo thời tiết Bình Thạnh 7 ngày');
      const wxRefreshSpan = document.querySelector('#btnRefreshWeather span');
      if (wxRefreshSpan) wxRefreshSpan.textContent = isEn ? 'Refresh' : 'Làm mới';
      setText('weatherSourceNote', isEn ? 'Open-Meteo · Phu An Station' : 'Open-Meteo · Trạm Phú An');
      if (typeof renderWeatherForecastTab === 'function' && weatherForecastData) {
        renderWeatherForecastTab();
      }
      const applyGoldSpan = document.querySelector('#btnApplyGoldenTime span');
      if (applyGoldSpan) applyGoldSpan.textContent = isEn ? 'Use Best Time' : 'Áp dụng giờ vàng';
      setPh('floodStreetSearch', isEn ? 'Search street...' : 'Tìm tên đường...');
      setText('chipFilterFlooded', isEn ? 'Flooded' : 'Đang ngập');
      setText('chipFilterAll', isEn ? 'All' : 'Tất cả');
      const mapBtnSpan = document.querySelector('#btnShowFloodsOnMap span');
      if (mapBtnSpan) mapBtnSpan.textContent = isEn ? 'View Map' : 'Xem bản đồ';
      const rssInjectSpan = document.querySelector('#btnInjectRssMap span');
      if (rssInjectSpan) rssInjectSpan.textContent = isEn ? 'Update Map' : 'Cập nhật bản đồ';
      setText('aiFlyoutTitle', isEn ? 'AI Assistant' : 'Trợ lý AI');
      setPh('aiQueryInput', isEn ? 'e.g. Hang Xanh to Landmark 81 at 5pm' : 'VD: Hàng Xanh đến Landmark 81 lúc 17h');
      setTitle('aiFlyoutSearchBtn', isEn ? 'Search' : 'Tìm đường');
      if (typeof renderModalVehicleList === 'function') renderModalVehicleList(VEHICLE_CATALOG);
      if (typeof updateCurrentVehicleDisplay === 'function') updateCurrentVehicleDisplay();
      if (typeof communitySnapshot !== 'undefined' && typeof renderVerifiedFloodOverlays === 'function') {
        renderVerifiedFloodOverlays(communitySnapshot);
      }

      if (currentRouteList && currentRouteList.length > selectedRouteIndex) {
        const r = currentRouteList[selectedRouteIndex];
        const etaTimeEl = document.getElementById('etaTime');
        if (etaTimeEl) {
          const minUnit = currentLang === 'en' ? 'min' : 'phút';
          const drySuffix = r.hasFlood ? (currentLang === 'en' ? ' (dry)' : ' khi khô') : '';
          etaTimeEl.style.display = '';
          etaTimeEl.innerText = `${r.etaMinutes} ${minUnit}${drySuffix}`;
        }
        currentRouteList.forEach((rt, idx) => {
          const badge = document.getElementById(`appleCallout_${idx}`);
          if (badge) {
            const timeEl = badge.querySelector('.apple-callout-time');
            const tagEl = badge.querySelector('.apple-callout-tag');
            if (timeEl) timeEl.textContent = `${rt.etaMinutes} ${currentLang === 'en' ? 'min' : 'phút'}`;
            if (tagEl) {
              tagEl.textContent = rt.hasFlood
                ? (currentLang === 'en' ? `Dry · Flood ${rt.dynamicDepthCm} cm` : `Khi khô · Ngập ${rt.dynamicDepthCm} cm`)
                : (currentLang === 'en' ? (rt.title === 'Tuyến thay thế' ? 'Alternative' : (rt.title === 'So sánh khi khô' ? 'Dry baseline' : 'Fastest route')) : rt.title);
            }
          }
        });
      } else {
        const etaTimeEl = document.getElementById('etaTime');
        const etaDistEl = document.getElementById('etaDistance');
        const noticeElCheck = document.getElementById('routingNotice');
        if (!noticeElCheck || noticeElCheck.hidden) {
          if (etaTimeEl) { etaTimeEl.textContent = ''; etaTimeEl.style.display = 'none'; }
          if (etaDistEl) etaDistEl.textContent = currentLang === 'en' ? 'Select destination' : 'Chọn điểm đến';
        }
      }

      const floodModal = document.getElementById('floodOverviewModal');
      if (floodModal) {
        const mt = floodModal.querySelector('.modal-title');
        if (mt) mt.textContent = t.floodModalTitle;
        const showAllBtn = floodModal.querySelector('button[onclick="showAllFloodZonesOnMap()"]');
        if (showAllBtn) showAllBtn.textContent = t.showAllFloodsBtn;
        const closeFloodBtn = floodModal.querySelector('button[onclick="closeFloodOverviewModal()"]');
        if (closeFloodBtn && closeFloodBtn.textContent !== '✕') closeFloodBtn.textContent = t.closeBtn;
      }

      // Translate dynamic routing notice & flood overview list via Google Translate API
      const noticeEl = document.getElementById('routingNotice');
      if (noticeEl && !noticeEl.hidden && noticeEl.textContent.trim()) {
        if (!noticeEl.dataset.viText) noticeEl.dataset.viText = noticeEl.textContent;
        translateDynamicNode(noticeEl, noticeEl.dataset.viText);
      }
      if (floodModal && floodModal.style.display === 'flex') {
        renderFloodOverviewList();
      }
      updateSummaryText();
    }

    document.addEventListener('DOMContentLoaded', function() {
      initMap();
      initVehicleCatalog();
      if (typeof prewarmSpeechVoices === 'function') prewarmSpeechVoices();
      setCurrentTime(true);
      startLiveClockSync();
      applyLanguage(currentLang, false);
      loadAuthSession();
      clearRouteDisplayForFloodOnly(null);
      initGpsAndFloodCache();
      setTimeout(() => {
        if (typeof loadBinhThanhWeatherForecast === 'function') {
          loadBinhThanhWeatherForecast(false, true);
        }
      }, 250);
    });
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
