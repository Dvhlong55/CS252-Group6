# Kế Hoạch Nâng Cấp Hệ Thống — SmartRoute Advanced System (v2.0)

> **Mục tiêu:** Nâng cấp hệ thống từ một công cụ tìm đường đơn lẻ thành **Trợ lý Định tuyến Đô thị Thông minh (Smart Virtual Assistant)** có chiều sâu về **Tư duy Tính toán (Computational Thinking)**, đáp ứng trực tiếp góp ý của giảng viên trong [claim.md](claim.md) (*tăng Thinking Difficulty, bổ sung Pattern và liên kết rõ sang Decomposition/Solution*).

---

## I. Kiến Trúc Nâng Cấp Core Algorithms & CT Thinking

### 1. Departure-Time Optimization *(Tối ưu Giờ khởi hành)*
* **Bản chất CT:** Spatial-Temporal Reasoning & Search Space Expansion.
* **Cơ chế kỹ thuật:**
  - Thay vì cố định $t_0 = t_{\text{now}}$, mở rộng $t_0$ thành biến quyết định trong cửa sổ $[t_{\text{now}}, t_{\text{now}} + \Delta T]$ (ví dụ bước nhảy $\delta = 15\text{ phút}$ trong 2 giờ tới).
  - Chạy đánh giá hàm mục tiêu trên đồ thị phụ thuộc thời gian $G(V, E, W(t))$ kết hợp **biểu đồ thủy triều** và **hồ sơ kẹt xe $C_{\text{traffic}}(t)$**.
* **Đầu ra cho người dùng:** Biểu đồ khuyến nghị thời điểm xuất phát (Ví dụ: *"Đi lúc 17:00 mất 55 phút và qua 2 điểm ngập; lùi sang 17:45 khi triều rút/tan tầm chỉ mất 22 phút"*).

### 2. Multi-Modal Hub Transfer *(Chuyển tiếp Phương tiện Công cộng / Trên cao)*
* **Bản chất CT:** Graph Augmentation (mở rộng không gian trạng thái) & Abstraction. Giải quyết triệt để **9% chuyến `NO_SAFE_ROUTE`** ở kịch bản $V_3$.
* **Cơ chế kỹ thuật:**
  - Bổ sung tập đỉnh trung chuyển $V_{\text{hub}}$ (bãi gửi xe cao ráo, trạm Metro trên cao, trạm xe buýt, điểm đón xe công nghệ gầm cao) với cạnh chuyển đổi phương thức (*transfer edge*).
  - Khi mọi tuyến đường cho xe cá nhân ($H_{\text{safe}} = 0.20\text{ m}$) bị chặn, thuật toán tách lộ trình thành 2 chặng:
    - **Chặng 1:** Xe máy từ $A \rightarrow v_{\text{hub}}$ (vùng cao ráo gần điểm ngập nhất).
    - **Chặng 2:** Chuyển sang phương tiện công cộng / đi bộ cầu vượt / xe gầm cao ($H_{\text{safe}} = 0.50\text{ m}$) từ $v_{\text{hub}} \rightarrow B$.
* **Giá trị thực tế:** Lợi dụng ưu thế gầm cao hoặc tuyến trên cao của phương tiện công cộng thay vì cố liều đi xe cá nhân.

### 3. Dynamic Re-routing & "Point of No Return" Alert *(Cảnh báo Điểm Không Thể Quay Đầu)*
* **Bản chất CT:** Real-Time State Tracking, Deontic Reasoning & Safety Buffer.
* **Cơ chế kỹ thuật:**
  - Cập nhật trọng số cạnh tức thì qua **In-Memory Delta Overlay** khi có mưa đột ngột hoặc triều cường dâng.
  - Tính toán **Safety Buffer** tại mỗi nút giao phía trước vùng trũng: so sánh thời gian xe dự kiến đi hết đoạn trũng với tốc độ dâng nước $\frac{dH}{dt}$.
* **Giá trị thực tế:** Cảnh báo ngay tại ngã tư cuối cùng trước khi vào đoạn ngập để người dùng rẽ nhánh thoát hiểm, tránh kẹt giữa đoạn đường không thể quay đầu.

### 4. Multi-Stop Errand Routing *(Tối ưu Đa Điểm Dừng theo Thời Gian Ngập)*
* **Bản chất CT:** Combinatorial Optimization — mở rộng từ $A^*$ đơn đích sang **Time-Dependent TSP with Hard Safety Constraints**.
* **Cơ chế kỹ thuật:**
  - Người dùng nhập nhiều điểm cần ghé (ví dụ: Đón con ở $C$, mua đồ ở $D$, về nhà $B$).
  - Hệ thống tính ma trận chi phí phụ thuộc thời gian giữa các điểm và sắp xếp lại thứ tự ghé thăm.
* **Giá trị thực tế:** Nếu $C$ đang ngập nhưng 1 tiếng nữa rút, còn $D$ đang khô nhưng sắp ngập $\implies$ tự động đảo thứ tự thành $A \rightarrow D \rightarrow C \rightarrow B$.

---

## II. Giao Diện Trợ Lý Ảo, Dữ Liệu Báo Chí & Web Mobile Telemetry

