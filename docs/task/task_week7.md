# BẢNG PHÂN CÔNG NHIỆM VỤ NƯỚC RÚT TUẦN 07 (WEEK 07)
## HOÀN THIỆN TOÀN DIỆN: CODE PIPELINE, HỒ SƠ PRE-PRESENTATION & DEMO PHÒNG I61
**Dự án: SmartRoute — Hệ thống Định tuyến Né ngập & Cảnh báo Nguy hiểm (Bình Thạnh)**  
**Nhóm 06 — Lớp APCS/CS252**  
*Mốc thời gian: 14/11/2026 – 21/11/2026*  
*Hạn nộp Pre-Presentation: **23:59 Thứ Tư 18/11/2026** (`Group06.zip`)*  
*Thời gian Live Demo & Báo cáo: **13:30–15:30 Thứ Bảy 21/11/2026 tại Phòng I61***

---

## I. MỤC TIÊU & TÌNH TRẠNG THỰC TẾ

1. **Thực trạng Code:** Các module thuật toán đã được code xong trên từng nhánh riêng, nhưng **chưa được tích hợp đầy đủ lên giao diện chung** (trên Web chưa có ô nhập tin báo LLM/P7, chưa có nút bấm âm thanh cảnh báo ổ gà, nhánh `demo` chưa gộp đầy đủ và file `src/main.py` đang trống).
2. **Nhiệm vụ tuần này:** 
   - **Mặt Code:** Hoàn thiện 2 nút bấm tương tác sống còn trên UI (ô nhập tin báo LLM/P7 + nút xe chạy cảnh báo âm thanh), gộp code sạch sẽ vào nhánh `demo` và viết pipeline trong `src/main.py`.
   - **Mặt Tài liệu:** Hoàn thiện 5 mục hồ sơ Pre-Presentation nộp Thứ Tư 18/11.
   - **Mặt Trình diễn:** Luyện tập kịch bản 20 phút live app và phản biện kỹ thuật tại Phòng I61.

---

## II. BẢNG PHÂN CÔNG NHIỆM VỤ CHI TIẾT (6 THÀNH VIÊN)

### 1. HOÀNG LONG (Team Leader)
- **Nhánh phụ trách:** `feat/streamlit-demo` & `demo`
- **Công việc Code & Tích hợp (Xong trước Thứ Ba 17/11):**
  1. **Gắn 2 Widget tương tác sống còn lên Web Demo (`smartroute_demo.html` / `app.py`):**
     - *Widget 1 (Góc nhập tin báo):* Thêm ô Textbox *"Nhập tin báo cộng đồng"* + nút *"Gửi tin"* để khi bấm sẽ gọi module của Nguyên Phúc & Trung Duy, hiển thị ngay toạ độ bóc tách và điểm ngập mới trên bản đồ.
     - *Widget 2 (Nút Simulate Drive):* Thêm nút *"Bắt đầu hành trình"* mô phỏng icon xe lăn bánh trên tuyến đường và gọi trigger âm thanh cảnh báo của Đức Toàn khi đến gần ổ gà.
     - *Widget 3 (Chi phí Webster):* Hiển thị thêm dòng phân rã thời gian: $\text{ETA} = \text{Lăn bánh} + \text{Chờ đèn (Webster)}$.
  2. **Viết pipeline End-to-End trong `src/main.py`:** Kết nối liên hoàn từ Input $\rightarrow$ LLM Parser $\rightarrow$ Lọc P7 $\rightarrow$ Trọng số $W(e,t)$ $\rightarrow$ Tìm đường $A^*$.
  3. **Chủ trì gộp toàn bộ code vào nhánh `demo`** và test chạy ổn định không lỗi.
- **Công việc Tài liệu & Báo cáo:**
  - Viết **Mục 4: MVP Feature Selection (Bảng MoSCoW)**: Phân rõ Must-Have tuần 8 vs Could-Have tuần 10.
  - Tổng hợp 5 mục thành file **`Group06.zip`** và nộp lên Course Portal trước **23:59 Thứ Tư 18/11**.
  - Điều phối kịch bản và trực tiếp thao tác màn hình live demo tại phòng I61.

