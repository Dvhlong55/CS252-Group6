# Week 9 Report: Point of No Return (PNR) & Cross-Platform Mobile Web Telemetry

- **Thành viên thực hiện:** Trần Đức Toàn (`25125091`) — Phụ trách **M3 Signals & Alerts**
- **Nhánh phát triển:** `feat/traffic-alert-system`
- **Tích hợp từ:** `origin/demo_fix` (Week 9 UI/Server baseline) + `origin/feat/flood-predictor` (M5 `SafetyBufferStatus` / `dH/dt`)

---

## 1. Kiến trúc "Point of No Return" (PNR Alert Logic)

### 1.1 Kết hợp Vị trí xe + Tốc độ nước dâng ($\frac{dH}{dt}$) + Mạng lưới ngã tư
Thay vì chỉ cảnh báo khoảng cách tĩnh, mô-đun [`src/smartroute/alerts/point_of_no_return.py`](../../src/smartroute/alerts/point_of_no_return.py) tích hợp đầu ra từ M5 ([`src/flood_predictor/safety_buffer.py`](../../src/flood_predictor/safety_buffer.py)) để dự báo bẫy ngập trước khi xe tiến vào đoạn đường ngập sâu:

1. **Tính Safety Buffer trên từng cạnh sắp tới:**
   $$t_{\text{unsafe}} = \frac{\max(0, H_{\text{safe}} - H_{\text{entry}})}{dH/dt}, \qquad \text{Safety Buffer} = t_{\text{unsafe}} - \frac{L_{\text{edge}}}{v_{\text{xe}}}$$
   Khi $\text{Safety Buffer} \le 0$ (`CRITICAL`) hoặc $H_{\text{entry}} > H_{\text{safe}}$ (`UNSAFE_NOW`), đoạn đường phía trước được đánh dấu là ngưỡng không thể quay đầu.
2. **Tìm Ngã tư Thoát hiểm Cuối cùng (Upstream Escape Junction):**
   Hàm `evaluate_point_of_no_return` (và phiên bản đồ thị nhúng trình duyệt `findBrowserEscapeJunction` trong [`src/smartroute/routing/browser.js`](../../src/smartroute/routing/browser.js)) quét ngược từ đoạn đe dọa về vị trí hiện tại của xe để tìm **ngã tư an toàn gần nhất còn hướng rẽ khác** (ưu tiên hướng rẽ/né ngập trước, chỉ fallback về quay đầu U-turn nếu là ngõ cụt).
3. **API trực tuyến & Fallback ngoại tuyến:**
   - Endpoint `GET`/`POST /api/point_of_no_return` tại [`server.py`](../../server.py) nhận tọa độ xe, vận tốc, tỷ lệ mưa hoặc `dh_dt_cm_per_min`, thông số gầm xe và danh sách cạnh sắp đi để trả về JSON chuẩn hóa (`PointOfNoReturnAlert.to_dict(platform=...)`).
   - Trên giao diện [`smartroute_demo.html`](../../smartroute_demo.html) (sinh bởi [`build_ui.py`](../../build_ui.py)), nút **`⚡ Bơm mưa`** (hiển thị khi đang dẫn đường) gọi `/api/point_of_no_return` (có fallback client sang `findBrowserEscapeJunction`), vẽ marker **`🚪 Lối thoát hiểm`** + nhánh rẽ nét đứt màu xanh ngọc, phát cảnh báo PNR khẩn và tự động tái định tuyến tránh đoạn ngập đột ngột.

---

## 2. Mobile Web Telemetry & Tương thích chéo nền tảng (Android / Safari iOS)

