# Full AI Usage Log — Đặng Thanh Toàn (`25125090`)

> **Học phần:** CS252 — Computational Thinking (Lớp 25A01)  
> **Dự án nhóm:** Group 06 — SmartRoute  
> **Thành viên:** Đặng Thanh Toàn — MSSV: `25125090` — GitHub: `Risa4224`  
> **Mục đích:** Nộp cho phụ trách Hạng mục 4a (Phạm Tiến Dũng) để tổng hợp hồ sơ **AI Usage Declaration** trong `Group06_ZipTool.zip` (Lab 10).  
> **Cập nhật:** 10/12/2026

---

## 1. Tóm tắt công cụ AI sử dụng & Lý do

| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **Claude (Claude Code / Desktop)** | Dựng khung kịch bản benchmark, kiểm chứng số liệu báo cáo/slide, soạn nháp tài liệu kỹ thuật Lab 04, Lab 06, Week 10 | Tăng tốc viết boilerplate script đánh giá và rà soát đồng bộ số liệu LaTeX trên nhiều file | Tự chạy lại script trên Windows, kiểm tra log thực tế, đối chiếu số liệu Google Maps và sửa lỗi phát sinh |
| **Antigravity (Gemini)** | Hỗ trợ triển khai feature Lab 08 (`hf_analyzer`), chạy thực nghiệm benchmark $A^*$ vs. Dijkstra (`astar_vs_dijkstra_claimfinal.py`), cập nhật Slide Section 9, tổng hợp bảng Git Commit Log Summary | Hỗ trợ gỡ lỗi môi trường Windows (UTF-8/PowerShell, `PYTHONUTF8=1`), viết unit/integration test và định dạng bảng LaTeX/Markdown | Tự kiểm tra kết quả `pytest`/`ruff`, chạy thực tế giao diện web (`run_web.py`), tự quay video demo giọng thật trên YouTube |

---

## 2. Nhật ký sử dụng AI chi tiết (Full AI Log — Group 06 SmartRoute)

### Entry 1 — Tuần 4–8: Thiết kế Benchmark & Đánh giá ban đầu (M10)
- **Thời gian:** 06/11/2026 – 20/11/2026
- **Công cụ:** Claude / Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):** Hỗ trợ xây dựng bộ kịch bản kiểm thử định tuyến Bình Thạnh (`S1–S3`, `V1–V3`, `I1–I4`), tách file báo cáo tuần và chuẩn hóa cấu trúc đóng góp cá nhân trên nhánh `feat/benchmark-eval`, `feat/benchmark-eval-w8`.
- **Phần AI hỗ trợ:** Gợi ý cấu trúc script đo độ trễ p50/p95, khung bảng so sánh các phiên bản mô hình V1–V3 và định dạng tài liệu Markdown/LaTeX.
- **Tự thực hiện & Kiểm chứng:** Tự chạy bộ test benchmark trên máy cá nhân, đối chiếu các ngưỡng an toàn xe $H_{\text{safe}}$ và xác nhận kết quả không vi phạm vùng ngập nguy hiểm (0% ở V3).

### Entry 2 — Tuần 6 (Lab 06): Tính năng Cảnh báo Hầm chui qua Overpass API (`feat/underpass-warning`)
- **Thời gian:** 20/11/2026
- **Công cụ:** Claude Code & Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):** Thiết kế module cảnh báo hầm chui/đường hầm dễ ngập (`src/smartroute/underpass/`) dựa trên OpenStreetMap Overpass API, kèm fallback đọc thẻ OSM ngoại tuyến, không làm thay đổi thuật toán A* của nhóm.
- **Phần AI hỗ trợ:** Dựng mã nguồn client Overpass, matcher, xuất bản đồ Leaflet HTML, viết 32 unit test và nháp tài liệu giải thích.
- **Tự thực hiện & Kiểm chứng:** Tự chạy lệnh live `python run_underpass.py refresh` (HTTP 200, 40 ways Bình Thạnh) và `route` trên Windows có mạng, chạy `pytest` (32 passed), sửa tile map sang Esri World Street Map để hiển thị bản đồ và tự quay video demo.