---

### 2. NGUYÊN PHÚC
- **Nhánh phụ trách:** `feat/llm-hazard-parser`
- **Công việc Code & Tích hợp (Xong trước Thứ Ba 17/11):**
  1. Viết 1 hàm API trung gian gọn nhẹ:
     ```python
     def parse_hazard_input(text: str) -> dict:
     ```
     Nhận câu văn bản thô từ ô Textbox của Hoàng Long $\rightarrow$ Trả về JSON `{street, depth_cm, hazard_type, lat, lon}`.
  2. Đảm bảo có **bộ Regex Fallback offline** để nếu phòng I61 mạng chậm hoặc API LLM quá tải thì app vẫn bóc tách được tức thì trong 0.2 giây.
  3. Chuẩn bị sẵn **3 câu tin báo thực tế** ghi ra giấy để gõ trực tiếp lúc demo:
     - Câu 1: Báo ngập sâu xe máy chết máy (ví dụ: *"Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe"*).
     - Câu 2: Báo ổ gà nguy hiểm (*"Ung Văn Khiêm có ổ gà to ở làn xe máy"*).
     - Câu 3: Tin báo rác/không có địa chỉ (*"Trời mưa to quá"* $\rightarrow$ LLM tự động bỏ qua).
- **Công việc Tài liệu:**
  - Viết **Mục 2: Feature Specification** (Đặc tả chi tiết tính năng LLM Parser, prompt template và cấu trúc `Delta Overlay`).
- **Nhiệm vụ tại buổi Demo Phòng I61:**
  - Đứng cạnh Hoàng Long trực tiếp gõ câu tin báo hiện trường để khán phòng thấy AI bóc tách toạ độ và vẽ điểm ngập tức thì lên màn hình chiếu.

---

### 3. TRUNG DUY
- **Nhánh phụ trách:** `feat/crowd-probability`
- **Công việc Code & Tích hợp (Xong trước Thứ Ba 17/11):**
  1. Viết hàm kết nối bộ lọc P7 với tin báo từ Nguyên Phúc:
     ```python
     def verify_crowd_consensus(new_report: dict, pending_reports: list) -> tuple[bool, float]:
     ```
     Kiểm tra gom tin trong bán kính 50m / 5 phút. Nếu đạt ngưỡng xác suất đồng thuận $\ge 0.75 \rightarrow$ Trả về `verified = True` để điểm ngập chính thức hiện lên bản đồ.
  2. Đảm bảo dữ liệu $H_{\text{safe}}$ của 138 xe đã map chính xác với 4 nhóm xe trên giao diện (để khi chuyển từ Vision sang SUV thì hệ thống lập tức đổi lộ trình).
- **Công việc Tài liệu:**
  - Viết **Mục 3: System Design & Architecture** (Vẽ sơ đồ khối Data Flow từ tin báo $\rightarrow$ Lọc P7 $\rightarrow$ Delta Overlay $\rightarrow$ UI).
- **Nhiệm vụ tại buổi Demo Phòng I61:**
  - Giải thích trực tiếp cơ chế chống tin giả / tin ảo trước Thầy và TA khi hội đồng hỏi *"Làm sao chống kẻ xấu gửi tin báo ngập giả để phá hệ thống?"*.

---

