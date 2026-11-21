# BÁO CÁO HỒ SƠ PRE-PRESENTATION DỰ ÁN MVP (WEEK 08)
## HỆ THỐNG ĐỊNH TUYẾN NÉ NGẬP & CẢNH BÁO NGUY HIỂM — SMARTROUTE (BÌNH THẠNH PILOT)

> **Môn học:** CS252 — Computational Thinking (Năm học 2026 – 2027)  
> **Đơn vị:** Khoa Công nghệ Thông tin — Trường ĐH Khoa học Tự nhiên, ĐHQG-HCM (HCMUS)  
> **Nhóm thực hiện:** Nhóm 06 (Lớp APCS)  
> **Buổi Live Demo:** 13:30 – 15:30 Thứ Bảy, 21/11/2026 tại **Phòng I61**  
> **Thời lượng báo cáo:** Tối đa 20 phút (Trọng tâm: Live Demo ứng dụng & Q&A phản biện kỹ thuật)

---

## BẢNG PHÂN CÔNG & ĐÓNG GÓP CỦA CÁC THÀNH VIÊN NHÓM 06

| STT | Họ và Tên | MSSV | Vai Trò & Phụ Trách Kỹ Thuật | Phần Báo Cáo Phụ Trách | Nhánh Git |
| :---: | :--- | :---: | :--- | :--- | :--- |
| 1 | **Đỗ Viết Hoàng Long** | `25125024` | **Team Leader**, Tích hợp Pipeline `src/main.py`, Giao diện Web Leaflet Apple Maps & Live Demo | **Mục 4: MoSCoW MVP** & **Mục 5: Testing Plan** | `feat/streamlit-demo` & `demo` |
| 2 | **Trần Đức Toàn** | `25125091` | Module M3 (Trễ đèn tín hiệu Webster & Cảnh báo âm thanh Web Speech TTS) | **Mục 1: Project Analysis & CT** | `feat/traffic-alert-system` |
| 3 | **Phạm Tiến Dũng** | `25125024` | Module M5 (Mô hình suy giảm vận tốc do ngập & Trễ ổ gà) | **Mục 1: Project Analysis (Đồng tác giả)** | `feat/flood-predictor` |
| 4 | **Lê Quang Nguyên Phúc** | `25125070` | Module M4 (LLM Hazard Parser & Regex Fallback) & M6 (In-Memory Delta Overlay) | **Mục 2: Feature Specification** | `feat/llm-hazard-parser` |
| 5 | **Phạm Trung Duy** | `25125010` | Module M1 (Bộ lọc đồng thuận P7) & M4 (Tra cứu gầm xe 138 mẫu) | **Mục 3: System Design & Architecture** | `feat/crowd-probability` |
| 6 | **Nguyễn Thái Bảo** | `25125051` | Module M2 (Đồ thị OSM) & M8 (Bộ định tuyến A* động & 3-Layer Fallback Chain) | **Mục 3 (Đồ thị) & Mục 5 (Bằng chứng 160 tuyến)** | `feat/osm-routing-week8` |

---

## MỤC LỤC TÀI LIỆU HỒ SƠ 5 PHẦN THEO YÊU CẦU CỦA MÔN HỌC

Tài liệu hồ sơ Pre-Presentation bao gồm 5 phần chi tiết được tổ chức khoa học trong thư mục này:

1. **[Mục 1: Project Analysis & Computational Thinking](SECTION_1_COMPUTATIONAL_THINKING.md)**
   - Phân tích bài toán giao thông mùa mưa triều tại Bình Thạnh (Nguyễn Gia Trí, Ung Văn Khiêm).
   - Áp dụng 4 trụ cột Computational Thinking:
     * *Decomposition:* Phân tách chi phí cạnh động $W(e,t) = t_{\text{travel}} + t_{\text{flood\_delay}} + t_{\text{pothole}} + t_{\text{signal\_webster}}$.
     * *Pattern Recognition:* Nhận diện đỉnh triều trạm Phú An và chu kỳ đèn đỏ tại các ngã tư Hàng Xanh.
     * *Abstraction:* Mô hình hóa mạng lưới thành đồ thị đa cạnh có hướng $\mathcal{G} = (\mathcal{V}, \mathcal{E})$ và lớp phủ In-Memory Overlay.
     * *Algorithm Design:* Thuật toán định tuyến A* động với hàm heuristic Admissible.

2. **[Mục 2: Feature Specification](SECTION_2_FEATURE_SPEC.md)**
   - Đặc tả chi tiết 7 tính năng người dùng F1–F7.
   - Hợp đồng API trung gian `parse_hazard_input(text: str) -> dict`.
   - Cơ chế Dual-Mode: Tận dụng LLM và bảo vệ bằng Regex Fallback offline $< 0.2\text{s}$.
   - Kịch bản Cheatsheet 3 câu lệnh tin báo chuẩn bị sẵn cho live demo phòng I61.

3. **[Mục 3: System Design & Architecture](SECTION_3_SYSTEM_DESIGN_AND_ARCHITECTURE.md)**
   - Mô hình kiến trúc phân tầng 5 lớp (Data, Input Understanding, Dynamic Overlay, Core Logic, Presentation).
   - Bộ lọc đồng thuận không-thời gian $P7$ loại bỏ tin rác ($R \le 50\,\text{m}, \Delta t \le 300\,\text{s}, K \ge 2$).
   - Lớp phủ In-Memory Ephemeral Delta Overlay với hàm suy giảm lũy thừa $H(t) = H_{\text{peak}} \cdot e^{-\lambda \Delta t}$.

