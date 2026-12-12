# Full AI Usage Log — Lê Quang Nguyên Phúc (`25125070`)

> **Học phần:** CS252 — Computational Thinking (Lớp 25A01)  
> **Dự án nhóm:** Group 06 — SmartRoute  
> **Thành viên:** Lê Quang Nguyên Phúc — MSSV: `25125070` — GitHub: `PureMisery`  
> **Mục đích:** Nộp cho phụ trách Hạng mục 4a (Phạm Tiến Dũng) để tổng hợp hồ sơ **AI Usage Declaration** trong `Group06_ZipTool.zip` (Lab 10).  
> **Cập nhật:** 12/12/2026

---

## 1. Tóm tắt công cụ AI sử dụng & Lý do

| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
|---|---|---|---|
| Antigravity (Gemini / Claude) | Thiết kế đặc tả, sinh mã LLM Parser, Geocoder, Guardrails, slide | Hỗ trợ nhanh các module phức tạp, giảm thời gian nghiên cứu tài liệu | Sinh viên tự review, refactor, kiểm thử tất cả mã AI trước khi tích hợp |
| Gemini API (Runtime trong hệ thống) | Dịch vụ AI runtime trong hệ thống SmartRoute | Cung cấp khả năng xử lý ngôn ngữ tự nhiên real-time cho ứng dụng | Sinh viên tự cấu hình API key, kiểm tra phản hồi và xử lý lỗi runtime |

## 2. Nhật ký sử dụng AI chi tiết (Full AI Log — Group 06 SmartRoute)

### Entry 1 — Tuần 4–5: Xây dựng LLM Hazard Parser, Dynamic Delta Overlay & Spatial Matcher (feat/llm-hazard-parser)
- **Thời gian:** 01/11/2026 – 04/11/2026
- **Công cụ:** Antigravity (Gemini / Claude)
- **Nội dung yêu cầu (Prompt tóm tắt):** Yêu cầu AI hỗ trợ thiết kế đặc tả Lab 4, viết mã trích xuất nguy cơ từ văn bản (`llm_extractor.py`), mô hình suy giảm động (`delta_overlay.py` với công thức $H(t) = H_{\text{peak}} e^{-\lambda \Delta t}$), và trình khớp không gian bám cạnh OSM (`spatial_matcher.py`).
- **Phần AI hỗ trợ:** Sinh gợi ý cấu trúc module, triển khai bản thô `llm_extractor.py`, `delta_overlay.py`, `spatial_matcher.py`, lớp `PhysicsFloodLoader` và các commit `9a7cdc7`, `fc2cf5b`, `25764ba`, `6e80494`, `efe4855`, `f956513`, `9563fba`, `5feecb3`.
- **Tự thực hiện & Kiểm chứng:** Sinh viên tự review, refactor, tích hợp cầu nối đồng thuận với module của Trung Duy, kiểm tra tính nhất quán dữ liệu và lưu vào nhánh `feat/llm-hazard-parser`.

### Entry 2 — Tuần 8: Chuẩn hóa API parse_hazard_input, Fallback Regex Offline <0.2s & Báo cáo MVP
- **Thời gian:** 17/11/2026 – 18/11/2026
- **Công cụ:** Antigravity (Gemini / Claude)
- **Nội dung yêu cầu (Prompt tóm tắt):** Yêu cầu AI chuẩn hóa hàm `parse_hazard_input()`, xây dựng cơ chế Dual-Mode fallback Regex offline dưới 0.2s, và hỗ trợ soạn báo cáo MVP tuần 8 (M4/M6) và `DEMO_I61_CHEATSHEET.md`.
- **Phần AI hỗ trợ:** Gợi ý thiết kế API, viết mẫu regex fallback, biên soạn nội dung báo cáo và cheatsheet qua các commit `6c94f3d`, `296c757`.
- **Tự thực hiện & Kiểm chứng:** Sinh viên tự triển khai vào hệ thống, kiểm thử tốc độ offline trên Windows, quy đổi tiếng lóng (ví dụ "ngập gần nửa bánh xe" → `30 cm`), và xác nhận độ chính xác trước khi nộp báo cáo.

### Entry 3 — Tuần 9: Tích hợp Firebase RTDB, Google Translate API, Query Parser & RSS Ingestor
- **Thời gian:** 27/11/2026
- **Công cụ:** Antigravity (Gemini / Claude)
- **Nội dung yêu cầu (Prompt tóm tắt):** Yêu cầu AI hỗ trợ tích hợp Firebase Realtime Database, Google Translate API, xây dựng `query_parser.py` và `rss_ingestor.py` để thu thập và dịch dữ liệu nguy cơ.
- **Phần AI hỗ trợ:** Sinh mã kết nối `firebase_store.py`, `translator.py`, `query_parser.py`, `rss_ingestor.py` trong commit `581d421`.
- **Tự thực hiện & Kiểm chứng:** Sinh viên tự cấu hình credentials, kiểm tra kết nối RTDB, kiểm thử dịch ngôn ngữ và ingest RSS trên môi trường local, đảm bảo không hardcode khóa API.