### 4. ĐỨC TOÀN & TIẾN DŨNG
- **Nhánh phụ trách:** `feat/traffic-alert-system` & `feat/flood-predictor`
- **Công việc Code & Tích hợp (Xong trước Thứ Ba 17/11):**
  1. **Đức Toàn:**
     - Đóng gói file âm thanh cảnh báo hoặc đoạn mã Javascript `Web Speech API` (dùng giọng đọc tiếng Việt của trình duyệt): phát câu *"Chú ý: Phía trước 50 mét có ổ gà ngập nước, vui lòng giảm tốc độ"* để Long gắn vào nút *Simulate Drive*.
     - Cung cấp bảng tra cứu thời gian chờ đèn đỏ Webster tại 3 nút giao lớn: Hàng Xanh (45s), D2–D5 (30s), Đinh Bộ Lĩnh (40s) để hiển thị lên bảng ETA.
  2. **Tiến Dũng:**
     - Hoàn thiện hàm chi phí động $W(e,t)$, đảm bảo:
       * Cạnh ngập $> H_{\text{safe}}$ của xe: gán chi phí $= \infty$.
       * Cạnh có đèn đỏ: cộng thêm $E[\text{Delay}]$ của Đức Toàn.
       * Cạnh có ổ gà: cộng thêm chi phí phạt giảm tốc độ.
- **Công việc Tài liệu:**
  - Viết **Mục 1: Project Analysis & Computational Thinking** (Trình bày chi tiết cách áp dụng 4 trụ cột CT vào bài toán tính chi phí cạnh động).
- **Nhiệm vụ tại buổi Demo Phòng I61:**
  - Giải thích công thức toán học và nguyên lý tính toán thời gian trễ Webster và hàm $W(e,t)$ khi TA đặt câu hỏi kỹ thuật.

---

### 5. THÁI BẢO
- **Nhánh phụ trách:** `feat/osm-routing`
- **Công việc Code & Tích hợp (Xong trước Thứ Ba 17/11):**
  1. Kiểm tra lại đồ thị offline quận Bình Thạnh `binh_thanh_drive.graphml.gz`, đảm bảo:
     - Nạp đồ thị và chạy thuật toán $A^*$ dưới 1 giây.
     - Tim đường trả về liền mạch, không đứt đoạn, bám sát các trục đường nhựa.
     - Có sẵn cơ chế fallback dự phòng (nếu đồ thị offline bị lỗi node thì tự động chuyển sang dữ liệu OSRM để tuyệt đối không bị đơ app lúc demo).
- **Công việc Tài liệu:**
  - Phối hợp với Trung Duy hoàn thiện phần kiến trúc đồ thị trong **Mục 3 (System Design)**.
- **Nhiệm vụ tại buổi Demo Phòng I61:**
  - Phụ trách trả lời phần thuật toán tìm đường: *Tại sao dùng $A^*$ với Heuristic khoảng cách thay vì Reinforcement Learning / Dijkstra thuần? Xử lý thế nào nếu tất cả các ngả đường xung quanh đều ngập?*

---

### 6. ĐẶNG THANH TOÀN
- **Nhánh phụ trách:** `feat/benchmark-eval`
- **Công việc Code & Kiểm thử (Xong trước Thứ Ba 17/11):**
  1. Chạy kiểm thử tự động trên 3 kịch bản thực tế tại Bình Thạnh:
     - *Test 1 (Đường khô ráo):* Hàng Xanh $\rightarrow$ Landmark 81.
     - *Test 2 (Đỉnh triều ngập 32cm):* Hàng Xanh $\rightarrow$ ĐH Ngoại Thương CS2 (Nguyễn Gia Trí).
     - *Test 3 (Ngập sâu + Ổ gà):* Chợ Bà Chiểu $\rightarrow$ Bán đảo Thanh Đa.
  2. Xuất bảng số liệu đối chứng **Before vs After** (Baseline ngắn nhất đi qua ngập vs SmartRoute né ngập):
     - Tỷ lệ giảm rủi ro chết máy: 100% (từ ngập 32cm về 0cm).
     - So sánh thời gian di chuyển khi tính cả trễ đèn Webster.
  3. Tạo PR gộp nhánh `feat/benchmark-eval` vào nhánh `demo`.
- **Công việc Tài liệu:**
  - Viết **Mục 5: Testing Plan & Benchmark Results** (Đầy đủ bảng số liệu, biểu đồ so sánh).
