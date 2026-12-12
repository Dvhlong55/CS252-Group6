# Full AI Usage Log — Phạm Tiến Dũng (`25125041`)

> **Học phần:** CS252 — Computational Thinking (Lớp 25A01)  
> **Dự án nhóm:** Group 06 — SmartRoute  
> **Thành viên:** Phạm Tiến Dũng — MSSV: `25125041` — GitHub: `dogsidtp`  
> **Mục đích:** Nhật ký sử dụng AI đầy đủ của cá nhân (Hạng mục 4a) để tổng hợp vào hồ sơ **AI Usage Declaration** trong `Group06_ZipTool.zip` (Lab 10).  
> **Cập nhật:** 12/12/2026

---

## 1. Tóm tắt công cụ AI sử dụng & Lý do

| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **ChatGPT Codex (OpenAI Codex)** | Triển khai và tái cấu trúc mã nguồn lõi Module M5 & M7 (`src/flood_predictor/`), tích hợp dữ liệu vệ tinh/thời tiết/triều cường, mở rộng `CitywideFloodForecaster`, xây dựng backend FastAPI + SQLite WAL, kiểm toán bảo mật/lỗi toàn hệ thống (`AUDIT_REPORT.md`) và viết bộ unit/integration test | Tăng tốc lập trình các thành phần tính toán thủy văn, chuyển đổi schema dữ liệu M2–M5, tối ưu hiệu năng/bộ nhớ và sinh ma trận kiểm thử tự động bao phủ nhiều kịch bản biên | Tự đọc hiểu toàn bộ diff, tự chạy `pytest` trên môi trường Windows cục bộ, đối chiếu mực triều dự báo với số liệu quan trắc trạm Phú An và rà soát từng bản vá trước khi commit |
| **Antigravity (Gemini)** | Nghiên cứu tài liệu thủy văn/KPIs, tích hợp giao diện Web User/Dev (`build_ui.py`, `smartroute_demo.html`, `web/static/`), xây dựng tính năng dự báo thời tiết 7 ngày / 3 giờ kèm triều Phú An (`weather_forecast.py`), gỡ lỗi môi trường Windows (RAM 64-bit, UTF-8, Railway/Render), chuẩn hóa slide Beamer (`05b`, `08_kpis`, D6–D7) theo `ClaimFinal` và tổng hợp hồ sơ Lab 10 | Hỗ trợ đối chiếu nhanh giữa mã nguồn và tài liệu LaTeX Beamer, gỡ lỗi tương thích hệ điều hành Windows/triển khai web và rà soát nhất quán ký hiệu toán học | Tự kiểm tra thực tế trên trình duyệt (`server.py` và FastAPI `run_web.py`), chạy lại test tương ứng, rà soát thủ công toàn bộ công thức/đơn vị trên slide và tự thực hiện dữ liệu đối chứng thực địa |

---

## 2. Nhật ký sử dụng AI chi tiết (Full AI Log — Group 06 SmartRoute)

### Entry 1 — Tuần 1–4: Đặc tả Bài toán — Inputs, Outputs, Non-Goals & Success KPIs (Milestone W4)
- **Thời gian:** 15/10/2026 – 21/10/2026
- **Công cụ:** Antigravity (Gemini) / ChatGPT Codex
- **Nội dung yêu cầu (Prompt tóm tắt):** Hỗ trợ khảo sát các nguồn dữ liệu thủy triều, lượng mưa và độ cao địa hình khả dụng tại TP.HCM (trạm Phú An, Open-Meteo, FABDEM); rà soát cấu trúc Mục 2 (*Inputs, Outputs, Non-Goals, Success Metrics*) cho báo cáo và slide Tuần 4.
- **Phần AI hỗ trợ:** Gợi ý danh sách nguồn dữ liệu công khai tiềm năng, cấu trúc bảng phân loại Input/Output kèm đơn vị đo và rà soát tính nhất quán thuật ngữ trong tài liệu LaTeX.
- **Tự thực hiện & Kiểm chứng:** Tự mở và kiểm tra trực tiếp khả năng truy cập của từng nguồn dữ liệu, xác định phạm vi địa bàn Bình Thạnh, cùng cả nhóm thống nhất thiết kế và tiêu chí KPIs trong buổi họp review ngày 21/10/2026.

