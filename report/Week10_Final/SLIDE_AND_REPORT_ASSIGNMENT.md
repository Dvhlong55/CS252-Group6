# PHÂN CÔNG SLIDE THUYẾT TRÌNH & BÁO CÁO FINAL (WEEK 10)
## Nguyên tắc cốt lõi: Chung 1 Form Pipeline Thống Nhất (*Observation $\rightarrow$ Pattern $\rightarrow$ Decomposition $\rightarrow$ Abstraction $\rightarrow$ Algorithm $\rightarrow$ Reasoning*)

> **Người thuyết trình duy nhất (Sole Presenter):** **Lê Quang Nguyên Phúc (`25125070`)** *(15 phút Slide + 5 phút Live Demo)*  
> **Deadline nộp Moodle:** **11:00 AM — Thứ Ba, 01/12/2026** *(Nộp 1 tài khoản duy nhất: Slide `.pptx` + Report `.docx`)*  
> **Mục tiêu:** Đáp ứng 100% yêu cầu Moodle & góp ý giảng viên ([claim.md](../../task/Week9/claim.md), [experience.md](../../task/Week9/experience.md)), giữ **đúng 1 Form thống nhất** và chia đều khối lượng cho 7 thành viên.

---

## ⚡ VIỆC GẤP PHẢI LÀM NGAY TRONG 1–2 TIẾNG TỚI (SÁNG 30/11)

> Đây là các đầu việc **mở đường** để cả nhóm không bị kẹt tiến độ trong chiều & tối nay:

1. **Nguyễn Thái Bảo:** Deploy ngay nhánh `demo_fix` lên **Render.com** (`python server.py`) $\rightarrow$ lấy link HTTPS chạy cố định + test **Add to Home Screen** rồi quăng link vào group ngay.
2. **Đỗ Viết Hoàng Long:**
   - Chia sẻ quyền xem **Google Form Responses** cho **Đặng Thanh Toàn**.
   - Chốt nhanh **Problem Definition (3–4 dòng + Sample I/O)** và **Form Pattern mẫu** để các bạn nhìn theo viết cho đồng nhất.
3. **Phạm Trung Duy:** Xuất sớm **Bảng Inputs / Outputs + Data Types** cho mục *"Abstraction of Problem Definition into Formal Specification"* để ghép lên đầu Slide & Report.
4. **Cả 7 thành viên (ngay khi Bảo gửi link Render):** Rải ngay **Link Web + Link Google Form** cho bạn bè/người thân test (mỗi người ~3–4 lượt) để **Đặng Thanh Toàn** có đủ **15–25 phản hồi thật** xử lý số liệu trong chiều nay.

---

## 1. BẢNG PHÂN CÔNG ĐỀU TAY CHO 7 THÀNH VIÊN

### 1. ĐỖ VIẾT HOÀNG LONG (`25125024`) — *Leader, Form Architect, Problem Framing & Ghép Nộp*
- Viết **Human-Language Problem Definition**: Phát biểu **1 bài toán lớn duy nhất (The Big Main Problem)** (không liệt kê sub-problems) theo mẫu 3–4 dòng + **1 cặp Sample Input / Sample Output** bằng ngôn ngữ đời thường.
- Chốt **1 Form chuẩn duy nhất** (*Observation $\rightarrow$ Pattern $\rightarrow$ Decomposition $\rightarrow$ Abstraction $\rightarrow$ Algorithm $\rightarrow$ Reasoning*) + **Traceability Map** liên kết 4 trụ cột cho toàn bộ Slide & Report.
- Ghép phần của các thành viên thành **Report (`.docx`)** & **Slide (`.pptx`)** hoàn chỉnh, kiểm tra đồng bộ & nộp Moodle trước **11:00 AM ngày 01/12**.

### 2. LÊ QUANG NGUYÊN PHÚC (`25125070`) — *Sole Presenter & Live Demo Speaker*
- **Không phải viết Report/Slide hay quay clip.** Tập trung 100% vào:
  - Viết **Script thuyết trình 15 phút** bám sát đúng mạch Slide thống nhất của nhóm.
  - Luyện bấm & nói mượt **5 phút Live Demo** trên lớp + chuẩn bị ý trả lời **Q&A**.

### 3. NGUYỄN THÁI BẢO (`25125051`) — *Routing Engine, Departure-Time Advisor & Web Deploy (`SECTION_3`)*
- Viết Report + nội dung Slide (theo đúng Form mẫu của Long) cho:
  - **Time-Dependent $A^*$** (Heuristic Euclidean, FIFO, $O(1)$ cache).
  - **Bounded Penalty Alternatives** (`< 70%` overlap, `<= 1.5x` ETA).
  - **Departure-Time Optimization (`/api/departure_advisor`)** + vẽ sơ đồ luồng xử lý đồ thị.
- **Deploy Web App chạy cố định lên Render (Ưu tiên làm ngay):**
  - Kết nối repo `CS252-Group6` (nhánh `demo_fix`) lên **Render.com** (*Web Service*, Build: `pip install -r requirements.txt`, Start: `python server.py`, cấu hình biến môi trường API Key nếu cần).
  - Kiểm tra link `https://...onrender.com` + nút **Add to Home Screen** trên điện thoại, rồi gửi link cho **Thanh Toàn** & cả nhóm đi rải cho người dùng test Google Form ngay hôm nay.

