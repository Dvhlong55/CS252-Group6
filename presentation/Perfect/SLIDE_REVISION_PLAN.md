# KẾ HOẠCH CHỈNH SỬA SLIDE FINAL ("VÁN CỜ CUỐI" — PRESENTATION/PERFECT)

> **Cấu trúc Git chống xung đột (`\input` Modular Beamer):**  
> File [main.tex](main.tex) chỉ giữ phần khung, `\tableofcontents` và các lệnh `\input{sections/...}`.  
> **Mỗi thành viên CHỈ chỉnh sửa đúng file `.tex` mang tên mình trong thư mục `sections/`**, tuyệt đối không sửa `main.tex` hay file của người khác để push Git không bao giờ bị conflict!

---

## 1. BẢNG PHÂN CÔNG & FILE LÀM VIỆC (7 THÀNH VIÊN — GỌN THỰC TẾ, KHÔNG TRÙNG 21 DECISIONS)

> **Nguyên tắc phối hợp:** Toàn bộ khung bài và **21 Decisions** (`decisions/mod*.tex`, đã tách slide thoáng 88 trang) đã bao phủ đầy đủ phần *Observation $\to$ Pattern $\to$ Plan $\to$ Comparison $\to$ Abstraction $\to$ Algorithm $\to$ Reasoning*.  
> Vì vậy **6 bạn KHÔNG viết lại lý thuyết**, mà chỉ: **(1) hoàn thiện các phần khung còn thiếu (`Formal Spec`, `KPIs`, `Team Contributions`)**, **(2) làm đúng 1 slide Ví dụ chạy số thật / Ảnh chụp giao diện thật (Worked Example / Screenshot) cho cụm mình**, và **(3) làm Speaker chính + trả lời Q&A cho cụm Decision mình phụ trách**.

| Thành viên (MSSV) | File `.tex` phụ trách (`sections/`) | Cụm phụ trách (Thuyết trình & Q&A) | Trạng thái & Đầu việc thực tế |
| :--- | :--- | :--- | :--- |
| **1. Đỗ Viết Hoàng Long** *(Leader — 25125024)* | `01_problem_definition_hoang_long.tex`<br>`03_decomposition_hoang_long.tex`<br>`10_ct_linkage_hoang_long.tex`<br>`11_live_demo_hoang_long.tex` | • **Mở bài, 5-Type Decomposition, 4-Pillar Linkage & Live Demo 5 phút** | • **Đã xong** toàn bộ khung + 21 Decisions (`decisions/mod*.tex`, đã làm mẫu chuẩn tại **Decision 1 & 2**).<br>• **Việc cuối:** rà soát đồng nhất toàn deck khi cả nhóm điền xong, xuất `.pptx` và chạy Live Demo. |
| **2. Phạm Trung Duy** *(25125010)* | `02_formal_specification_trung_duy.tex`<br>`05a_mod4_6_overlay_consensus_trung_duy.tex` | • **Formal Spec** + **Modules 4–6** *(Overlay & Noisy-OR)* + **Module 7** *(Clearance 4 mức)* | • **Đã push xong** `02_` và `05a_`.<br>• **Cần sửa thêm trong `decisions/`:** Tinh gọn câu chữ theo chuẩn Decision 1–2 cho **Decisions 5, 9** (`mod4_6`) và **Decisions 11–13** (`mod7_9`). |
| **3. Phạm Tiến Dũng** *(25125041)* | `05b_mod5_hydrology_tien_dung.tex`<br>`08_kpis_boundaries_tien_dung.tex` | • **Modules 4–6** *(Hydrology)* + **Boundaries & KPIs** | • **`08_` (1 slide — Bắt buộc):** *In-Scope / Non-Goals / Success KPIs* định lượng.<br>• **`05b_` (1 slide — Worked Example):** Thay số tính tay `Triều + Mưa = 30 cm` trên DEM + thời gian qua đoạn ngập với $\Phi_{\text{water}}$.<br>• **Cần sửa thêm trong `decisions/`:** Tinh gọn **Decisions 6–8, 10** (`mod4_6`) và **Decisions 14–16** (`mod7_9`). |
| **4. Nguyễn Thái Bảo** *(25125051)* | `06_mod7_9_routing_modes_thai_bao.tex`<br>`07a_mod11_transfer_thai_bao.tex` | • **Modules 7–9** *(Modes, TD-$A^*$)* & **Modules 10–12** *(Departure & Hub)* | • **`06_` (1 slide — Worked Example):** So sánh điểm chọn đường *Safe ($\alpha=0.30$) vs. Urgent ($\alpha=0.85$)* & lộ trình chính/phụ.<br>• **`07a_` (1 slide — Worked Example / Screenshot):** `17:00` (55p) vs. `17:30` (22p) & tuyến 2 chặng qua `V_hub`.<br>• **Cần sửa thêm trong `decisions/`:** Tinh gọn **Decisions 17–18** (`mod7_9`) và **Decisions 19–20** (`mod10_12`). |
| **5. Trần Đức Toàn** *(25125091)* | `04b_mod3_signals_duc_toan.tex`<br>`07b_mod12_alerts_duc_toan.tex` | • **Modules 1–3** *(Signal Delay)* & **Modules 10–12** *(Proximity & Alerts)* | • **Đã push xong** ví dụ tính số & bảng Android/iOS (`04b_`, `07b_`).<br>• **Cần sửa thêm trong `decisions/`:** Tinh gọn **Decisions 3–4** (`mod1_3`) và **Decision 21** (`mod10_12`). |
| **6. Lê Quang Nguyên Phúc** *(25125070)* | `04a_mod1_nlp_rss_nguyen_phuc.tex` | • **Modules 1–3** *(Decision 1: LLM Parser, Regex & Guardrails)* | • **Đã push xong** `04a_` (Ví dụ JSON/RSS + Stress Test) & **Decision 1** đã tinh gọn chuẩn mẫu. |
| **7. Đặng Thanh Toàn** *(25125090)* | `09_evaluation_limitations_thanh_toan.tex` | • **Empirical Evaluation & Limitations** | • Số liệu `V1->V3`, `I1->I4`, biểu đồ, Google Maps 60 chuyến & *Limitations* đã có sẵn.<br>• **Cần bổ sung:** 1 slide **Bảng đóng góp 7 thành viên** vào cuối file `09_`. |

