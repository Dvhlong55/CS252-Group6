# FINAL PROJECT DOSSIER — WEEK 10 SUBMISSION
## SMARTROUTE: CONTEXT-AWARE DYNAMIC ROUTING ASSISTANT MINIMIZING REAL-WORLD URBAN TRAVEL TIME

> **Course:** CS252 — Computational Thinking (Academic Year 2026 – 2027)  
> **Institution:** Faculty of Information Technology — VNUHCM - University of Science (HCMUS)  
> **Group:** Group 06 (APCS Program)  
> **Moodle Deadline:** **Tuesday, December 1, 2026 — 11:00 AM**  
> **Submission Rules:**
> - **1 account only** per group (reuse the same account if resubmitting).
> - **Slide:** PowerPoint format (`.pptx` — split into multiple `.pptx` files if exceeding Moodle's file size limit).
> - **Report:** Word format (`.docx` — compiled from this `report/Week10_Final/` folder).

---

## 1. HƯỚNG DẪN CÁC THÀNH VIÊN PULL CODE & ĐIỀN PHẦN CỦA MÌNH

1. Pull nhánh mới nhất về máy:
   ```bash
   git pull origin demo_fix
   ```
2. Mở đúng file `SECTION_*.md` được phân công dưới đây và bổ sung các phần nâng cấp **Tuần 9–10** theo đúng mạch **CT Pipeline**:
   $$\text{Observation} \longrightarrow \text{Pattern} \longrightarrow \text{Plan Solution (Decomposition)} \longrightarrow \text{Algorithm} \longrightarrow \text{Abstraction} \longrightarrow \text{Reasoning}$$
3. Chi tiết phân công Slide & Report xem tại: [SLIDE_AND_REPORT_ASSIGNMENT.md](SLIDE_AND_REPORT_ASSIGNMENT.md).
4. Sau khi mọi người điền xong vào các file Markdown, **Hoàng Long** sẽ tổng hợp toàn bộ sang file **Word (`.docx`)** và dựng **Slide (`.pptx`)** chuẩn hóa theo đúng cấu trúc báo cáo.

---

## 2. DANH SÁCH THÀNH VIÊN & PHÂN CÔNG TÀI LIỆU

| STT | Họ và Tên | MSSV | Nhánh Git | Phần Report Phụ Trách (`report/Week10_Final/`) |
| :-: | :--- | :---: | :--- | :--- |
| 1 | **Đỗ Viết Hoàng Long** *(Leader)* | `25125024` | `feat/streamlit-demo`, `demo_fix` | Tổng hợp, Problem Framing (3–4 dòng + Sample I/O), **Patterns tổng thể**, `SECTION_4_MOSCOW_MVP_FEATURE_SELECTION.md` |
| 2 | **Lê Quang Nguyên Phúc** *(Presenter)* | `25125070` | `feat/llm-hazard-parser` | `SECTION_2_FEATURE_SPEC.md` (LLM Semantic Parser, Guardrails, Regex Fallback, RSS Feed) |
| 3 | **Nguyễn Thái Bảo** | `25125051` | `feat/osm-routing-week8` | `SECTION_3_SYSTEM_DESIGN_AND_ARCHITECTURE.md` (Graph, $A^*$, **Departure-Time**, **Hub Transfer $V_{\text{hub}}$**) |
| 4 | **Phạm Tiến Dũng** | `25125041` | `feat/flood-predictor` | `SECTION_1_COMPUTATIONAL_THINKING.md` (UTide Tide, Rain Ponding, $W(e,t)$, **$\frac{dH}{dt}$ Safety Buffer**) |
| 5 | **Phạm Trung Duy** | `25125010` | `feat/crowd-probability` | `SECTION_3_SYSTEM_DESIGN_AND_ARCHITECTURE.md` (Crowd Consensus Noisy-OR, $H_{\text{safe}}$, **Bảng Inputs/Outputs & Data Types**) |
| 6 | **Trần Đức Toàn** | `25125091` | `feat/traffic-alert-system` | `SECTION_1_COMPUTATIONAL_THINKING.md` (Webster Delay, **Point of No Return Alert**, Mobile Web Telemetry) |
| 7 | **Đặng Thanh Toàn** | `25125090` | `feat/benchmark-eval-w8` | `SECTION_5_TESTING_VERIFICATION_PLAN.md` (V1–V3 Benchmark, Google Maps Ground Truth, **Kết quả Google Form User Survey**) |