### Entry 3 — Tuần 8–9 (Lab 08): Bộ phân tích Tin báo Ngập bằng Hugging Face API (`feat/hf-hazard-analyzer`)
- **Thời gian:** 28/11/2026 – 30/11/2026
- **Công cụ:** Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):** Tích hợp Hugging Face Inference API (`tabularisai/multilingual-sentiment-analysis`, `facebook/bart-large-mnli`, `HfApi.list_models`) vào luồng báo cáo sự cố SmartRoute (`/api/hf_analyze`, `/api/parse_hazard`) để đánh giá độ khẩn cấp và lọc tin nhiễu.
- **Phần AI hỗ trợ:** Viết module `src/smartroute/hf_analyzer/`, nối endpoint vào `server.py`, thêm nút `Phân tích HF AI` trong `build_ui.py` và viết 9 unit/integration test.
- **Tự thực hiện & Kiểm chứng:** Chạy kiểm thử `ruff check` (0 lỗi), `pytest` (9/9 passed + 3/3 replay server passed), kiểm tra kết nối live Hugging Face Hub và tự quay video demo giao diện web.

### Entry 4 — Tuần 10: Đối chiếu Thực địa 60 chuyến Google Maps & Slides 23–28 (`toan/slides-23-28`, `fix/w10-numbers-25125090`)
- **Thời gian:** 01/12/2026 – 04/12/2026
- **Công cụ:** Claude / Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):** Hỗ trợ tổng hợp dữ liệu đối chiếu 60 chuyến Google Maps (tối 30/11/2026 tại Bình Thạnh), tính MAPE (21,60%, median 14,18%), trình bày bảng 7 trục đường hai chiều và hoàn thiện Section 5 / Section 9 trong Beamer LaTeX.
- **Phần AI hỗ trợ:** Tạo biểu đồ `pgfplots` LaTeX, căn chỉnh bố cục slide không bị tràn khung và kiểm tra tính nhất quán số liệu giữa báo cáo và slide.
- **Tự thực hiện & Kiểm chứng:** Tự thu thập/kiểm tra dữ liệu đối chiếu 60 chuyến thực tế, xác minh sai số và bổ sung minh họa tuyến khô/tuyến ngập.

### Entry 5 — Tuần 11 (`ClaimFinal` & Lab 10): Benchmark $A^*$ + Heuristic vs. Dijkstra & Git Commit Summary (`fix/thanh-toan-claimfinal`)
- **Thời gian:** 10/12/2026
- **Công cụ:** Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):**
  1. Viết script đo thực nghiệm $A^*$ + Heuristic vs. Dijkstra trên đồ thị Bình Thạnh (9.654 nút / 21.928 cạnh) và TP.HCM (146.954 nút / 330.998 cạnh), ghi nhận số nút mở rộng, số cạnh duyệt giảm, độ trễ p50/p95 và sai lệch ETA tối ưu.
  2. Cập nhật Slide 27 trong `09_evaluation_limitations_thanh_toan.tex` theo góp ý `ClaimFinal`.
  3. Tổng hợp Phần A — Summary 7 thành viên (tổng 100%) ở đầu file `docs/task/Week11/Git_Commit_Log_Full.md`.
- **Phần AI hỗ trợ:** Viết `benchmarks/routing/astar_vs_dijkstra_claimfinal.py`, chạy đo số liệu thật, cập nhật bảng LaTeX Section 9 và dựng khung bảng Summary 7 thành viên.
- **Tự thực hiện & Kiểm chứng:**
  - Xác nhận số liệu thực nghiệm thật: Bình Thạnh giảm **-15,9% số cạnh** (`5.687 → 4.784`), TP.HCM giảm **-20,7% số cạnh** (`89.471 → 70.995`), sai lệch ETA so với Dijkstra đúng **0,00 s**.
  - Tự chạy server FastAPI (`run_web.py` với `PYTHONUTF8=1` và chế độ `/dev`), tự quay video demo giọng Việt thật cho chức năng **M7 & M10 (4 dòng xe qua điểm ngập 28 cm + kiểm tra ngoại lệ ngoài bản đồ)** và upload lên YouTube: `https://youtu.be/U4HOBC0ZID0`.

---

## 3. Cam kết học thuật (Academic Integrity)
- Toàn bộ các phần có AI hỗ trợ đều đã được sinh viên đọc hiểu, tự chạy kiểm thử thực tế trên máy cá nhân và chịu trách nhiệm nội dung khi vấn đáp.
- Không có API key, mật khẩu hay thông tin nhạy cảm nào bị đưa lên kho mã nguồn.
- Video thuyết minh demo Lab 10 được quay trực tiếp bằng giọng tiếng Việt thật của sinh viên, không sử dụng giọng đọc AI.

**Người khai báo:** Đặng Thanh Toàn (`25125090`)  
**Ngày:** 10 / 12 / 2026