### Entry 4 — Tuần 9–10: Tích hợp Geocoder 3 tầng (VietMap v3 / Wikidata / OSM Photon) & Sửa lỗi Audit (demo_fix)
- **Thời gian:** 30/11/2026
- **Công cụ:** Antigravity (Gemini / Claude)
- **Nội dung yêu cầu (Prompt tóm tắt):** Yêu cầu AI hỗ trợ xây dựng Geocoder 3 tầng (VietMap v3, Wikidata alias fallback, OSM Photon), phát triển giao diện tìm kiếm + 10 địa điểm gần đây, đồng hồ thực VN, i18n EN/VI, và sửa các lỗi audit bảo mật.
- **Phần AI hỗ trợ:** Gợi ý luồng gọi API 3 tầng, mã mẫu giao diện tìm kiếm, đồng hồ và i18n; hỗ trợ sửa lỗi audit `N-01`, `F-0002`–`F-0021` qua các commit `d15b33f`, `72e463a`, `7dd1a47`, `aaa159f`.
- **Tự thực hiện & Kiểm chứng:** Sinh viên tự tích hợp biến môi trường `.env` (`VIETMAP_API_KEY`, `FIREBASE_DB_URL`), kiểm tra luồng tìm kiếm địa điểm, chạy lại audit để xác nhận các lỗi đã được khắc phục trên nhánh `demo_fix`.

### Entry 5 — Tuần 10: Tổng hợp Tư duy Tính toán (M1/M4/M6) & Nâng cấp Slide thuyết trình
- **Thời gian:** 01/12/2026 – 03/12/2026
- **Công cụ:** Antigravity (Gemini / Claude)
- **Nội dung yêu cầu (Prompt tóm tắt):** Yêu cầu AI hỗ trợ tổng hợp nội dung Tư duy Tính toán (M1/M4/M6), nâng cấp slide quyết định `D7`, `D11`, `D12`, tách `D20A`/`D20B`, và phân biệt góc nhìn Data-Driven vs. Temporal trong Beamer LaTeX.
- **Phần AI hỗ trợ:** Soạn nội dung Slide 22 (AI Parser, Guardrails & RSS), gợi ý cấu trúc quyết định và phân tách slide qua các commit `8783c9b`, `f689b0c`, `f71067b`, `5f652bc`, `4ac6b9f`.
- **Tự thực hiện & Kiểm chứng:** Sinh viên tự biên soạn slide Beamer LaTeX, kiểm tra tính nhất quán nội dung, trình bày lại bằng giọng nói riêng trước khi nộp.

### Entry 6 — Tuần 11 (ClaimFinal & Lab 10): Từ đồng nghĩa Offline, Guardrails, Slide D1, VietMap trong parse-query & AI Summary (fix/phuc-claimfinal)
- **Thời gian:** 10/12/2026 – 12/12/2026
- **Công cụ:** Antigravity (Gemini / Claude)
- **Nội dung yêu cầu (Prompt tóm tắt):** Yêu cầu AI hỗ trợ xây dựng từ điển đồng nghĩa offline (`offline_synonyms.py`, 644 dòng), nâng cấp Guardrails chống prompt injection / tin mơ hồ / tên đường giả, viết Slide `D1 (AI Boundary)`, và nối VietMap vào `/api/v1/parse-query`.
- **Phần AI hỗ trợ:** Gợi ý cấu trúc guardrails, mẫu mã `query_parser.py`, `llm_extractor.py`, `test_claimfinal_guardrails.py`, nội dung `AI_USAGE_SUMMARY_GROUP06.md`, và tích hợp `self.geocode_address()` vào `services.py` qua các commit `4af0b17`, `da60ffc`.
- **Tự thực hiện & Kiểm chứng:** Sinh viên tự rà soát bộ từ đồng nghĩa `offline_synonyms.py`, chạy `pytest tests/hazard_parser/test_claimfinal_guardrails.py` pass **36/36 (0.82s)**, kiểm thử trực tiếp Happy Flow & Exceptional Flow trên FastAPI local và Railway (`https://smartroute-demo.up.railway.app`), kiểm tra sửa ánh xạ trường hiển thị VietMap trong `geocoder_search.js` và `user.html`.

## 3. Cam kết học thuật (Academic Integrity)
- Không rò rỉ khóa API, mật khẩu hoặc thông tin nhạy cảm vào repository (`.env` được bảo mật, không commit thực tế).
- Tất cả slide, báo cáo và mã nguồn được sinh viên tự đọc lại, chỉnh sửa và chịu trách nhiệm; AI chỉ hỗ trợ gợi ý, không viết thay hoàn toàn.
- Video thuyết trình sử dụng giọng nói tiếng Việt thực của thành viên nhóm, không sử dụng giọng nói tạo bởi AI.

**Người khai báo:** Lê Quang Nguyên Phúc (`25125070`)  
**Ngày:** 12 / 12 / 2026