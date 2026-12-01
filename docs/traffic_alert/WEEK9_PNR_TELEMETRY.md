# M3/M12 Report: Point of No Return (PNR) & Cross-Platform Mobile Web Telemetry

- **Thành viên thực hiện:** Trần Đức Toàn (`25125091`) — Phụ trách **M3 Signals & Alerts (M12)**
- **Nhánh phát triển:** `feat/traffic-alert-system` (đã merge `origin/main` Week 10 Final `d8812b4` và kết nối đồng bộ)

---

## 1. Kiến trúc "Point of No Return" (PNR) & Kết nối với M5 `main`

- **Thư viện lõi `smartroute.alerts`** ([point_of_no_return.py](../../src/smartroute/alerts/point_of_no_return.py), [proximity.py](../../src/smartroute/alerts/proximity.py), [voice.py](../../src/smartroute/alerts/voice.py)):
  - Tích hợp chuẩn QĐ15 (`LOOKAHEAD_DISTANCE_M = 100.0`, `LOOKAHEAD_TIME_S = 30.0`, `depth >= H_safe`) từ `origin/main` cùng các hàm `evaluate_point_of_no_return()`, `estimate_rain_rising_rate_mps()` và `alert_from_safety_assessment()` (kết nối với M5 `RouteSafetyAssessment`).
- **Tương thích hoàn toàn với backend M5 trên `main` (`/api/safety_buffer` & FastAPI `run_web.py`):**
  - Khi chạy online cùng [server.py](../../server.py) hoặc FastAPI ([run_web.py](../../run_web.py)), UI giữ nguyên luồng gọi `/api/safety_buffer` và hiển thị `m5PonrLayers` từ M5 mà không làm thay đổi API/benchmark W10.
  - Khi chạy ngoại tuyến / nhúng tĩnh không có backend, hàm `findBrowserEscapeJunction()` trong [`src/smartroute/routing/browser.js`](../../src/smartroute/routing/browser.js) tự tính ngã tư thoát hiểm cuối cùng trên đồ thị trình duyệt và vẽ lên `m5PonrLayers`.

---

## 2. Mobile Web Telemetry & Tương thích chéo nền tảng (Android / Safari iOS)

Đã kết nối trực tiếp vào **cả hai giao diện** của `main` ([build_ui.py](../../build_ui.py) → [smartroute_demo.html](../../smartroute_demo.html) và FastAPI User UI [`web/static/js/gps_nav.js`](../../web/static/js/gps_nav.js)):

| Thành phần | Cơ chế triển khai | File nguồn |
| :--- | :--- | :--- |
| **Safari iOS Audio Unlock** | Hàm `unlockMobileAudioAndSpeech()` / `unlockAudioAndSpeech()` chạy **đồng bộ ngay lúc bấm nút bắt đầu dẫn đường** (trước mọi `await`) để trình duyệt Safari iOS cấp quyền cho `AudioContext` và `speechSynthesis` | [build_ui.py](../../build_ui.py), [`web/static/js/gps_nav.js`](../../web/static/js/gps_nav.js) |
| **Chọn giọng Tiếng Việt `vi-VN`** | `selectVietnameseVoice()` ưu tiên giọng tiếng Việt tự nhiên (`Linh`, `HoaiMy`, `NamMinh`, `Google`, `Apple/Siri`) và pre-warm `speechSynthesis.getVoices()` khi tải trang | [build_ui.py](../../build_ui.py), [`web/static/js/gps_nav.js`](../../web/static/js/gps_nav.js), [voice.py](../../src/smartroute/alerts/voice.py) |
| **Phản hồi Android vs iOS** | `resolve_platform_modalities()` & `triggerPlatformFeedback()` / `triggerIosVisualFlash()`: **Android** giữ rung phần cứng (`navigator.vibrate`) + chuông Web Audio + Giọng nói; **iOS Safari** thay thế kênh rung bằng **Nháy viền màn hình toàn khung** + chuông cảnh báo Web Audio + Giọng nói | [proximity.py](../../src/smartroute/alerts/proximity.py), [build_ui.py](../../build_ui.py), [`web/static/js/gps_nav.js`](../../web/static/js/gps_nav.js) |
| **Sửa lỗi cứng khoảng cách 50m** | `triggerHapticAndVoiceAlert` dùng khoảng cách thực `Math.round(distM)` cho cả tiêu đề banner lẫn câu đọc giọng nói thay cho chuỗi `"50 mét"` cũ | [build_ui.py](../../build_ui.py) |

---

## 3. Kiểm thử xác minh sau khi merge `main`

- Unit & Integration tests:
  - [`tests/routing/test_point_of_no_return.py`](../../tests/routing/test_point_of_no_return.py): kiểm tra động cơ PNR, cầu nối M5 `RouteSafetyAssessment`, adapter `resolve_platform_modalities()` và helper JS.
  - [`tests/routing/test_ponr_server_ui.py`](../../tests/routing/test_ponr_server_ui.py): kiểm tra bảo toàn mọi bất biến Week 10 `main` trong `smartroute_demo.html`, chạy Node VM giả lập Safari iOS kiểm thử `findBrowserEscapeJunction`, và kiểm tra cú pháp [`web/static/js/gps_nav.js`](../../web/static/js/gps_nav.js).
- Lệnh chạy xác minh:
  ```powershell
  $env:PYTHONUTF8="1"
  $env:PYTHONPATH="$PWD\src"
  .venv\bin\python.exe build_ui.py --repo-only
  .venv\bin\python.exe -m unittest -v tests/routing/test_webster_signal.py tests/routing/test_traffic_alert.py tests/routing/test_webster_lookup.py tests/routing/test_point_of_no_return.py tests/routing/test_ponr_server_ui.py
  node tests/routing/browser_graph_probe.cjs
  node tests/routing/browser_threshold_probe.cjs
  ```