### Entry 2 — Tuần 5–7: Pipeline Dự báo Ngập M5, Tích hợp M2/GEE & Chi phí Cạnh Động M7 (`feat/flood-predictor`)
- **Thời gian:** 03/11/2026 – 18/11/2026
- **Công cụ:** ChatGPT Codex & Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):**
  1. Xây dựng pipeline tính mực nước ngập $H_{\text{water}}$ toàn khu vực Bình Thạnh (`src/flood_predictor/`: `water_depth.py`, `phu_an.py`, `open_meteo.py`, `area.py`, `history.py`, `forecast.py`, `zoning.py`, `response_groups.py`) và kết nối trực tiếp đồ thị đường bộ M2 (`configs/areas/binh_thanh_m2.json`).
  2. Tích hợp dữ liệu mưa vệ tinh Google Earth Engine (GEE), Tomorrow.io, hiệu chỉnh sai số mưa (`rain_bias.py`), phân tích triều điều hòa (`harmonic_tide.py`) và bộ tra cứu độ ngập theo `edge_id` + timestamp.
  3. Mô hình hóa tốc độ suy giảm theo ngập và độ trễ ổ gà theo kích thước trong chi phí cạnh định tuyến (`4d9867d`), đồng bộ công thức vào Report Section 1 (`6d67666`).
- **Phần AI hỗ trợ:** Sinh khung mã nguồn các module thủy văn, geocoding (`src/input_understanding/geocoding.py`), bộ chuyển đổi giao ước M2–M5 và các tệp kiểm thử đơn vị (`test_area_flood.py`, `test_flood_history.py`, `test_phu_an.py`, `test_water_depth.py`, `test_harmonic_tide.py`, `test_gee_rain.py`, `test_rain_bias.py`, `test_road_input_contract.py`, `test_geocoding.py`).
- **Tự thực hiện & Kiểm chứng:** Tự chạy kiểm thử trên dữ liệu quan trắc thực tế trạm Phú An (`phu_an_20261102.json`, `area_phu_an_observed.csv`), kiểm tra thủ công công thức cộng gộp triều + mưa và xác nhận đầu ra $H_{\text{water}}$ khớp hợp đồng tích hợp với nhánh `feat/osm-routing`.

### Entry 3 — Tuần 9: Nâng cấp SmartRoute v2.0 — `FutureFloodForecaster`, $C_{\text{drain}}$ Động, `Safety Buffer` (PoNR), Thủy văn B1 & Backend FastAPI/SQLite
- **Thời gian:** 27/11/2026 – 29/11/2026
- **Công cụ:** ChatGPT Codex & Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):**
  1. Tổng quát hóa M5 theo `area_id`, triển khai `FutureFloodForecaster`, `ForecastOverlay`, mô hình khả năng thoát nước $C_{\text{drain}}$ động phụ thuộc triều/mưa (có giảm nghẹt theo độ cao freeboard), tốc độ dâng nước $dH/dt$ và `safety_buffer.py` (tích hợp lực cản nước & kiểm tra lối thoát 2 bước cho Point of No Return).
  2. Nâng cấp dữ liệu độ cao FABDEM (lọc pixel mặt nước `0 m`, tính TPI runoff), nâng cấp thủy triều cửa sông có đồng hóa phần dư, bổ sung mô hình tích nước có trạng thái B1 (`B1 ponding`) + bất định độ sâu và tối ưu hiệu năng khởi động (`O(1)` snapshot, lazy import).
  3. Kết nối API bản đồ ngập 5 km theo từng tuyến đường lên `server.py` / `build_ui.py`; dựng backend FastAPI + SQLite WAL tách biệt chế độ User/Dev, trình thu thập tin ngập RSS tiếng Việt và hiển thị tọa độ PoNR + nhánh thoát hiểm trên Dev Workbench.
- **Phần AI hỗ trợ:** Triển khai mã nguồn cho chuỗi module thủy văn nâng cao, các endpoint FastAPI/SQLite (`src/smartroute/db/`, `src/smartroute/web/`), giao diện User/Dev (`web/static/`) và bộ kiểm thử tích hợp (`test_future_forecast.py`, `test_safety_buffer.py`, `test_m5_server_integration.py`, `test_phase3_4_ingestion_and_ui.py`).
- **Tự thực hiện & Kiểm chứng:** Chạy toàn bộ bộ test đơn vị và tích hợp, kiểm chứng hiệu chỉnh triều Phú An, kiểm tra hiển thị bản đồ ngập 5 km và lớp phủ PoNR trực tiếp trên giao diện trình duyệt ở cả hai chế độ User và Dev.

