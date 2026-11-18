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
   - Chiến lược kiểm thử 4 cấp độ: Unit Tests, Module Integration, 160-case Routing Matrix, End-to-End CLI.
   - Bằng chứng $100\%$ các tuyến né ngập thành công cho xe gầm thấp ($20\,\text{cm}$) mà không vẽ đâm xuyên nhà.
   - Nhật ký chạy thực tế của pipeline liên hoàn `src/main.py`.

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
