# BẢNG PHÂN CÔNG NHIỆM VỤ TUẦN 09 (WEEK 09)
## NÂNG CẤP HỆ THỐNG SMARTROUTE v2.0 & CHUẨN HÓA SLIDE THEO PHẢN HỒI GIẢNG VIÊN

**Dự án:** *Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time (SmartRoute)*  
**Nhóm:** Nhóm 06 — Lớp APCS/CS252  
**Tài liệu tham chiếu:** [claim.md](claim.md) | [experience.md](experience.md) | [AdvancedSystem.md](AdvancedSystem.md)

---

## I. MỤC TIÊU TRỌNG TÂM TUẦN 09

1. **Nâng cấp chiều sâu Tư duy Tính toán (Thinking Difficulty & Patterns):** Triển khai các tính năng cốt lõi từ [AdvancedSystem.md](AdvancedSystem.md):
   - **Departure-Time Optimization** (Tìm giờ xuất phát tối ưu theo thủy triều & giờ cao điểm).
   - **Multi-Modal Hub Transfer ($V_{\text{hub}}$)** (Giải quyết 9% chuyến `NO_SAFE_ROUTE` bằng chuyển tiếp xe buýt/Metro/bãi xe trên cao).
   - **Dynamic Re-routing & Point of No Return Alert** (Cảnh báo rẽ thoát hiểm trước khi vào vùng ngập).
   - **AI Semantic Parser + Guardrails & RSS Báo chí** (Hoàn thiện vai trò *Smart Virtual Assistant*).
2. **Xây dựng Bộ Dữ Liệu Đối Sánh Thực Tế (Human Ground Truth):** Toàn nhóm (7 người) cùng thu thập dữ liệu ETA từ Google Maps tại Quận Bình Thạnh qua 3 khung giờ (đặc biệt ưu tiên ngày mưa).
3. **Chuẩn hóa Slide Thuyết Trình Final:** Áp dụng đúng nhận xét của thầy trong [claim.md](claim.md) và mạch 6 bước trong [experience.md](experience.md).

---

## II. PHÂN CÔNG CHI TIẾT CHO 7 THÀNH VIÊN

### 1. ĐỖ VIẾT HOÀNG LONG (`25125024`) — Team Leader, Điều phối Data, UI & Slide Architecture
- **Nhánh phụ trách:** `feat/streamlit-demo` & `demo`
- **Điều phối dữ liệu:** Trực tiếp tạo Google Sheets chung và điều phối **cả 7 thành viên săn data Google Maps** (10 chuyến/người/ngày chia theo 7 trục đường).
- **Code & Tích hợp (`src/main.py` / Streamlit UI):**
  1. Gắn **Ô nhập liệu Hội thoại AI** (User Query bằng ngôn ngữ tự nhiên $\rightarrow$ gọi `parse_user_query()` của Nguyên Phúc và hiển thị JSON đã trích xuất lên UI để minh chứng Guardrails).
  2. Vẽ **Biểu đồ Khuyến nghị Giờ Khởi Hành (Departure-Time Chart)** hiển thị trực quan độ chênh lệch ETA & số điểm ngập theo từng mốc giờ (từ module của Thái Bảo).
  3. Gắn nút **"📰 Quét tin ngập từ Báo chí (RSS)"** trên Sidebar và nút **"Bắt đầu dẫn đường / Bơm mưa đột ngột"** để demo *Point of No Return* ngay trên bản đồ.
- **Tài liệu & Slide (Theo [claim.md](claim.md) & [experience.md](experience.md)):**
  - Viết lại phần mở đầu bằng **ngôn ngữ tự nhiên (3–4 dòng)** theo đúng mẫu thầy yêu cầu + **Sample Input/Output**.
  - Đặt Slide 1 & Slide mới về **Inputs/Outputs + Data Types** dưới tiêu đề *"Abstraction of Problem Definition into Formal Specification"*.
  - Tái cấu trúc phần **Pattern Recognition**: nối từng Pattern với Solution và chỉ rõ Pattern nào sinh ra **Decomposition**.

---