### Entry 4 — Tuần 10: Mở rộng Toàn TP.HCM (`CitywideFloodForecaster`), Kiểm toán Bảo mật/Lỗi Toàn hệ thống, Triển khai & Thực địa Google Maps
- **Thời gian:** 30/11/2026 – 02/12/2026
- **Công cụ:** ChatGPT Codex & Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):**
  1. Đóng gói mô hình Phú An hiệu chỉnh, áp dụng B1 ponding cho định tuyến Bình Thạnh và mở rộng lên quy mô toàn TP.HCM (`CitywideFloodForecaster`, mạng đa trạm triều, lưới mưa đa điểm, cấu hình `hcmc_m2` và benchmark 300k cạnh).
  2. Bổ sung hệ thống tài khoản SQLite (đăng nhập/đăng ký, địa điểm đã lưu), cấu hình triển khai Railway/Render (`render.yaml`, `docs/RAILWAY_BINH_THANH_DEPLOY_PLAN.md`), sửa lỗi đo RAM vật lý trên Windows 64-bit (`ctypes`), cho phép cấu hình ngưỡng bộ nhớ khởi động Bình Thạnh và đồng bộ trạng thái mưa/ngập/RSS giữa Dev Workbench và phiên User.
  3. Tiến hành kiểm toán và vá lỗi toàn dự án (`AUDIT_REPORT.md`): chống DOM XSS, siết chặt xác thực/rate limit/path traversal, sửa lệch triều/B1/IDW fail-closed, khóa cache và đồng bộ hóa `scheduler`.
- **Phần AI hỗ trợ:** Rà soát chéo các lỗ hổng logic & bảo mật trên toàn repo, đề xuất bản vá theo từng nhóm module (`routing`, `alerts`, `flood_predictor`, `hazard_parser`, `consensus`, `web`, `ui/pwa`), cập nhật evidence benchmark và viết test hồi quy (`test_area_memory.py`, `test_phase3_4_ingestion_and_ui.py`).
- **Tự thực hiện & Kiểm chứng:**
  - Chạy lại toàn bộ test suite trên Windows 64-bit, xác minh không còn lỗi tràn RAM khi khởi động và kiểm tra đồng bộ Dev/User trực tiếp trên trình duyệt.
  - Tự thu thập dữ liệu đối chứng thực tế với Google Maps trên trục đường được phân công (**Quốc lộ 13 – Bến xe Miền Đông – Cầu Bình Triệu**) phục vụ đánh giá thực nghiệm M10 (không sử dụng AI để sinh số liệu đo đạc).

### Entry 5 — Tuần 10–11 (`ClaimFinal`): Hoàn thiện Slide Beamer M5, Section 8 KPIs & Decisions D6–D7 (`fix/dung-claimfinal`)
- **Thời gian:** 03/12/2026 – 08/12/2026
- **Công cụ:** Antigravity (Gemini) & ChatGPT Codex
- **Nội dung yêu cầu (Prompt tóm tắt):**
  1. Định dạng lại Decisions D6, D7, D13; bổ sung bản đồ ngập DEM Bình Thạnh (`binh_thanh_tide_rain_dem.png`), ví dụ tính tay thủy văn Triều + Mưa trong `05b_mod5_hydrology_tien_dung.tex` và kiểm toán Section 8 KPIs & Boundaries (`08_kpis_boundaries_tien_dung.tex`).
  2. Chỉnh sửa D6 và D7 theo góp ý `ClaimFinal` (`4744f30`): thay thuật ngữ thiên văn (`M2/S2/K1/O1`) bằng diễn giải chu kỳ triều dễ hiểu, nêu rõ *Template Matching* dùng thư viện `UTide` với Input 30 ngày & Output hàm mực nước triều; chuẩn hóa toàn bộ ký hiệu toán học (`S_ID`, `Elev(S_ID)`, `NR(S_ID)`, `R_period(t_current)`, `time_of_day`).