- **Nhiệm vụ tại buổi Demo Phòng I61:**
  - Phụ trách trình bày trực tiếp phần số liệu đối chứng (2–3 phút) để chứng minh tính khoa học và hiệu quả của hệ thống.

---

## III. BẢNG TIẾN ĐỘ THỜI GIAN (TIMELINE TUẦN 07)

| Thời điểm | Nhiệm vụ bắt buộc | Người kiểm tra |
| :--- | :--- | :---: |
| **CN 15/11 – T2 16/11** | Hoàn thiện 2 widget tương tác (nhập tin báo LLM & nút âm thanh) trên UI; gộp các nhánh vào `demo`. | Hoàng Long & Cả nhóm |
| **20:00 Thứ Ba 17/11** | **Hạn chót các thành viên nộp bản nháp 5 mục tài liệu** về cho Hoàng Long. | Hoàng Long |
| **23:59 Thứ Tư 18/11** | 🔴 **DEADLINE 1: Hoàng Long nộp gói `Group06.zip` (Pre-Presentation) lên Portal.** | Hoàng Long |
| **14:00 Thứ Sáu 20/11** | **Cả nhóm họp tổng duyệt chạy thử Live Demo** (bấm giờ đúng 14 phút, thử mic loa, diễn tập Q&A). | Cả nhóm |
| **13:30 Thứ Bảy 21/11** | 🏆 **BÁO CÁO LIVE DEMO & PHẢN BIỆN TẠI PHÒNG I61.** | Cả nhóm |
| **23:59 Thứ Bảy 21/11** | 🔴 **DEADLINE 2: Nộp gói `Group06.zip` (Post-Presentation) sau khi tiếp thu góp ý.** | Hoàng Long |

---

## IV. KỊCH BẢN PHÂN CHIA 20 PHÚT TẠI PHÒNG I61

```mermaid
flowchart LR
    A["00-02m\nHoàng Long\nĐặt vấn đề & CT"] --> B["02-10m\nLong & Phúc & Duy\nLIVE DEMO SẢN PHẨM"]
    B --> C["10-13m\nĐặng Thanh Toàn\nSố liệu Benchmark"]
    C --> D["13-14m\nHoàng Long\nMoSCoW & Tuần 10"]
    D --> E["14-20m\nCẢ NHÓM\nQ&A với Thầy & TA"]
```

1. **Phút 00 – 02 (Mở đầu):** **Hoàng Long** tóm tắt bài toán ngập úng xe chết máy và cách giải quyết bằng 4 trụ cột CT.
2. **Phút 02 – 10 (LIVE DEMO - Trọng tâm):**
   - **Nguyên Phúc** gõ tin báo thực tế: *"Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe"* $\rightarrow$ LLM bóc ra tọa độ.
   - **Trung Duy** giải thích cơ chế P7 xác nhận $\rightarrow$ Điểm ngập hiện lên bản đồ.
   - **Hoàng Long** chọn xe máy Vision (20cm) $\rightarrow$ App tự bẻ lái đường Xanh né ngập qua Điện Biên Phủ. Đổi sang SUV (50cm) $\rightarrow$ App cho phép đi qua ngập. Bấm nút *Simulate Drive* $\rightarrow$ Loa máy tính phát âm thanh cảnh báo ổ gà của **Đức Toàn**.
3. **Phút 10 – 13 (Số liệu):** **Đặng Thanh Toàn** chiếu bảng số liệu Benchmark chứng minh giảm 100% rủi ro ngập.
4. **Phút 13 – 14 (Kết luận):** **Hoàng Long** tóm tắt MoSCoW: tính năng tuần 8 đã hoàn thành và kế hoạch tuần 10.
5. **Phút 14 – 20 (Q&A):** **Cả nhóm** cùng trả lời câu hỏi phản biện kỹ thuật của Thầy Thanh và TA.