4. **[Mục 4: MVP Feature Selection (Bảng MoSCoW)](SECTION_4_MOSCOW_MVP_FEATURE_SELECTION.md)**
   - Phân định rõ ràng tính năng Must-Have, Should-Have, Could-Have, Won't-Have.
   - Cơ sở lý giải (Rationale) lựa chọn phạm vi Tuần 08 (MVP sống còn) vs Tuần 10 (Final product polish).

5. **[Mục 5: Testing & Verification Plan](SECTION_5_TESTING_VERIFICATION_PLAN.md)**
   - Kết quả chạy thực tế trên nhánh `demo`: 416 tests passed (31/31 test lõi Parser/P7/Gầm xe), 160/160 ca định tuyến qua `/api/route` (0 lỗi, độ trễ tối đa 0,04s, 0/20 ca Vision 17:30 đi qua vùng ngập).
   - Trình bày trung thực các giới hạn đã biết (dữ liệu mô phỏng, thiếu `osmnx` trên máy kiểm thử) và kế hoạch Tuần 10.

6. **[Slide Báo Cáo Tổng Hợp (Bản cập nhật `main(1)`)](SmartRoute_Presentation_Week08.pdf)** — Những điểm bổ sung nổi bật:
   - **Bài toán tối ưu hóa có ràng buộc & Hệ số ưu tiên thời gian $\alpha \in [0, 1]$:**
     $$\min_P \sum_{e \in P} \left[\alpha\, T_{\text{travel}}(e,t) + (1 - \alpha)\,\text{RiskPenalty}(e,t)\right], \quad T_{\text{travel}} = T_{\text{transit}} + T_{\text{signal}}$$
   - **Mở rộng 8 mẫu nhận diện thực tế (Patterns P1–P8) & 10 module (M1–M10):** Tách biệt rõ 4 mẫu thủy văn/cảm biến (chu kỳ triều, điểm trũng, quá tải cống, xác thực & suy giảm tin báo) và 4 mẫu giao thông/xe (gầm xe $H_{\text{safe}}$, đèn đỏ 90–120s, phân cấp đường, mạng lưới hẻm khô).
   - **Cơ chế Cổng An Toàn Hai Tầng (Two-Tier Gating) & Thủy động lực học phi tuyến:**
     $$V_{\text{real}} = \frac{V_{\text{base}} \cdot C_{\text{traffic}}}{\Phi_{\text{water}}}, \qquad \Phi_{\text{water}} = \begin{cases} 1.0 & H < 0.05\,\text{m} \\ 1 + 2\frac{H - 0.05}{H_{\text{safe}} - 0.05} & 0.05 \le H < H_{\text{safe}} \\ +\infty & H \ge H_{\text{safe}} \end{cases}$$
   - **Phân tích độ nhạy & Điểm chuyển pha (Bifurcation Phase Transition) với $N = 1,000$ mẫu $\alpha$:**
     * *Xe tay ga Vision ($H_{\text{safe}} = 0.20\text{m}$):* Không tồn tại điểm chuyển $\alpha^* \implies 100\%$ đi đường vòng khô ($P_{\text{dry}}$).
     * *Xe SUV Fortuner ($H_{\text{safe}} = 0.50\text{m}$):* Xuất hiện chuyển pha tại **$\alpha^* \approx 0.55$** ($\alpha < 0.55$ chọn né nước; $\alpha \ge 0.55$ lội nước tiết kiệm 1,7 phút).
   - **3 Chế độ vận hành cho người dùng (Multi-Profile $\alpha$ Modes) & Dải màu rủi ro liên tục (Green $\to$ Amber $\to$ Red):** Safe / Relaxed ($\alpha < \alpha^*$), Balanced ($\alpha \approx \alpha^*$), Urgent / Rush ($\alpha > \alpha^*$).
   - **Benchmark tiến hóa thuật toán (I1 $\to$ I4) & Phiên bản mô hình (V1 $\to$ V3, Kịch bản S2):**
     * *Tốc độ A\* Biên dịch (I4 với $O(1)$ Webster cache):* Giảm 25% số nút duyệt ($5,011 \to 3,760$), độ trễ p50 = **$12.76\,\text{ms}$** (p95 = $28.45\,\text{ms}$).
     * *Chất lượng định tuyến V3 vs V1:* Tỷ lệ thủy kích giảm từ **67/100 (V1)** xuống **0/100 (0%) ở V3** ($91\%$ an toàn + $9\%$ chặn an toàn `NO_SAFE_ROUTE`), sai số ETA MAPE giảm $4.5\times$ (từ $52.88\%$ xuống **$11.59\%$** ở S2 và $< 8\%$ ở đường khô).

---

## HƯỚNG DẪN CHẠY DEMO VÀ THỰC NGHIỆM

### 1. Chạy Pipeline Kiểm Thử End-to-End (Không cần trình duyệt):
```bash
python src/main.py --hazard "Đoạn D2 Nguyễn Gia Trí trước cổng HUTECH ngập nửa bánh xe ~30cm" --veh "Honda Vision" --time "17:30"
```

### 2. Khởi Động Web Demo Phục Vụ Trình Chiếu Phòng I61:
```bash
# Khởi động máy chủ backend tích hợp
python server.py 5599

# Mở trình duyệt tại địa chỉ:
# http://localhost:5599/smartroute_demo.html
```

### 3. Xem Trực Tiếp Ứng Dụng Độc Lập Offline:
- Mở trực tiếp tệp [smartroute_demo.html](../../smartroute_demo.html) bằng bất kỳ trình duyệt nào (Chrome, Edge, Safari) mà không cần cài thêm thư viện phức tạp.