- **Phần AI hỗ trợ:** Chuyển đổi cú pháp LaTeX Beamer, căn chỉnh bố cục slide tránh tràn khung và rà soát đồng nhất ký hiệu giữa slide D6–D7 và Section 8.
- **Tự thực hiện & Kiểm chứng:** Tự đối chiếu từng công thức, ký hiệu và ví dụ tính tay trên slide với cài đặt thực tế trong `src/flood_predictor/` và xác nhận hoàn tất yêu cầu `ClaimFinal` trước khi merge vào `main`.

### Entry 6 — Tuần 11 (Lab 10): Dự báo Thời tiết 7 ngày / 3 giờ kèm Triều Phú An, Sửa UTF-8 Windows & Tổng hợp Hồ sơ Hạng mục 4a
- **Thời gian:** 11/12/2026
- **Công cụ:** ChatGPT Codex & Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):**
  1. Bổ sung tính năng dự báo thời tiết Bình Thạnh 7 ngày theo bước 3 giờ tích hợp mực nước triều Phú An (`src/flood_predictor/weather_forecast.py`, kết nối endpoint ở `server.py`, `src/smartroute/web/app.py`, `services.py` và giao diện `build_ui.py` / `smartroute_demo.html`, kèm `tests/test_suite/test_weather_forecast.py`).
  2. Cưỡng chế mã hóa `UTF-8` khi đọc các tệp metadata và boundary định tuyến trên Windows (`areas.py`, `boundary.py`, `elevation.py`, `graph_builder.py`, cập nhật `tests/routing/test_areas.py`).
  3. Tổng hợp Full AI Usage Log cá nhân và rà soát đối chiếu lịch sử commit để điều phối Hạng mục 4a (gom Full AI Log của 7 thành viên cho `Group06_ZipTool.zip`).
- **Phần AI hỗ trợ:** Dựng mã nguồn module `weather_forecast.py`, phần giao diện hiển thị dự báo 7 ngày + biểu đồ/mốc triều, viết test tự động (`test_weather_forecast.py`) và tổng hợp cấu trúc tài liệu AI Usage Log bám sát lịch sử commit thực tế.
- **Tự thực hiện & Kiểm chứng:**
  - Chạy kiểm thử tự động `pytest` cho `test_weather_forecast.py`, `test_areas.py`, `test_area_memory.py` trên Windows và kiểm tra hiển thị thực tế dự báo 7 ngày kèm triều Phú An trên web.
  - Chuẩn bị kịch bản và tự quay 3 video demo chức năng **M5 (Bản đồ ngập Thủy triều + Mưa UTide + DEM — Happy Flow & Exceptional Flow)** bằng giọng tiếng Việt thật của sinh viên và upload lên YouTube:
    1. M5.1 (Thủy triều UTide + DEM & lưu vực sông): `https://youtu.be/MRpkG_S9Aw0`
    2. M5.2 (Mưa + Triều & ngưỡng thoát nước động $C_{\text{drain}}$): `https://youtu.be/ykbKxDM1mvQ`
    3. M5.3 (Lớp bản đồ ngập 5 km thời gian thực — Live User App): `https://youtu.be/vVVi-fifUxQ`

---

## 3. Cam kết học thuật (Academic Integrity)
- Toàn bộ mã nguồn, công thức thủy văn và nội dung slide có AI hỗ trợ đều đã được sinh viên đọc hiểu, tự chạy kiểm thử thực tế trên máy cá nhân và chịu trách nhiệm trình bày khi vấn đáp.
- Trong hệ thống runtime của SmartRoute, toàn bộ thuật toán dự báo triều cường (`UTide`), tính mực nước ngập $H_{\text{water}}$ trên DEM, tốc độ dâng nước $dH/dt$ và `safety_buffer` đều chạy hoàn toàn tất định bằng công thức toán học/vật lý, **không** dùng LLM để suy đoán mực nước hay ra quyết định an toàn.
- Không có API key, mật khẩu hay thông tin nhạy cảm nào bị đưa lên kho mã nguồn.
- Video thuyết minh demo Lab 10 của cá nhân được quay trực tiếp bằng giọng tiếng Việt thật, không sử dụng giọng đọc tổng hợp AI.

**Người khai báo:** Phạm Tiến Dũng (`25125041`)  
**Ngày:** 12 / 12 / 2026