| Thành phần | Cơ chế triển khai | File nguồn |
| :--- | :--- | :--- |
| **Live GPS Telemetry** | `navigator.geolocation.watchPosition()` (bật qua nút **`📡 GPS`** trong thanh điều hướng), kiểm tra ngữ cảnh bảo mật HTTPS/`localhost`, cập nhật góc xoay icon dẫn đường và quét cảnh báo ngập theo vị trí thực tế | [`build_ui.py`](../../build_ui.py), [`src/smartroute/alerts/voice.py`](../../src/smartroute/alerts/voice.py) |
| **Safari iOS Audio Unlock** | Hàm `unlockMobileAudioAndSpeech()` chạy **đồng bộ ngay dòng đầu tiên** khi người dùng chạm nút **`Bắt đầu dẫn đường`** (trước mọi `await`), khởi tạo/resume `AudioContext` và mồi `SpeechSynthesisUtterance` rỗng để Safari cấp quyền phát âm thanh bất đồng bộ trong quá trình chạy xe | [`build_ui.py`](../../build_ui.py), [`src/smartroute/alerts/voice.py`](../../src/smartroute/alerts/voice.py) |
| **Chọn giọng Tiếng Việt chuẩn** | `selectVietnameseVoice()` ưu tiên giọng `vi-VN` tự nhiên (`Linh`, `HoaiMy`, `NamMinh`, `Google`, `Apple/Siri`) và pre-warm `speechSynthesis.getVoices()` khi tải trang | [`build_ui.py`](../../build_ui.py), [`src/smartroute/alerts/voice.py`](../../src/smartroute/alerts/voice.py) |
| **Phản hồi Android vs iOS** | Hàm `resolve_platform_modalities()` trong Python & `triggerPlatformFeedback()` trong JS: **Android** giữ rung phần cứng (`navigator.vibrate`) + chuông Web Audio + Giọng nói; **iOS Safari** thay thế kênh rung bằng **Nháy viền màn hình toàn khung (`#iosVisualFlashOverlay`)** + chuông cảnh báo Web Audio 2 nhịp + Giọng nói | [`src/smartroute/alerts/proximity.py`](../../src/smartroute/alerts/proximity.py), [`build_ui.py`](../../build_ui.py) |
| **Minh bạch Webster Delay** | Thanh trạng thái ETA hiển thị trực tiếp thời gian lăn bánh + tổng giây chờ đèn Webster (`#etaWebsterBreakdown`) | [`build_ui.py`](../../build_ui.py) |

---

## 3. Kiểm thử & Xác minh tự động

- Bộ test đơn vị cho động cơ PNR, thích ứng Android/iOS và chuẩn hóa giọng nói:
  `tests/routing/test_point_of_no_return.py`
- Bộ test tích hợp HTTP `/api/point_of_no_return`, `/api/route`, biên dịch UI `smartroute_demo.html` và Node VM trên đồ thị Bình Thạnh:
  `tests/routing/test_ponr_server_ui.py`
- Lệnh chạy xác minh:
  ```powershell
  $env:PYTHONPATH="$PWD\src"
  .venv\bin\python.exe build_ui.py --repo-only
  .venv\bin\python.exe -m unittest -v tests/routing/test_webster_signal.py tests/routing/test_traffic_alert.py tests/routing/test_webster_lookup.py tests/routing/test_point_of_no_return.py tests/routing/test_ponr_server_ui.py
  node tests/routing/browser_graph_probe.cjs
  ```

---

## 4. Phần việc thực địa cần thành viên thực hiện trực tiếp ngoài trời

*(AI không thể giả lập ảnh chụp điện thoại thực tế hoặc GPS chạy ngoài đường — vui lòng hoàn tất 2 mục sau khi đi thực địa):*

1. **Thu thập Ground Truth Google Maps — Trục Bán đảo Thanh Đa – Bình Quới:**
   - Chụp ảnh màn hình app Google Maps hiển thị rõ tuyến đường, ETA (phút), màu giao thông và giờ trên máy.
   - Lưu ảnh vào [`data/gmaps_ground_truth/screenshots/duc_toan/`](../../data/gmaps_ground_truth/screenshots/duc_toan/) và điền các dòng tương ứng vào [`data/gmaps_ground_truth/gmaps_trips.csv`](../../data/gmaps_ground_truth/gmaps_trips.csv) theo [`data/gmaps_ground_truth/README.md`](../../data/gmaps_ground_truth/README.md):
     - Ngày khô: 3 khung giờ (`07:30–08:30`, `12:00–13:00`, `17:30–18:30`), tần suất 3 ngày/lần.
     - Ngày mưa / triều cường: cố gắng ghi nhận 10 mẫu để bắt các đoạn Thanh Đa bị ngập mà Google Maps vẫn chỉ dẫn xe đi vào.
2. **Quay 1 video test ngoài đường thật bằng điện thoại (dự phòng thuyết trình):**
   - Chạy `python server.py` trên laptop, mở tunnel HTTPS (ví dụ `ngrok http 5500` hoặc `cloudflared tunnel --url http://localhost:5500`) hoặc URL Streamlit HTTPS để điện thoại được phép kích hoạt `navigator.geolocation.watchPosition()`.
   - Mở web trên điện thoại (iPhone Safari hoặc Android Chrome), bấm **`Bắt đầu dẫn đường`** để mở khóa âm thanh, bật **`📡 GPS`**, quay lại màn hình + loa phát cảnh báo khi tiếp cận điểm ngập/mô phỏng **`⚡ Bơm mưa`**.