---

## 2. QUY TẮC VIẾT LẠI DECISION THEO MẪU CHUẨN (DECISION 1 & 2)

1. **Mở đầu bằng 1 câu hỏi dẫn nhập (`Question:`):** Đặt ngay dưới tiêu đề slide `(1/2)` để thầy hiểu ngay *bài toán đặt ra là gì* trước khi đi vào 6 bước CT *(xem mẫu `Decision 1` & `Decision 2` trong `decisions/mod1_3_input_map_signals.tex`)*.
2. **Tiếng Anh giản dị, đời thường:** Bỏ văn phong hàn lâm dài dòng; giải thích tự nhiên như nói miệng *(ví dụ: "invents fake streets", "split road & intersection", "blocks errors at the door")*.
3. **Không nhồi chữ — tách slide thoáng (`7.8pt–8.0pt`):** Tách `(1/2)` (*1. Observation, 2. Pattern, 3. Plan Solution*) và `(2/2)` (*4. Abstraction, 5. Algorithm, 6. Reasoning*), hoặc `(3/3)` cho bảng so sánh. Không đóng khung `cardbox` / `minicard`.
4. **Bắt buộc có dòng Footnote giải thích ở cuối slide (`\vfill\hrule\vspace{2pt}`):** Liệt kê ngắn gọn ý nghĩa mọi ký hiệu toán ($H_{\text{safe}}$, $\alpha$, $T_{\text{transit}}$, $v \in V$...) và thuật ngữ viết tắt (`OSM`, `MAPE`, `ETA`, `Guardrails`...) xuất hiện trên chính slide đó dưới mục **`Terms on this slide:`** hoặc **`Variables \& Metrics:`**.
5. **Giữ nguyên bản chất & số liệu gốc:** Tuyệt đối không tự ý đổi công thức, ngưỡng số hay kết quả đo (`53.3% -> 11.75%`, `0.14 ms`, `K >= 2`, `0.20 m`...).
6. **Cách ghi tiêu đề phụ:** Dùng `\begin{frame}{Tiêu đề chính}{Tiêu đề phụ}` hoặc `\framesubtitle{...}`.