### 2. NGUYỄN THÁI BẢO (`25125051`) — Core Routing & Multi-Modal Graph
- **Nhánh phụ trách:** `feat/osm-routing-week8` (hoặc tạo `feat/routing-v2`)
- **Module:** `src/smartroute/routing/` (`search.py`, `temporal.py`, `graph_builder.py`, `alternatives.py`)
- **Nhiệm vụ Code:**
  1. **Departure-Time Optimization:** Viết hàm tìm kiếm qua cửa sổ $[t_{\text{now}}, t_{\text{now}} + \Delta T]$ (bước nhảy 15 phút trong 2 giờ tới) trên đồ thị $G(V, E, W(t))$, trả về danh sách `[(t_0, ETA, flood_segments, path), ...]` để Long vẽ biểu đồ.
  2. **Multi-Modal Hub Transfer ($V_{\text{hub}}$):**
     - Gán 5–10 điểm trung chuyển cố định tại Bình Thạnh (Ngã tư Hàng Xanh, Bến xe Miền Đông cũ, Ga Metro Tân Cảng/Văn Thánh, bãi giữ xe cao ráo) làm tập $V_{\text{hub}}$.
     - Khi xe máy ($H_{\text{safe}} = 0.20\text{ m}$) gặp `NO_SAFE_ROUTE`, tự động tách làm 2 chặng: `Xe máy (A -> Hub)` + `Phương tiện công cộng / Xe gầm cao (Hub -> B)`.
  3. *(Could-Have nếu kịp)* **Multi-Stop Errand Routing ($K \le 4$):** Thử $K! \le 24$ hoán vị thứ tự ghé điểm dừng theo diễn biến ngập/rút nước.

---

### 3. PHẠM TIẾN DŨNG (`25125041`) — Flood Forecasting & Safety Buffer
- **Nhánh phụ trách:** `feat/flood-predictor`
- **Module:** `src/flood_predictor/` (`forecast.py`, `water_depth.py`, `harmonic_tide.py`)
- **Nhiệm vụ Code:**
  1. **Hàm dự báo mực nước tương lai $H_{\text{water}}(e, t)$:** Cung cấp API nội bộ nhận `(edge_id, timestamp)` và trả về độ sâu dự kiến theo đường cong thủy triều + mưa để Thái Bảo chạy *Departure-Time Optimization*.
  2. **Tính tốc độ dâng nước $\frac{dH}{dt}$ & Safety Buffer:** Tính thời gian an toàn còn lại trước khi đoạn đường trũng vượt $H_{\text{safe}}$, phục vụ trực tiếp cho cảnh báo **Point of No Return** của Đức Toàn.

---

### 4. LÊ QUANG NGUYÊN PHÚC (`25125070`) — AI Semantic Parser, Guardrails & RSS
- **Nhánh phụ trách:** `feat/llm-hazard-parser`
- **Module:** `src/input_understanding/hazard_parser.py`, `src/smartroute/hazard_parser/`
- **Nhiệm vụ Code:**
  1. **User Query Semantic Parser + Guardrails:** Viết hàm `parse_user_query(text: str) -> dict` bóc tách câu tiếng Việt tự nhiên thành JSON chuẩn `{origin, destination, departure_time, vehicle, H_safe, alpha}` (kèm **Regex Fallback offline** chạy trong 0.2s và kiểm tra kiểu dữ liệu/khoảng giá trị hợp lệ).
  2. **RSS News Ingestion (~30 dòng):** Cài `feedparser`, viết hàm `fetch_and_parse_news()` quét RSS từ VnExpress, Tuổi Trẻ, Thanh Niên, Người Lao Động; lọc thô từ khóa (`ngập`, `triều cường`, `kẹt xe`, `TP.HCM`/`Bình Thạnh`) rồi đẩy qua `parse_unstructured_hazard()`.
  3. Chuẩn bị sẵn **2–3 bài báo ngập lịch sử làm Fallback** cho nút bấm demo.

---

### 5. PHẠM TRUNG DUY (`25125010`) — Crowd Consensus, Delta Overlay & Data Types
- **Nhánh phụ trách:** `feat/crowd-probability`
- **Module:** `src/smartroute/crowd_consensus/`, `src/smartroute/hazard_parser/delta_overlay.py`
- **Nhiệm vụ Code & Tài liệu:**
  1. **Cổng lọc đồng thuận cho RSS & Crowdsourcing:** Kết nối luồng tin báo mới (từ người dùng và từ RSS của Phúc) qua bộ lọc xác suất/uy tín (Pattern $P_4$) trước khi ghi vào `DeltaOverlay` của đồ thị.
  2. **Chuẩn hóa Schema & Data Types (Phục vụ [claim.md](claim.md)):** Tổng hợp bảng toàn bộ **Inputs / Outputs và Data Types chính xác** của hệ thống (từ Query JSON, `DeltaOverlay`, `V_hub` đến Route Output) để Hoàng Long đưa lên Slide dưới mục *"Abstraction of Problem Definition into Formal Specification"*.

---