### 4. PHẠM TIẾN DŨNG (`25125041`) — *Hydrology, Cost $W(e,t)$, Future Work & Quay Video Demo (`SECTION_1` & `SECTION_4`)*
- Viết Report + nội dung Slide (theo đúng Form mẫu) cho:
  - **Thủy triều điều hòa UTide** ($M_2, S_2, K_1, O_1$) & **Ngập cộng hưởng Triều + Mưa** (*Fail-Closed*).
  - **Hàm cản thủy lực $\Phi_{\text{water}}$** & hàm chi phí cạnh động $W(e,t)$.
- Viết mục **Limitations & Future Work** (đưa *Hub Transfer $V_{\text{hub}}$*, *Multi-Stop TSP*, mở rộng liên quận vào đây).
- **Quay video demo dự phòng (đúng 5 phút, nét 1080p):** Chạy `server.py` và quay đủ kịch bản (AI Query Parser `/api/parse_query` $\to$ RSS `/api/rss_flood_news` $\to$ đổi xe Vision/SUV $\to$ Departure Advisor `/api/departure_advisor` $\to$ Simulate Drive) gửi cho Nguyên Phúc làm backup.

### 5. PHẠM TRUNG DUY (`25125010`) — *Formal Spec (Data Types), Consensus & Clearance (`SECTION_3`)*
- Lập **Bảng Inputs / Outputs + Data Types chi tiết** bắt buộc đặt dưới mục *"Abstraction of Problem Definition into Formal Specification"*.
- Viết Report + nội dung Slide (theo đúng Form mẫu) cho:
  - **Crowd Consensus Noisy-OR ($P_7$)** ($r \le 50\text{ m}, \Delta t \le 300\text{ s}, K \ge 2$, Official Bypass).
  - **138-Vehicle $H_{\text{safe}}$ Profiler** & **In-Memory Delta Overlay $O(1)$**.

### 6. TRẦN ĐỨC TOÀN (`25125091`) — *Signals, Alerts & AI Parser/RSS (`SECTION_1` & `SECTION_2`)*
- Viết Report + nội dung Slide (theo đúng Form mẫu) cho:
  - **Webster Signal Delay ($T_{\text{signal}}$)** & **3-Tier Proximity / Voice Alerts**.
  - **AI Query Parser (`/api/parse_query`) + Regex Offline Fallback + Guardrails & RSS Báo chí (`/api/rss_flood_news`)** *(san tải đều giúp Nguyên Phúc tập trung thuyết trình)*.

### 7. ĐẶNG THANH TOÀN (`25125090`) — *Data Lead, Google Form Survey & Statistical Evaluation (`SECTION_5`)*
- **Lo toàn bộ khâu dữ liệu, Google Form & xử lý số liệu thống kê**, bắt buộc xuất đầy đủ **5 Bảng + Biểu đồ thống kê trực quan** cho cả Report và Slide:
  1. **Bảng & Biểu đồ 1 — Algorithm Latency ($I_1 \to I_4$):** p50, p95, Nodes Expanded (cắt tỉa 24.7% đỉnh mở rộng, T1; p95 `< 50 ms` chỉ đạt với I4 `compile_snapshot` = 46.9 ms, còn `plan_route`/TD-A* p95 = 53.7 ms; mô phỏng seed 42).
  2. **Bảng & Biểu đồ 2 — Model Evolution ($V_1 \to V_3$, Scenario S2):** Safe Rate, Hydrolock (%), `NO_SAFE_ROUTE` (%), ETA MAPE.
  3. **Bảng & Biểu đồ 3 — Đối sánh Google Maps Ground Truth:** Tính sai số MAPE trên đường khô (S1) & tỷ lệ tránh điểm ngập trên đường mưa (S2) từ `data/gmaps_ground_truth/gmaps_trips.csv` (kẹp kèm 1–2 ảnh chụp màn hình đối chứng).
  4. **Bảng & Biểu đồ 4 — Hiệu quả Departure-Time Advisor:** So sánh ETA & số điểm ngập giữa giờ cao điểm/triều đỉnh vs. giờ khuyến nghị tối ưu.
  5. **Bảng & Biểu đồ 5 — Thống kê Google Form User Survey:** Tổng hợp kết quả đánh giá người dùng thử ($N$ phản hồi), vẽ biểu đồ cột điểm trung bình (1–5 sao) theo từng tiêu chí + tóm tắt các nhóm góp ý mở.

---

## 2. CHECKLIST GẤP TRONG 27 GIỜ CUỐI (TRƯỚC 11:00 AM NGÀY 01/12)

- [ ] **Chia sẻ quyền Google Form Responses** cho **Đặng Thanh Toàn** để theo dõi & xuất số liệu.
- [ ] **Gom đủ 15–25 lượt điền Google Form** từ bạn bè/người dùng thử trong hôm nay.
- [ ] **Hoàng Long** chốt **1 Form mẫu chuẩn** để 5 bạn kỹ thuật điền vào `report/Week10_Final/SECTION_*.md`.
- [ ] Xuất Report sang **Word (`.docx`)** & Slide sang **PowerPoint (`.pptx`)** (tách file nếu quá dung lượng Moodle).
- [ ] Nộp trên Moodle bằng **1 tài khoản duy nhất** trước **11:00 AM Thứ Ba 01/12/2026**.
