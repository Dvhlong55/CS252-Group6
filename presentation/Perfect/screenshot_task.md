# Screenshot & Visual Aid Task Assignment (`presentation/Perfect`)

Mục tiêu: Bổ sung ảnh chụp UI thật và sơ đồ minh họa vào các slide còn thiếu để phục vụ bảo vệ CS252 (tránh slide toàn chữ, chứng minh hệ thống chạy thực tế).

> **Quy ước lưu ảnh:** Đặt ảnh chụp vào thư mục `presentation/Perfect/images/` (đặt tên rõ ràng theo mục, ví dụ `sample_io.png`, `ponr_alert.png`, `departure_chart.png`) hoặc chèn trực tiếp vào file `.tex` phụ trách.

---

## Bảng phân công chi tiết (7 thành viên)

| STT | Thành viên (MSSV) | Phần phụ trách | Công việc bổ sung ảnh / minh họa cụ thể | File `.tex` cần cập nhật |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **Đỗ Viết Hoàng Long** (`25125024`) | Problem Definition, Decomposition, CT Linkage | • Vẽ thêm **Sơ đồ Pipeline End-to-End (Module 1 $\to$ Module 12)** nối 4 cụm module vào **Section 3**. | `sections/03_decomposition_hoang_long.tex` |
| 2 | **Phạm Trung Duy** (`25125010`) | Formal Spec, Crowd Consensus (M4), Overlay (M6) | • Chụp hoặc vẽ minh họa **luồng gộp báo cáo Noisy-OR** & **bảng băm $\Delta_{\text{overlay}}$** cập nhật $< 1\text{ ms}$ không rebuild 21,928 cạnh. | `sections/05a_mod4_6_overlay_consensus_trung_duy.tex` |
| 3 | **Phạm Tiến Dũng** (`25125041`) | Hydrology (M5), Boundaries & KPIs | • Chèn ảnh **bản đồ mô phỏng ngập theo triều Phú An + mưa (DEM)** ở Bình Thạnh.<br>• Rà lại số liệu bảng **Success KPIs** ở Section 8. | `sections/05b_mod5_hydrology_tien_dung.tex`, `sections/08_kpis_boundaries_tien_dung.tex` |
| 4 | **Nguyễn Thái Bảo** (`25125051`) | Cost $\Phi_{\text{water}}$ (M7), TD-$A^*$ (M8), Recovery (M11) + **Slide 6 UI** | • **Chụp ảnh UI cho Slide 6 (`Sample I/O`)**: câu hỏi tiếng Việt + tuyến chính (an toàn) & tuyến phụ (ngập nông).<br>• Chụp ảnh **bản đồ so sánh 3 chế độ $\alpha$** (*Safe / Balanced / Urgent*) kèm bảng tách ETA.<br>• Vẽ đồ thị 3 khúc **$\Phi_{\text{water}}(H)$** (Xe ga `0.20 m` vs. SUV `0.50 m`).<br>• **Điền phần còn trống ở `07a`**: ảnh **biểu đồ 9 mốc giờ khởi hành** + minh họa **tuyến 2 chặng qua $V_{\text{hub}}$**. | `sections/01_problem_definition_hoang_long.tex` (Slide 6), `sections/06_mod7_9_routing_modes_thai_bao.tex`, `sections/07a_mod11_transfer_thai_bao.tex` |
| 5 | **Trần Đức Toàn** (`25125091`) | Map & Signals (M2–M3), Alerts (M12) | • Chụp ảnh **banner cảnh báo `WARNING` / `CRITICAL` (*Point of No Return*)** trên giao diện web/điện thoại (kèm nút bật âm thanh). | `sections/04b_mod3_signals_duc_toan.tex`, `sections/07b_mod12_alerts_duc_toan.tex` |
| 6 | **Lê Quang Nguyên Phúc** (`25125070`) | NLP Parser, Guardrails & RSS (M1) | • Chụp ảnh **input tiếng Việt $\to$ JSON đã parse + Guardrails** (minh họa AI không tự quyết $H_{\text{safe}}$ và lọc tên đường không có trên OSM). | `sections/04a_mod1_nlp_rss_nguyen_phuc.tex` |
| 7 | **Đặng Thanh Toàn** (`25125090`) | Evaluation, Benchmarks & Limitations | • Rà soát biểu đồ **V1 $\to$ V3**, **$I_1 \to I_4$** và chuẩn bị phần giải thích đối chiếu số đo simulation (`seed 42`) vs. Google Maps (`60 trips`, `21.60%` MAPE). | `sections/09_evaluation_limitations_thanh_toan.tex` |

---

## Thứ tự ưu tiên (nếu gấp thời gian)

1. **Nguyễn Thái Bảo:** Chụp ảnh UI **Slide 6 (`Sample I/O`)**, ảnh **bản đồ so sánh tuyến + 3 chế độ $\alpha$**, và điền **`07a_mod11_transfer_thai_bao.tex`** (biểu đồ 9 mốc giờ khởi hành + $V_{\text{hub}}$).
2. **Trần Đức Toàn:** Chụp ảnh **cảnh báo Point of No Return** trên UI cho **`07b`**.
3. **Đỗ Viết Hoàng Long:** Thêm **sơ đồ Pipeline Module 1 $\to$ Module 12** vào Section 3.
4. **Lê Quang Nguyên Phúc, Phạm Trung Duy, Phạm Tiến Dũng, Đặng Thanh Toàn:** Bổ sung ảnh/minh họa phần module của mình và rà số liệu Q&A.
