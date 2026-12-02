# KẾ HOẠCH CHỈNH SỬA SLIDE FINAL ("VÁN CỜ CUỐI" — PRESENTATION/PERFECT)

> **Cấu trúc Git chống xung đột (`\input` Modular Beamer):**  
> File [main.tex](main.tex) chỉ giữ phần khung, `\tableofcontents` và các lệnh `\input{sections/...}`.  
> **Mỗi thành viên CHỈ chỉnh sửa đúng file `.tex` mang tên mình trong thư mục `sections/`**, tuyệt đối không sửa `main.tex` hay file của người khác để push Git không bao giờ bị conflict!

---

## 1. BẢNG PHÂN CÔNG & FILE LÀM VIỆC (7 THÀNH VIÊN — ĐÃ ĐỒNG BỘ VỚI 21 DECISIONS)

> **Lưu ý quan trọng:** Toàn bộ lý thuyết/lý do chọn thuật toán (*tại sao chọn ngưỡng trơ 5 cm, 30 ngày triều, Noisy-OR, Hard Gate $+\infty$, TD-$A^*$, Webster, 9 mốc giờ, PoNR, Guardrails...*) đã được trình bày sẵn trong **21 Decisions** (`decisions/mod*.tex`). Các bạn **không viết lặp lại lý thuyết**, chỉ tập trung vào **Formal Spec, KPIs, ví dụ tính số tay trực tiếp, minh họa trực quan và bảng đóng góp**.

| Thành viên (MSSV) | File `.tex` phụ trách (`sections/`) | Đầu việc cụ thể cần hoàn thiện trên Slide |
| :--- | :--- | :--- |
| **1. Đỗ Viết Hoàng Long** *(Leader — 25125024)* | `01_problem_definition_hoang_long.tex`<br>`04_decomposition_and_ct_pipeline_hoang_long.tex`<br>`10b_ct_linkage_hoang_long.tex`<br>`11_live_demo_hoang_long.tex` | • **Đã hoàn thiện:** Problem Definition (Form 1A/1B/1C), 5 loại Decomposition (*Functional, Data-Driven, Temporal, Structural, Object-Oriented*), 21 Decisions theo đúng `Modules 1–12`, 4-Pillar Linkage & 6 Reasoning Modes, và kịch bản Live Demo 5 phút.<br>• **Việc cuối:** Kiểm duyệt lại văn phong toàn deck sau khi 6 bạn push xong, gắn các frame vào đúng cụm Module (nếu cần), xuất `.pptx` và chạy Live Demo. |
| **2. Phạm Trung Duy** *(25125010)* | `02_formal_specification_trung_duy.tex`<br>`05_clearance_and_consensus_trung_duy.tex` | • **`02_` (2 slide Formal Spec):** Bảng đầy đủ tên trường, kiểu dữ liệu, đơn vị và miền hợp lệ cho toàn bộ `Inputs`, `Outputs` và bất biến an toàn.<br>• **`05_` (1–2 slide minh họa Module 7 & 4):** Bảng/sơ đồ đối chiếu trực quan 4 loại xe (`20/25/30/50 cm`) trên cùng 1 đoạn đường ngập `28 cm` + **1 ví dụ tính số cụ thể** cho lọc đồng thuận `Noisy-OR` (`60% -> 84%` vs. 1 tin lẻ bị chặn). |
| **3. Phạm Tiến Dũng** *(25125041)* | `03_kpis_boundaries_tien_dung.tex`<br>`06_hydrology_and_modes_tien_dung.tex` | • **`03_` (1 slide Boundaries, Non-Goals & KPIs):** Chia rõ *In-Scope*, *Non-Goals* và *Success KPIs* định lượng ($0\%$ breach, $p_{50}/p_{95} < 50\text{ ms}$, mục tiêu MAPE).<br>• **`06_` (1–2 slide ví dụ chạy số cho Modules 4–7):** Chèn **3 ví dụ tính số tay trực tiếp**: (1) ngập `Triều + Mưa = 30 cm` trên DEM, (2) thời gian qua đoạn ngập `15 cm` dài `500 m` với $\Phi_{\text{water}}$, (3) so sánh điểm chọn đường giữa *Safe* ($\alpha=0.30$) vs. *Urgent* ($\alpha=0.85$). |
| **4. Nguyễn Thái Bảo** *(25125051)* | `07_routing_and_transfer_thai_bao.tex` | • **`07_` (1–2 slide minh họa Module 8 & 11):** Chèn **2 ví dụ chạy thật kèm sơ đồ**: (1) chuyến đi `17:00` mất `55p` vs. lùi `17:30` còn `22p` + 1 tuyến phụ đối chiếu (`<70%` trùng lặp, `<=1.5x` ETA), (2) minh họa 1 ca `NO_SAFE_ROUTE` được cứu bằng 2 chặng qua `V_hub`. |
| **5. Trần Đức Toàn** *(25125091)* | `08_signals_and_alerts_duc_toan.tex` | • **`08_` (2 slide cho Module 3 & 12):** (1) **2 ví dụ tính số tay**: trễ đèn `15s -> 37.5s` giờ cao điểm (`0.40`), và nước dâng `72s > 40s` buffer trước ngã tư cuối (*PoNR*); (2) **Bảng so sánh cơ chế cảnh báo đa nền tảng** *Android* (`speechSynthesis` + `navigator.vibrate`) vs. *iOS Safari* (`Visual Flash + Web Audio Beep`). |
| **6. Lê Quang Nguyên Phúc** *(25125070)* | `09_nlp_guardrails_and_rss_nguyen_phuc.tex` | • **`09_` (1 slide ví dụ thật cho Module 1 & RSS):** Chia 2 cột: (1) **1 câu tiếng Việt tự nhiên** $\to$ JSON chuẩn đã qua Guardrails kiểm tra tên đường OSM + tra `H_safe = 0.20 m` (và ví dụ bị chặn nếu sai đường); (2) **1 mẫu tin ngập báo chí thật (`RSS`)** $\to$ bản ghi (`street`, `depth_cm`, `TTL`). |
| **7. Đặng Thanh Toàn** *(25125090)* | `10_evaluation_and_limitations_thanh_toan.tex` | • **Đã có sẵn:** Bảng & biểu đồ `V1->V3`, `I1->I4`, đối sánh Google Maps 60 chuyến Bình Thạnh, và *Limitations*.<br>• **Cần bổ sung:** Thêm **1 slide Bảng đóng góp 7 thành viên (`Team Contributions`)** vào cuối file `10_...`. |

