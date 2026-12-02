# KẾ HOẠCH CHỈNH SỬA SLIDE FINAL ("VÁN CỜ CUỐI" — PRESENTATION/PERFECT)

> **Cấu trúc Git chống xung đột (`\input` Modular Beamer):**  
> File [main.tex](main.tex) chỉ giữ phần khung, `\tableofcontents` và các lệnh `\input{sections/...}`.  
> **Mỗi thành viên CHỈ chỉnh sửa đúng file `.tex` mang tên mình trong thư mục `sections/`**, tuyệt đối không sửa `main.tex` hay file của người khác để push Git không bao giờ bị conflict!

---

## 1. BẢNG PHÂN CÔNG & FILE LÀM VIỆC (7 THÀNH VIÊN — GỌN THỰC TẾ, KHÔNG TRÙNG 21 DECISIONS)

> **Nguyên tắc phối hợp:** Toàn bộ khung bài và **21 Decisions** (`decisions/mod*.tex`, đã tách slide thoáng 88 trang) đã bao phủ đầy đủ phần *Observation $\to$ Pattern $\to$ Plan $\to$ Comparison $\to$ Abstraction $\to$ Algorithm $\to$ Reasoning*.  
> Vì vậy **6 bạn KHÔNG viết lại lý thuyết**, mà chỉ: **(1) hoàn thiện các phần khung còn thiếu (`Formal Spec`, `KPIs`, `Team Contributions`)**, **(2) làm đúng 1 slide Ví dụ chạy số thật / Ảnh chụp giao diện thật (Worked Example / Screenshot) cho cụm mình**, và **(3) làm Speaker chính + trả lời Q&A cho cụm Decision mình phụ trách**.

| Thành viên (MSSV) | File `.tex` phụ trách (`sections/`) | Cụm phụ trách (Thuyết trình & Q&A) | Đầu việc thực tế cần điền vào Slide |
| :--- | :--- | :--- | :--- |
| **1. Đỗ Viết Hoàng Long** *(Leader — 25125024)* | `01_problem_definition_hoang_long.tex`<br>`04_decomposition_and_ct_pipeline_hoang_long.tex`<br>`10b_ct_linkage_hoang_long.tex`<br>`11_live_demo_hoang_long.tex` | • **Mở bài, 5-Type Decomposition, 4-Pillar Linkage & Live Demo 5 phút** | • Đã hoàn thiện phần khung + 21 Decisions.<br>• Cuối buổi: rà soát văn phong chung, lắp các slide ví dụ của 6 bạn vào đúng vị trí, xuất `.pptx` và trực tiếp chạy Live Demo. |
| **2. Phạm Trung Duy** *(25125010)* | `02_formal_specification_trung_duy.tex`<br>`05_clearance_and_consensus_trung_duy.tex` | • **Formal Spec** + **Cụm Modules 7–9** *(Decisions 11–13: Clearance & Hard Gate)* | • **`02_` (2 slide — Bắt buộc):** Bảng `Inputs` & `Outputs` đầy đủ tên trường, kiểu dữ liệu, đơn vị, phạm vi hợp lệ và bất biến an toàn.<br>• **`05_` (1 slide — Worked Example):** Hình/bảng đối chiếu 4 loại xe (`20/25/30/50 cm`) trên 1 đoạn ngập `28 cm` + 1 ví dụ số `Noisy-OR` (`60% -> 84%`). |
| **3. Phạm Tiến Dũng** *(25125041)* | `03_kpis_boundaries_tien_dung.tex`<br>`06_hydrology_and_modes_tien_dung.tex` | • **Cụm Modules 4–6** *(Decisions 5–10)* + **Boundaries & KPIs** | • **`03_` (1 slide — Bắt buộc):** Bảng *In-Scope / Non-Goals / Success KPIs* định lượng.<br>• **`06_` (1 slide — Worked Example):** Thay số tính tay 1 ca `Triều + Mưa = 30 cm`, thời gian lội 1 đoạn ngập với $\Phi_{\text{water}}$, và điểm chọn đường *Safe vs. Urgent*. |
| **4. Nguyễn Thái Bảo** *(25125051)* | `07_routing_and_transfer_thai_bao.tex` | • **Cụm Modules 7–9** *(Decisions 14–18: Drag, $\alpha$, TD-$A^*$)* & **Modules 10–12** *(Decisions 19–20)* | • **`07_` (1 slide — Worked Example / Screenshot):** Ảnh chụp hoặc minh họa 2 ca chạy thật trên app: (1) xuất phát `17:00` (55p) vs. `17:30` (22p) + tuyến phụ, (2) 1 ca cô lập được cứu qua 2 chặng `V_hub`. |
| **5. Trần Đức Toàn** *(25125091)* | `08_signals_and_alerts_duc_toan.tex` | • **Cụm Modules 1–3** *(Decisions 2–4: Signal Delay)* & **Modules 10–12** *(Decision 21: Alerts)* | • **`08_` (1 slide — Worked Example & Device UI):** Ví dụ tính số trễ đèn `15s -> 37.5s` (cao điểm `0.40`), ví dụ `PoNR` (`72s > 40s`), và bảng/ảnh cơ chế cảnh báo *Android vs. iOS Safari*. |
| **6. Lê Quang Nguyên Phúc** *(25125070)* | `09_nlp_guardrails_and_rss_nguyen_phuc.tex` | • **Cụm Modules 1–3** *(Decision 1: LLM Parser, Regex & Guardrails)* | • **`09_` (1 slide — Worked Example / Screenshot):** 1 câu tiếng Việt thật $\to$ JSON đã qua Guardrails + `H_safe = 0.20 m` (kèm 1 ca bị chặn nếu sai tên đường OSM) + 1 mẫu tin ngập báo chí (`RSS`). |
| **7. Đặng Thanh Toàn** *(25125090)* | `10_evaluation_and_limitations_thanh_toan.tex` | • **Empirical Evaluation & Limitations** | • Số liệu `V1->V3`, `I1->I4`, biểu đồ `pgfplots`, Google Maps 60 chuyến và *Limitations* đã có sẵn.<br>• **Chỉ cần bổ sung 1 slide `Team Contributions`** (bảng đóng góp 7 thành viên) vào cuối file `10_...`. |