### 5. AI Natural Language Interface + Guardrails
* **Vai trò AI (Đúng nguyên tắc môn học):** LLM đóng vai trò **Semantic Parser** (không tự đoán đường đi), kết hợp **Guardrails** kiểm chứng chặt chẽ:
  - **Luồng 1 (User Query):** Câu tự nhiên (*"Tầm 5h chiều chạy Vision từ Hàng Xanh qua Thảo Điền..."*) $\rightarrow$ JSON chuẩn `{origin, destination, departure_time, vehicle, H_safe, alpha}`.
  - **Luồng 2 (Crowdsourcing):** Tin báo tự do $\rightarrow$ Trích xuất tên đường + độ sâu $\rightarrow$ Đẩy qua bộ lọc đồng thuận chống tin giả ($P_4$) trước khi ghi vào Delta Overlay.

### 6. Lightweight Multi-Source News Ingestion *(Báo Điện Tử RSS)*
* **Cơ chế kỹ thuật:** Dùng `feedparser` quét RSS chính thống (VnExpress, Tuổi Trẻ, Thanh Niên, Người Lao Động), lọc thô từ khóa (`ngập`, `triều cường`, `kẹt xe`, `TP.HCM`/`Bình Thạnh`) để tiết kiệm token, rồi đẩy qua hàm `parse_unstructured_hazard()`.
* **Fallback Demo:** Chuẩn bị sẵn 2–3 bài báo ngập lịch sử làm dữ liệu dự phòng nếu ngày thuyết trình trời nắng ráo không có tin ngập mới.

### 7. Mobile Web Telemetry & Hardware Alerts *(HTML5 / Web APIs)*
Nhúng trực tiếp vào Streamlit (`streamlit.components.v1.html` / `streamlit-js-eval`) qua **HTTPS**:
* **GPS Tracking:** `navigator.geolocation.watchPosition()` bám sát tọa độ thực tế.
* **Voice Alert:** `window.speechSynthesis` đọc cảnh báo tiếng Việt (`vi-VN`) khi cách điểm ngập/ổ gà $< 100\text{ m}$ *(cần nút "Start Navigation" để mở khóa âm thanh trên iOS)*.
* **Vibration & Pothole Detection:** `DeviceMotionEvent` đo lực xóc trục Z (ổ gà); `navigator.vibrate` trên Android, thay bằng **Visual Flash + Web Audio Beep** trên iOS (do Safari chặn rung).

---

## III. Đánh Giá Độ Khả Thi & Lộ Trình Triển Khai

| STT | Hạng mục nâng cấp | Độ khả thi | Mức độ khó (Code / CT) | Rủi ro chính & Cách khắc phục | Mức ưu tiên (Nên làm) |
| :-: | :--- | :---: | :---: | :--- | :---: |
| **1** | **Departure-Time Optimization** | **Rất cao (95%)** | Thấp / **CT rất cao** | Chỉ cần chạy vòng lặp $A^*$ qua 5–8 mốc $t_0$ ($< 100\text{ ms}$ tổng cộng). Vẽ biểu đồ cột theo giờ cực kỳ trực quan. | **BẮT BUỘC (Must-Have)** |
| **2** | **AI NL Interface + Guardrails** | **Rất cao (95%)** | Trung bình / **CT cao** | API LLM chậm/mất mạng $\rightarrow$ Đã có Regex Fallback offline trong 0.2s. | **BẮT BUỘC (Must-Have)** |
| **3** | **RSS News Ingestion** | **Rất cao (95%)** | Rất thấp (~30 dòng) | Ngày demo không có bão $\rightarrow$ Dùng 2–3 link báo lịch sử làm Fallback. | **BẮT BUỘC (Must-Have)** |
| **4** | **Multi-Modal Hub Transfer** | **Cao (85%)** | Trung bình / **CT cực cao** | Không cần nối dữ liệu vé xe buýt thật; chỉ cần gán ~5–10 điểm $V_{\text{hub}}$ cố định ở Bình Thạnh (Hàng Xanh, Bến xe Miền Đông, ga Metro) vào đồ thị. | **NÊN LÀM (Should-Have)** |
| **5** | **Dynamic Re-routing & Point of No Return** | **Khá cao (80%)** | Trung bình / **CT cao** | Khó ở bước demo di chuyển thật $\rightarrow$ Dùng nút *Simulate Drive* trượt thanh tiến trình kết hợp bấm nút *"Bơm kịch bản mưa đột ngột"* để trigger cảnh báo thoát hiểm ngay trên màn hình. | **NÊN LÀM (Should-Have)** |
| **6** | **Multi-Stop Errand Routing** | **Trung bình (70%)** | Khá cao / **CT cao** | Giới hạn số điểm dừng $K \le 4$ (vét cạn $4! = 24$ hoán vị, chạy $< 0.3\text{s}$), tuyệt đối không làm TSP lớn gây quá tải. | **CÂN NHẮC (Could-Have)** |
| **7** | **Mobile Web Telemetry (iOS/Android)** | **Trung bình (65%)** | Trung bình (UI/Browser) | Bắt buộc phải có HTTPS (ngrok/Cloudflare Tunnel), giữ sáng màn hình iPhone, dễ lỗi quyền Safari lúc demo live. Nên quay sẵn 1 video chạy ngoài đường làm backup, trên lớp dùng nút mô phỏng. | **CÂN NHẮC (Bonus Demo)** |