### 6. TRẦN ĐỨC TOÀN (`25125091`) — Point of No Return & Mobile Web Telemetry
- **Nhánh phụ trách:** `feat/traffic-alert-system`
- **Module:** `src/smartroute/alerts/` (`proximity.py`, `voice.py`)
- **Nhiệm vụ Code:**
  1. **Logic cảnh báo "Point of No Return":** Kết hợp vị trí xe hiện tại + tốc độ dâng nước $\frac{dH}{dt}$ từ Tiến Dũng để phát cảnh báo **rẽ nhánh thoát hiểm ngay tại ngã tư cuối cùng** trước khi bước vào đoạn ngập.
  2. **Mobile Web Telemetry (HTML5 Web APIs trong Streamlit):**
     - Tích hợp `navigator.geolocation.watchPosition()` (HTTPS) và `window.speechSynthesis` (`vi-VN`).
     - Gắn nút **"Bắt đầu dẫn đường (Start Navigation)"** để mở khóa âm thanh trên Safari iOS.
     - Làm cơ chế cảnh báo tương thích đa nền tảng: rung (`navigator.vibrate`) trên Android và **Visual Flash + Web Audio Beep** thay thế trên iOS.
     - Quay sẵn **1 video test thực tế ngoài đường bằng điện thoại** làm phương án dự phòng khi demo trên lớp.

---

### 7. ĐẶNG THANH TOÀN (`25125090`) — Benchmark & Evaluation v2.0
- **Nhánh phụ trách:** `feat/benchmark-eval-w8`
- **Module:** `tests/benchmark/`, `tests/evaluation_results/`
- **Nhiệm vụ Benchmark & Data:**
  1. **Xử lý & đối sánh Google Maps Ground Truth:** Nhận dữ liệu Google Maps do cả nhóm thu thập (dưới sự điều phối của Hoàng Long), viết script tính sai số MAPE thực tế giữa SmartRoute và Google Maps qua 3 khung giờ Sáng – Trưa – Chiều tối.
  2. **Chạy Benchmark cho Hệ thống v2.0:**
     - Đo hiệu quả **Departure-Time Optimization** (mức giảm ETA & số điểm ngập khi lùi giờ đi).
     - Đo hiệu quả **Multi-Modal Hub Transfer ($V_{\text{hub}}$)**: chứng minh giải quyết được nhóm **9% chuyến `NO_SAFE_ROUTE`** ở bản cũ ($91\% \rightarrow \sim 100\%$ hoàn thành hành trình an toàn).
  3. Xuất bảng số liệu & biểu đồ đối chứng mới cho Slide Final.

---

## III. NHIỆM VỤ CHUNG CỦA CẢ 7 THÀNH VIÊN (SĂN DATA GOOGLE MAPS)

> **Quy định:** Dữ liệu được lưu tại kho [data/gmaps_ground_truth/](../../data/gmaps_ground_truth/README.md) dưới sự điều phối của **Hoàng Long**:
> - **Ngày thường (Khô ráo):** **3 ngày / 1 lần** (qua 3 khung giờ Sáng – Trưa – Chiều).
> - **Ngày mưa / Triều cường:** Tranh thủ đo **10 lần / ngày mưa** để bắt các ca ngập thực tế.
> - **Bắt buộc:** Kèm **ảnh chụp màn hình điện thoại** lưu vào thư mục `screenshots/<tên>/` làm bằng chứng đối chứng cho Slide Final.

| STT | Thành viên | Trục đường phụ trách (Quận Bình Thạnh) |
| :-: | :--- | :--- |
| 1 | Hoàng Long | Điện Biên Phủ – Ngã tư Hàng Xanh – Cầu Sài Gòn |
| 2 | Thái Bảo | Xô Viết Nghệ Tĩnh – Ung Văn Khiêm |
| 3 | Nguyên Phúc | Nguyễn Gia Trí (D2) – D5 – Khu vực HUTECH / Ngoại Thương |
| 4 | Trung Duy | Đinh Bộ Lĩnh – Bạch Đằng – Phan Chu Trinh |
| 5 | Tiến Dũng | Quốc lộ 13 – Bến xe Miền Đông – Cầu Bình Triệu |
| 6 | Đức Toàn | Bán đảo Thanh Đa – Bình Quới |
| 7 | Thanh Toàn | Phan Đăng Lưu – Nơ Trang Long – Chợ Bà Chiểu |

---

## IV. LINK GOOGLE FORM ĐÁNH GIÁ TRẢI NGHIỆM (USER TESTING)

- **Link khảo sát (gửi bạn bè / người dùng thử sau khi test app):**  
  https://docs.google.com/forms/d/e/1FAIpQLScoEY_vIZb6vOnxrNsjcoyApxB8IyZIFvKVSfIMpBTYfAOJzg/viewform
- **Tài liệu quyết định thuật toán & Pattern (phục vụ chuẩn hóa Slide):**  
  [algorithm_decisions.tex](algorithm_decisions.tex) | [algorithm_decisions.pdf](algorithm_decisions.pdf)