---

## 2. CHECKLIST BẮT BUỘC KHI LÀM TỪNG SLIDE (ÁP DỤNG CHO CẢ 7 NGƯỜI)

* **Diễn đạt giản dị, tránh ký hiệu rườm rà:** Viết bằng câu chữ đời thường dễ hiểu (ví dụ: dùng *"tra cứu bảng tính sẵn"* thay vì `+ O(1)`, dùng *"giới hạn ngập của xe"* thay vì để trơ `H_safe`).
* **Định nghĩa ngay tại chỗ:** Thuật ngữ hoặc ký hiệu nào xuất hiện lần đầu ở slide nào thì giải thích ý nghĩa ngay tại slide đó, không bắt người chấm lật trang sau tìm.
* **Mọi con số & quyết định đều phải có cơ sở + lý giải:** Không ghi số trơ trọi; phải kèm 1 dòng lý do ngắn gọn ngay bên cạnh (tại sao chọn mức số đó, tại sao bỏ phương án kia).
* **Logic phức tạp bắt buộc có ví dụ tính số trực tiếp:** Thay số thật ra kết quả cụ thể ngay trên slide cho các bước tính độ ngập, giảm tốc, chờ đèn, chọn chế độ ưu tiên, lọc tin đám đông và cảnh báo ngã tư cuối.
* **Trình bày đủ trên Slide & Họp rà chéo:** Không dùng câu *"xem chi tiết trong Report"*. Cả nhóm họp giải thích chéo trước giờ lên lớp; chi tiết nào không giải thích được khi Q&A thì lược bớt khỏi slide.
* **Cách ghi Subsection / Tiêu đề phụ trên Slide:** Nếu slide cần ghi subsection/tiêu đề phụ, ghi trực tiếp ngay khi mở frame: `\begin{frame}{Tiêu đề chính}{Tiêu đề phụ (Subsection)}` (hoặc dùng `\framesubtitle{...}`). Template đã cấu hình sẵn để tiêu đề chính kéo dài hết chiều ngang và tiêu đề phụ nằm gọn ngay phía dưới đường ngang màu vàng.
