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
2. **Đọc 3 file hướng dẫn đặt sẵn ngay trong thư mục này trước khi viết:**
   - [claim.md](claim.md) — Nhận xét bắt buộc của giảng viên.
   - [experience.md](experience.md) — Pipeline lập luận 6 bước chuẩn CT (*Observation $\rightarrow$ Pattern $\rightarrow$ Plan Solution $\rightarrow$ Abstraction $\rightarrow$ Algorithm $\rightarrow$ Reasoning*).
   - [SLIDE_AND_REPORT_ASSIGNMENT.md](SLIDE_AND_REPORT_ASSIGNMENT.md) — Phân công chi tiết cho từng thành viên.
3. **File viết Report (LaTeX):** Chỉnh sửa trực tiếp trong [main.tex](main.tex) và các file trong thư mục `Contents/` (kế thừa từ template chuẩn HCMUS của `docs/reports/`).
4. **File làm Slide (Beamer LaTeX):** Chỉnh sửa trong [../../presentation/Week10/main.tex](../../presentation/Week10/main.tex).
5. Sau khi hoàn thiện Report LaTeX, **Hoàng Long** sẽ xuất sang **Word (`.docx`)** và xuất Slide Beamer sang **PowerPoint (`.pptx`)** để nộp Moodle trước **11:00 AM ngày 01/12/2026**.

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
