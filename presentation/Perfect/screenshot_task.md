# Task Assignment: Screenshots, Visual Aids & Decision Reformatting (`presentation/Perfect`)

Mục tiêu:
1. Bổ sung ảnh chụp UI thật và sơ đồ minh họa vào các slide còn thiếu.
2. Chuẩn hóa **Decisions 3–21** (19 Decisions còn lại) theo đúng form trực quan trong **`sample_decision.tex`** và quy tắc **`skill_decision.md`** (giữ nguyên 100% nội dung gốc, `Options Compared` với $\times$/$\checkmark$, pipeline 1 màu `primaryDark`, `Step 1`/`Step 2` thuần thuật toán, `6. Reasoning:`, và thanh `Terms:`/`Variables:` cuối trang).

> **Quy ước lưu ảnh:** Đặt ảnh chụp vào `presentation/Perfect/images/` hoặc chèn trực tiếp vào file `.tex` phụ trách.

---

## Bảng phân công cân bằng (7 thành viên)

| STT | Thành viên (MSSV) | Ảnh / Sơ đồ minh họa | Decisions cần chỉnh theo `skill_decision.md` | File `.tex` cần cập nhật |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **Đỗ Viết Hoàng Long** (`25125024`) | • Vẽ **Sơ đồ Pipeline Module 1 $\to$ Module 12** vào Section 3. | • **Decision 1 & 2** (đã làm mẫu); rà soát đồng bộ toàn bộ deck. | `sections/03_decomposition_hoang_long.tex` |
| 2 | **Lê Quang Nguyên Phúc** (`25125070`) | • Chụp ảnh **input tiếng Việt $\to$ JSON + Guardrails** (M1). | • **3 Decisions:** **D10** (*Fail-Closed*), **D11** (*$H_{\text{safe}}$ vs. $H_{\text{water}}$*), **D20** (*$V_{\text{hub}}$ & PoNR*) + áp mẫu **D1**. | `decisions/mod1_3_input_map_signals.tex`, `decisions/mod4_6_flooding_hydrology_overlay.tex`, `decisions/mod7_9_clearance_cost_routing.tex`, `decisions/mod10_12_resilience_alerts.tex`, `sections/04a_mod1_nlp_rss_nguyen_phuc.tex` |
| 3 | **Phạm Trung Duy** (`25125010`) | • Chụp/vẽ minh họa **luồng gộp Noisy-OR** & **bảng băm $\Delta_{\text{overlay}}$** ($< 1\text{ ms}$). | • **3 Decisions:** **D5** (*Noisy-OR Consensus*), **D9** (*$\Delta_{\text{overlay}}$*), **D12** (*4 Vehicle Tiers*). | `decisions/mod4_6_flooding_hydrology_overlay.tex`, `decisions/mod7_9_clearance_cost_routing.tex`, `sections/05a_mod4_6_overlay_consensus_trung_duy.tex` |
| 4 | **Phạm Tiến Dũng** (`25125041`) | • Chèn ảnh **bản đồ ngập triều Phú An + mưa (DEM)**.<br>• Rà số liệu bảng **Success KPIs** (Section 8). | • **3 Decisions:** **D6** (*UTide*), **D7** (*Tide + Rain DEM*), **D13** (*Hard Gate $+\infty$*). | `decisions/mod4_6_flooding_hydrology_overlay.tex`, `decisions/mod7_9_clearance_cost_routing.tex`, `sections/05b_mod5_hydrology_tien_dung.tex`, `sections/08_kpis_boundaries_tien_dung.tex` |
| 5 | **Trần Đức Toàn** (`25125091`) | • Chụp ảnh **cảnh báo `WARNING` / `CRITICAL` (*Point of No Return* + nút âm thanh)**. | • **3 Decisions:** **D3** (*$O(1)$ Signal Table*), **D4** (*Webster Delay*), **D21** (*3-Tier Alerts*). | `decisions/mod1_3_input_map_signals.tex`, `decisions/mod10_12_resilience_alerts.tex`, `sections/07b_mod12_alerts_duc_toan.tex` |
| 6 | **Nguyễn Thái Bảo** (`25125051`) | • Chụp UI **Slide 6 (`Sample I/O`)**, **bản đồ 3 chế độ $\alpha$**, vẽ **$\Phi_{\text{water}}(H)$**, điền `07a` (**biểu đồ 9 mốc + $V_{\text{hub}}$**). | • **3 Decisions:** **D14** (*$\Phi_{\text{water}}$*), **D16** (*$\alpha$-Calibration*), **D19** (*Departure Scan*). | `sections/01_problem_definition_hoang_long.tex`, `decisions/mod7_9_clearance_cost_routing.tex`, `decisions/mod10_12_resilience_alerts.tex`, `sections/06_mod7_9_routing_modes_thai_bao.tex`, `sections/07a_mod11_transfer_thai_bao.tex` |
| 7 | **Đặng Thanh Toàn** (`25125090`) | • Rà soát biểu đồ **V1 $\to$ V3**, **$I_1 \to I_4$** & đối chiếu Google Maps (`60 trips`). | • **4 Decisions** *(không phải chụp UI mới)*: **D8** (*Underpass OSM Tags*), **D15** (*$C_{\text{traffic}}(t)$*), **D17** (*TD-$A^*$ vs. Dijkstra/RL*), **D18** (*Multi-Route*). | `decisions/mod4_6_flooding_hydrology_overlay.tex`, `decisions/mod7_9_clearance_cost_routing.tex`, `sections/09_evaluation_limitations_thanh_toan.tex` |