---

## 2. CHECKLIST BẮT BUỘC KHI LÀM TỪNG SLIDE (ÁP DỤNG CHO CẢ 7 NGƯỜI)

* **Diễn đạt giản dị, tránh ký hiệu rườm rà:** Viết bằng câu chữ đời thường dễ hiểu (ví dụ: dùng *"tra cứu bảng tính sẵn"* thay vì `+ O(1)`, dùng *"giới hạn ngập của xe"* thay vì để trơ `H_safe`).
* **Định nghĩa ngay tại chỗ:** Thuật ngữ hoặc ký hiệu nào xuất hiện lần đầu ở slide nào thì giải thích ý nghĩa ngay tại slide đó, không bắt người chấm lật trang sau tìm.
* **Mọi con số & quyết định đều phải có cơ sở + lý giải:** Không ghi số trơ trọi; phải kèm 1 dòng lý do ngắn gọn ngay bên cạnh (tại sao chọn mức số đó, tại sao bỏ phương án kia).
* **Logic phức tạp bắt buộc có ví dụ tính số trực tiếp:** Thay số thật ra kết quả cụ thể ngay trên slide cho các bước tính độ ngập, giảm tốc, chờ đèn, chọn chế độ ưu tiên, lọc tin đám đông và cảnh báo ngã tư cuối.
* **Trình bày đủ trên Slide & Họp rà chéo:** Không dùng câu *"xem chi tiết trong Report"*. Cả nhóm họp giải thích chéo trước giờ lên lớp; chi tiết nào không giải thích được khi Q&A thì lược bớt khỏi slide.
* **Cách ghi Subsection / Tiêu đề phụ trên Slide:** Nếu slide cần ghi subsection/tiêu đề phụ, ghi trực tiếp ngay khi mở frame: `\begin{frame}{Tiêu đề chính}{Tiêu đề phụ (Subsection)}` (hoặc dùng `\framesubtitle{...}`). Template đã cấu hình sẵn để tiêu đề chính kéo dài hết chiều ngang và tiêu đề phụ nằm gọn ngay phía dưới đường ngang màu vàng.
