# BÁO CÁO TÓM TẮT QUY TRÌNH SỬ DỤNG AI & LÝ DO (AI USAGE SUMMARY & RATIONALE)
**Học phần:** CS252 — Tư duy Máy tính (Computational Thinking) | Học kỳ Thu 2026–2027 · Lớp 25A01, FIT@HCMUS  
**Đồ án nhóm:** *SmartRoute — Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time* (Địa bàn thí điểm: Quận Bình Thạnh, TP. Hồ Chí Minh)  
**Kho mã nguồn:** [GitHub - Dvhlong55/CS252-Group6](https://github.com/Dvhlong55/CS252-Group6)  
**Hạng mục nộp:** Lab 10 — Hạng mục 4b: AI Usage Declaration (Summary & Rationale)  
**Tác giả bản tổng hợp (4b):** Lê Quang Nguyên Phúc (`25125070`)  
**Điều phối viên Phụ lục Nhật ký đầy đủ (4a):** Phạm Tiến Dũng (`25125041`)  
**Ngày phát hành:** 08/12/2026 · **Cập nhật Phụ lục 4a:** 12/12/2026 (đã tích hợp đủ 7/7 thành viên)  

---

## I. Nguyên tắc & Ranh giới sử dụng AI của Nhóm 06

Nhóm 06 cam kết tuân thủ tuyệt đối các quy định về liêm chính học thuật và sử dụng Trí tuệ Nhân tạo (AI) như một công cụ hỗ trợ tăng năng suất, không thay thế tư duy phản biện và trách nhiệm cốt lõi của con người. 

Để đảm bảo tính minh bạch, chúng tôi phân định rõ ranh giới giữa **AI trong quá trình phát triển (Development-time AI)** và **AI trong hệ thống thời gian thực (Runtime AI)**:
1. **Development-time AI (Hỗ trợ phát triển):** Các mô hình như Claude, OpenAI Codex và Google Gemini được sử dụng trong quá trình nghiên cứu tài liệu, soạn thảo văn bản, gợi ý cấu trúc mã nguồn (boilerplate), sinh dữ liệu kiểm thử (test cases) và kiểm tra định dạng tài liệu (LaTeX/Markdown). Toàn bộ nội dung sinh ra đều được các thành viên trong nhóm thẩm định, sửa đổi và chịu trách nhiệm trực tiếp.
2. **Runtime AI (Vận hành hệ thống SmartRoute):** Tại tầng runtime của sản phẩm, LLM (Gemini/OpenAI JSON mode) **chỉ bị giới hạn nghiêm ngặt trong Module 1** (phân tích câu truy vấn tiếng Việt tự nhiên thành JSON cấu trúc cho tham số truy vấn lộ trình và báo cáo sự cố giao thông). Hệ thống **luôn có cơ chế Fallback bằng Regex cục bộ và các Guardrails tất định**. **TUYỆT ĐỐI KHÔNG SỬ DỤNG AI** để tính toán đường đi A*, định mức rủi ro mực nước ($H_{\text{safe}}$), công thức thủy văn UTide, hay các quyết định điều hướng an toàn khác.

---

## II. Tóm tắt quy trình sử dụng AI theo 5 khâu & Giải thích lý do

| Khâu | Giai đoạn thời gian | Công cụ AI sử dụng chính | Mục đích sử dụng (Why) | Phương pháp kiểm chứng & Thẩm định (How) |
| :--- | :--- | :--- | :--- | :--- |
| **1. Nghiên cứu tài liệu & dữ liệu** | Tuần 1–4 | Claude, Google Gemini | Khảo sát nhanh các tài liệu học thuật về dự báo ETA đô thị bằng GNN (Derrow-Pinion et al., CIKM '21), nền tảng thuật toán A* (Hart, Nilsson & Raphael, 1968), nguồn dữ liệu ngập lụt TP.HCM, và tài liệu độ cao FABDEM Bristol. | Đối chiếu trực tiếp với tài liệu gốc (Primary sources), kiểm tra các công thức toán học cơ bản (Hart, Nilsson, & Raphael, 1968) và kiểm định tính khả thi của dữ liệu thực địa Bình Thạnh. |
| **2. Thiết kế đặc tả & LaTeX/Beamer** | Tuần 4–11 | Claude, Google Gemini | Hỗ trợ kiểm tra tính đồng nhất về ký hiệu toán học, bố cục tệp LaTeX Beamer cho các buổi báo cáo tuần, và phát hiện lỗi thiếu sót chú thích. | Đọc soát thủ công qua Peer PR Review; loại bỏ các văn phong/thuật ngữ "nặng mùi AI" theo góp ý từ buổi phản biện Recording 32. |
| **3. Triển khai mã nguồn & Tích hợp** | Tuần 5–10 | OpenAI Codex, Google Gemini | Tăng tốc độ viết mã cấu trúc (boilerplate), từ điển Regex/từ đồng nghĩa cho M1, bộ chuyển đổi schema dữ liệu, và kết nối giao diện FastAPI/UI (`server.py`, `build_ui.py`). | Kiểm tra tính tất định của thuật toán cốt lõi qua kiểm thử đơn vị (unit tests); rà soát thủ công trên nhánh tính năng (feature branches); tuyệt đối không để AI quyết định logic an toàn. |
| **4. Kiểm thử tự động & Gỡ lỗi** | Tuần 6–11 | Google Gemini, OpenAI Codex | Sinh các kịch bản kiểm thử biên (boundary & stress test cases) bao gồm tấn công chèn lệnh (prompt injection), nhiễu dự báo triều cường và mưa lớn. | Thực thi `pytest` cục bộ trên máy trạm thực tế, chạy benchmark kiểm tra hiệu năng, sửa lỗi trực tiếp dựa trên kết quả log thực tế. |
| **5. Rà soát chất lượng & Demo** | Tuần 10–11 | Google Gemini | Rà soát tính đồng bộ giữa mã nguồn, slide thuyết trình và danh mục kiểm thử (Demo checklist) cho buổi nghiệm thu Lab 10. | Mô phỏng thủ công các kịch bản Dòng chảy Chính (Happy Flow) và Dòng chảy Ngoại lệ (Exceptional Flow); lồng tiếng video demo 100% bằng giọng nói thật của thành viên nhóm. |

### Chi tiết giải thích theo từng khâu:

- **Khâu 1 (Nghiên cứu & Dữ liệu):** Việc sử dụng AI giúp nhóm tổng hợp tài liệu từ hàng chục bài báo quốc tế về định tuyến thời gian thực trong thời gian ngắn. Tuy nhiên, nhóm không sao chép mù quáng mà trực tiếp kiểm chứng các giả định toán học, xác thực tính tương thích của dữ liệu độ cao FABDEM với hệ tọa độ EPSG:4326/EPSG:32648 tại khu vực Bình Thạnh.
- **Khâu 2 (Đặc tả & LaTeX):** Soạn thảo tài liệu kỹ thuật dài bằng LaTeX thường gặp lỗi biên dịch hoặc lệch ký hiệu. AI hỗ trợ căn chỉnh cú pháp nhanh, giúp nhóm tập trung hoàn toàn vào nội dung thiết kế module thay vì định dạng trình bày. Mọi tài liệu cuối cùng đều được trưởng nhóm và các thành viên kiểm tra kỹ lưỡng.
- **Khâu 3 (Triển khai mã nguồn M1–M12):** Trong các module đòi hỏi cấu trúc lặp lại như bộ phân tích cú pháp truy vấn (M1) hay danh mục phương tiện 138+ loại (M4), AI giúp sinh mã khung (scaffolding). Tuy nhiên, toàn bộ logic cốt lõi như bộ lọc đồng thuận Noisy-OR, thuật toán A* phụ thuộc thời gian (M8), hay mô hình thủy văn ngập lụt DEM (M5) đều do các tác giả chịu trách nhiệm lập trình và kiểm soát hoàn toàn.
- **Khâu 4 (Kiểm thử & Gỡ lỗi):** Việc viết các trường hợp kiểm thử biên cho dữ liệu thời tiết phức tạp tốn nhiều thời gian. AI hỗ trợ sinh ma trận test case đa dạng. Nhóm tiến hành chạy thực tế trên môi trường cục bộ, tự phân tích lỗi và sửa chữa để đảm bảo độ bao phủ mã nguồn (code coverage) đạt yêu cầu kỹ thuật.
- **Khâu 5 (Rà soát & Demo):** AI hỗ trợ kiểm tra chéo (cross-check) giữa tài liệu báo cáo và mã nguồn nhằm phát hiện sự bất nhất trong số liệu. Riêng phần video demo, nhóm tuyệt đối tuân thủ quy tắc sử dụng giọng nói thật của sinh viên, không dùng giọng tổng hợp AI (Text-to-Speech/AI Voice) nhằm đảm bảo tính xác thực của sản phẩm.

---

## III. Những hạng mục nhóm KHÔNG giao cho AI

Để giữ vững chất lượng học thuật và tính độc lập sáng tạo của đồ án CS252, Nhóm 06 kiên quyết **không** ủy quyền cho AI các hạng mục sau:
1. **Ra quyết định thiết kế kiến trúc hệ thống cốt lõi:** Các quyết định phân rã 12 module, lựa chọn cấu trúc bảng tra cứu D13, cơ chế tin cậy D5, và phương pháp phân rã độ trễ tín hiệu giao thông Webster (M3) do nhóm tự nghiên cứu và thiết kế.
2. **Dữ liệu thực địa và đo đạc thực tế (Ground-truth):** 60 chuyến khảo sát thực tế so sánh thời gian di chuyển với Google Maps trong các kịch bản đánh giá S1–S3 tại Quận Bình Thạnh (M10) do thành viên Đặng Thanh Toàn trực tiếp thực hiện và ghi nhận số liệu.
3. **Chịu trách nhiệm học thuật cuối cùng:** Mọi sai sót, khiếm khuyết về kỹ thuật hay kết quả đánh giá trong đồ án đều thuộc về trách nhiệm pháp lý và học thuật của 7 thành viên nhóm trước Hội đồng bộ môn.
4. **Lồng tiếng video Demo:** Toàn bộ video trình diễn sản phẩm (Demo video) được lồng tiếng bằng giọng đọc trực tiếp của sinh viên nhóm, không sử dụng công cụ AI tổng hợp giọng nói.

---

## IV. Ma trận kiểm chứng & Trách nhiệm của 7 thành viên

| STT | Thành viên | Mã số sinh viên | GitHub Handle | Module đảm nhận chính | Công cụ AI chính sử dụng | Phương pháp kiểm chứng cá nhân | Tham chiếu Phụ lục Nhật ký (Mục V) |
| :-: | :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| 1 | Đỗ Viết Hoàng Long | `25125024` | `Dvhlong55` | Team Lead, CT Design, Web UI (`user.html`), Integration, D14 Credit Score & D7A 5-step LUT | Claude, Gemini | Kiểm tra mã nguồn giao diện, chạy `pytest` cho D14/D7A, review PR và đối chiếu đồng bộ Slide–Report–Code. | Xem [Phần 5.1](#51-đỗ-viết-hoàng-long-25125024) |
| 2 | Phạm Trung Duy | `25125010` | `myNameIsDy` | M4 & M6 (138+ vehicle catalog, Noisy-OR consensus filter 50m/300s $\ge 80\%$, Formal Spec) | Claude, Google Antigravity (Gemini) | Kiểm tra tính chính xác của bộ lọc xác suất Noisy-OR và 4 mức $H_{\text{safe}}$ qua bộ test đơn vị và kiểm chứng thực địa. | Xem [Phần 5.2](#52-phạm-trung-duy-25125010) |
| 3 | Phạm Tiến Dũng | `25125041` | `dogsidtp` | M5 & M7 (UTide 30-day tide forecast, DEM Tide+Rain flood depth, $dH/dt$ & safety_buffer, KPIs) | Gemini, OpenAI Codex | Đối chiếu kết quả dự báo thủy triều với trạm quan trắc Phú An và dữ liệu lịch sử Bình Thạnh và chạy bộ test thủy văn. | Xem [Phần 5.3](#53-phạm-tiến-dũng-25125041) |
| 4 | Nguyễn Thái Bảo | `25125051` | `ntbaoheyhey` | M2, M8 & M11 (OSMnx graph, FABDEM elevation, Time-Dependent A*, 9 departure slots, V_hub multimodal transfer, FastAPI) | OpenAI Codex, Claude | Kiểm tra tính tối ưu của đường đi A*, tái chạy bộ kiểm thử (pytest/ruff/mypy) và đối chiếu thời gian chạy trên đồ thị OSMnx Bình Thạnh. | Xem [Phần 5.4](#54-nguyễn-thái-bảo-25125051) |
| 5 | Lê Quang Nguyên Phúc | `25125070` | `PureMisery` | M1 & M6 (Vietnamese LLM Query/Hazard Parser, offline Regex fallback & synonyms, Guardrails, RSS news ingestor, DeltaOverlay) | Antigravity (Gemini / Claude), Gemini API (Runtime) | Chạy bộ kiểm thử tự động `pytest` (`tests/hazard_parser/`) gồm Happy Flow, nhiễu dự báo, tên đường giả, prompt injection và chế độ Regex offline. | Xem [Phần 5.5](#55-lê-quang-nguyên-phúc-25125070) |
| 6 | Đặng Thanh Toàn | `25125090` | `Risa4224` | M10 (Binh Thanh evaluation scenarios S1-S3/SC1-SC3, 60-trip Google Maps comparison, Limitations) | Claude, Gemini | Đối chiếu trực tiếp số liệu thực địa 60 chuyến đi với mốc thời gian Google Maps thực tế. | Xem [Phần 5.6](#56-đặng-thanh-toàn-25125090) |
| 7 | Trần Đức Toàn | `25125091` | `Toan-Tran-lab` | M3 & M12 (Webster signal delay decomposition, 3-tier proximity alerts & Point of No Return escape turn, Android/iOS TTS/Flash fallback) | Gemini, OpenAI Codex | Kiểm tra độ trễ cảnh báo âm thanh/rung và tính chính xác của mô hình độ trễ tín hiệu Webster. | Xem [Phần 5.7](#57-trần-đức-toàn-25125091) |

---

## V. Phụ lục: Full AI Usage Logs của 7 thành viên (Phối hợp Hạng mục 4a — Phạm Tiến Dũng)

*(Phần này đã được Điều phối viên Phạm Tiến Dũng (`25125041`) tổng hợp đầy đủ 7/7 thành viên kèm liên kết trực tiếp tới từng tệp nhật ký chi tiết cá nhân trong `docs/task/Week11/` theo Hạng mục 4a.)*

### 5.1. Đỗ Viết Hoàng Long (`25125024`)
> **Nguồn file đầy đủ:** [`AI_Usage_Log_25125024_DoVietHoangLong.md`](./AI_Usage_Log_25125024_DoVietHoangLong.md) · **GitHub:** `Dvhlong55` · **Cập nhật:** 12/12/2026

#### Công cụ AI sử dụng & Lý do
| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **Google Gemini / Antigravity** | Phân tích bài toán từ giai đoạn khởi tạo đồ án, lên khung quy trình phân rã (*Decomposition*), chuẩn bị bộ câu hỏi định hướng thảo luận/debate giữa các sub-group, soạn HTML5/JS cho giao diện người dùng (`user.html`), viết unit test cho D14/D7A, rà soát đồng bộ slide–report–code và chuyển đổi định dạng `.docx` / `.pptx` | Tăng tốc hệ thống hóa tài liệu, dựng nhanh giao diện End-User gọn sạch và kiểm tra chéo sai lệch số liệu giữa 94 slide Beamer, báo cáo 29 trang và mã nguồn Python | Trực tiếp kiểm tra từng file giao diện trên trình duyệt, chạy `pytest` cho toàn bộ logic D14 & D7A, kiểm tra cấu trúc XML của `document.docx` và đối chiếu từng trang PDF bằng mắt thường |
| **Claude (Anthropic)** | Phản biện và tinh chỉnh cách diễn đạt *Human Language* cho các trang *Problem Definition*, *Abstraction* và *4-Pillar Linkage* trong suốt quá trình phát triển đồ án và hoàn thiện hồ sơ báo cáo | Loại bỏ văn phong nặng tính kỹ thuật/AI, bảo đảm slide và báo cáo trình bày mạch lạc theo đúng 4 trụ cột *Computational Thinking* và 6 chế độ suy luận | Tự đọc soát, chỉnh sửa toàn bộ câu chữ và trực tiếp điều phối các buổi thảo luận nhóm để thống nhất quyết định cuối cùng |

#### Nhật ký chi tiết (4 Entries)
- **Entry 1 (10/2026 · Tuần 1–4 — Khởi tạo đồ án, Đặt bài toán & Phân công thảo luận nhóm · Claude & Google Gemini):**
  - *Yêu cầu:* Từ bài tập về nhà về *Well-Defined Problem* và 4 trụ cột CT, phân tích các điểm mù thực tế của Google Maps khi trời mưa/triều cường tại TP.HCM, đề xuất khung phân rã 5 góc nhìn (*Functional, Data-Driven, Temporal, Structural, Object-Oriented*) và lập bộ câu hỏi mở để các sub-group debate chọn phương án thiết kế.
  - *Kiểm chứng:* Long tự xác định bài toán cốt lõi của SmartRoute tại Quận Bình Thạnh, đề xuất phần lớn các Design Decisions và trực tiếp điều phối các buổi debate để chốt kiến trúc 12 module trước khi giao triển khai.
- **Entry 2 (11/2026 – đầu 12/2026 · Tuần 5–8 — Xây dựng Giao diện Web HTML5/JS PWA & Tích hợp End-to-End · Google Gemini):**
  - *Yêu cầu:* Thiết kế giao diện web End-User gọn nhẹ (`smartroute_demo.html` / `user.html`) với bản đồ Leaflet, form nhập điểm đi/đến, chọn phương tiện, tách chi tiết ETA, biểu đồ giờ khởi hành, tin báo sự cố và luồng dẫn đường GPS; xử lý lỗi checksum LF của file GraphML trên Windows và fallback NLP parse độ ngập `30cm`.
  - *Kiểm chứng:* Tự khởi tạo cấu trúc repo chuẩn môn học, kết hợp nhánh của các thành viên vào pipeline End-to-End, chạy thử trực tiếp trên trình duyệt tại `http://127.0.0.1:8000/` và kiểm tra tất cả luồng Happy Flow / Exceptional Flow.
- **Entry 3 (01–08/12/2026 · Tuần 9–10 — Hoàn thiện Slide 4 Pillars & Báo cáo LaTeX `main.tex`, `document.tex` · Claude & Google Gemini):**
  - *Yêu cầu:* Tạo mẫu slide Decision chuẩn 6 bước (`sample_decision.tex`, `skill_decision.md`), viết Mục 1 (*Problem Definition*), Mục 3 (*Decomposition*), trang *4-Pillar Linkage* và rà soát lỗi theo góp ý `RECORDING_32_LESSONS.md`.
  - *Kiểm chứng:* Biên dịch `pdflatex` nhiều lượt, đọc soát toàn bộ 94 trang `main.pdf` và 29 trang `document.pdf`, tự chỉnh bảng phân công đóng góp Mục 5.4 khớp lịch sử Git thực tế.
- **Entry 4 (08–12/12/2026 · Tuần 11 — Cài đặt Core D14 Credit Score, D7A 5-Step $\Phi_{\text{water}}$ LUT & Đóng gói `.docx`/`.pptx` · Google Gemini / Antigravity):**
  - *Yêu cầu:* Triển khai `UserTrustStore` kiểu Credit Score (`filter.py`), bảng tra cứu tĩnh 5 bậc 20% cho $\Phi_{\text{water}}$ (`costs.py`, `safety_buffer.py`) kèm `tests/test_suite/test_claimfinal_d5_d13.py`; đồng bộ slide/report (`proximity.py`, `delta_overlay.py`); chuyển `document.tex` $\to$ `document.docx` và xuất `main.pdf` $\to$ `main.pptx`.
  - *Kiểm chứng:* Chạy `pytest` đạt **24 passed** (`tests/crowd_consensus/` & `test_claimfinal_d5_d13.py`); kiểm tra trực tiếp `document.docx` (đủ 10 bảng, 917 công thức `<m:oMath>`, sạch ký tự `&=` thừa) và `main.pptx` (94 slide `2205×1241 px`) trong `docs/presentation/Perfect/submit/`.

### 5.2. Phạm Trung Duy (`25125010`)
> **Nguồn file đầy đủ:** [`AI_USAGE_25125010_PHAM_TRUNG_DUY.md`](./AI_USAGE_25125010_PHAM_TRUNG_DUY.md) · **GitHub:** `myNameIsDy` · **Cập nhật:** 12/12/2026

#### Công cụ AI sử dụng & Lý do
| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **Claude (Anthropic)** | Giai đoạn Tuần 1–4: khảo sát nguồn dữ liệu ngập/triều/mưa công khai TP.HCM, tóm tắt bài báo DeepMind/Google Maps ETA và khái niệm heuristic $A^*$, rà soát đơn vị & thuật ngữ Mục 3 (*Initial CT Formulation*) | Tổng hợp nhanh nguồn dữ liệu và tài liệu nền tảng cho báo cáo & slide mốc Tuần 4 (`CS252_GROUP_06.pdf`) | Mở kiểm tra trực tiếp mọi nguồn dữ liệu trích dẫn và đối chiếu lại toàn bộ công thức trước khi nộp cùng Đặng Thanh Toàn |
| **Google Antigravity (Gemini)** | Giai đoạn Tuần 5–11 (quản trị theo quy tắc `AGENTS.md` — *Lazy Senior Dev Mode* & `BOSS_COMMUNICATION_NOTES.md`): triển khai M4 (138 dòng xe $H_{\text{safe}}$) & M6 (`Noisy-OR` consensus 50 m / 300 s, `DeltaOverlay`, `TTL` & `DEGRADED_DATA`), chuẩn hóa Formal Spec (`SCHEMA_SPEC.md`, Slides 5–6, D5/D8/D9), rà lỗi ứng dụng, sửa UTF-8 `cp1258` trên Windows và xuất `Git_Commit_Log_Full.md` | Yêu cầu AI tạo diff nhỏ nhất, tái sử dụng helper sẵn có, diễn đạt slide bằng ngôn ngữ đời thường (bỏ jargon như `$O(1)$`, `Hash Table`) kèm ví dụ kiểm chứng số và tự động chạy test kiểm soát rủi ro | Tự phân vùng đầu việc, tự test luồng đồng thuận 2 thiết bị trên 2 trình duyệt độc lập (chụp ảnh thật), chạy kiểm thử (`20/20 unittest`, `42/42 pytest`, `node --check`), tự review/merge PR và tự quay 2 video demo giọng Việt thật |

#### Nhật ký chi tiết (6 giai đoạn — Tuần 1 đến Tuần 11)
- **Tuần 1–4 (10/2026 · Mốc W4 — Khảo sát nguồn dữ liệu & *Initial CT Formulation* · Claude):**
  - *Yêu cầu:* Tìm nguồn dữ liệu bản đồ ngập, trạm đo triều và mưa công khai TP.HCM; tóm tắt bài báo ETA DeepMind / Google Maps, heuristic $A^*$ và rà soát tính nhất quán đơn vị/thuật ngữ Mục 3.
  - *Kiểm chứng:* Đồng tác giả Mục 3 với Đặng Thanh Toàn; tự mở xác thực từng nguồn trích dẫn và kiểm tra công thức trước khi nộp `CS252_GROUP_06.pdf`.
- **Tuần 5–6 (06/11/2026 · `feat/crowd-probability` — M4 138 dòng xe & Bộ lọc Đồng thuận P7 `Noisy-OR` · Google Antigravity / Gemini 2.5):**
  - *Yêu cầu:* Tổng hợp độ cao gầm/cửa hút gió cho 138 mẫu xe phổ biến Việt Nam ánh xạ sang 4 ngưỡng an toàn (`0.20 m`, `0.25 m`, `0.30 m`, `0.50 m`) kèm tìm kiếm mờ; cài đặt bộ lọc không–thời gian (`Haversine <= 50 m`, `<= 300 s`, `K >= 2`, `Noisy-OR`, bypass tin chính thống `0.99`) và nối vào Leaflet UI (`a981d78` $\to$ `ae887ab`).
  - *Kiểm chứng:* Hoàn thiện `src/smartroute/crowd_consensus/` (`clearance.py`, `dataset.py`, `filter.py`), `SPEC.md`, `REPORT.md` và vượt qua `14/14` test offline trong `tests/crowd_consensus/`.
- **Tuần 7–8 (17–21/11/2026 · Tích hợp liên module & Demo phòng I61 · Google Antigravity / Gemini):**
  - *Yêu cầu:* Mở giao diện `verify_crowd_consensus()` khớp `consensus_adapter.py` và hợp đồng định tuyến, nối hàng đợi xe chưa có trong danh mục (`unlisted_vehicles_queue.json`) vào modal web (`c14d499`, `312c555`) và soạn `SECTION_3_SYSTEM_DESIGN_AND_ARCHITECTURE.md`.
  - *Kiểm chứng:* Tích hợp thành công `ConsensusBridge`, xác minh luồng báo xe mới và diễn tập Q&A demo phòng I61.
- **Tuần 9 (30/11 – 01/12/2026 · `feat/week9-crowd-mobile` — Nâng cấp SmartRoute v2.0 & `SCHEMA_SPEC.md` · Google Antigravity / Gemini):**
  - *Yêu cầu:* Nâng cấp cổng đồng thuận cho luồng RSS + cộng đồng (`TAU_CONF = 0.80`, chống trùng `source_id`/`reporter_id`), bỏ nhập thước đo gầm thủ công trên UI, bật PWA/GPS di động và tổng hợp bảng Input/Output chuẩn kiểu dữ liệu & đơn vị (`f7e55fe`, `ffaeefe`).
  - *Kiểm chứng:* Chạy pass `test_rss_consensus.py` và phát hành `docs/crowd_probability/SCHEMA_SPEC.md`.
- **Tuần 10 (02–04/12/2026 · Slide Final & Ngôn ngữ phổ thông · Google Antigravity / Gemini):**
  - *Yêu cầu:* Hoàn thiện `02_formal_specification_trung_duy.tex` (Slides 5–6) và `05a_mod4_6_overlay_consensus_trung_duy.tex` (Slides 14–15) theo `RECORDING_32_LESSONS.md`, bổ sung sơ đồ `TikZ` và ảnh chụp 2 thiết bị thật (`b2d0b44`, `ada99eb`).
  - *Kiểm chứng:* Tự kiểm thử báo ngập trên 2 trình duyệt/thiết bị độc lập, chụp 5 ảnh minh chứng thật và commit slide hoàn chỉnh.
- **Tuần 11 (09–12/12/2026 · `fix/duy-claimfinal`, Vá lỗi hệ thống & Demo Lab 10 — *Prompt nguyên văn từ session log* · Google Antigravity / Gemini):**
  - *Yêu cầu:* Hoàn thiện sửa **D5, D8, D9**, bổ sung hiển thị `DEGRADED_DATA` + ghi đè `TTL` trên Dev Workbench, xuất `Git_Commit_Log_Full.md` (463 commits) chia thành 8 commit nguyên tử (`9f5896f` $\to$ `eda9894`); kiểm toán vá 6 lỗi ứng dụng + thêm banner cảnh báo `WARNING`/`CRITICAL` chia thành 7 commit (`048d86d` $\to$ `b762ab7`); vá lỗi `UnicodeDecodeError` (`cp1258`) trong `routing/` (`e8bfaaf`); soạn 2 kịch bản demo M4 & M6 và tổng hợp nhật ký AI.
  - *Kiểm chứng:* Chạy `20/20` `unittest`, `42/42` `pytest`, `node --check`, xác minh `default_graph()` tải `146.954` nút dưới `-X utf8=0`; tự quay & thuyết minh giọng Việt thật cho 2 video demo trên YouTube:
    1. M4 (Báo ngập cộng đồng `Noisy-OR`): `https://youtu.be/bgB8QZYyGhE`
    2. M6 (Bảng ngập động `Dynamic Overlay`, `TTL = 10 s` & `DEGRADED_DATA`): `https://youtu.be/0awifaZwBsU`

### 5.3. Phạm Tiến Dũng (`25125041`)
> **Nguồn file đầy đủ:** [`AI_Usage_Log_25125041_PhamTienDung.md`](./AI_Usage_Log_25125041_PhamTienDung.md) · **GitHub:** `dogsidtp` · **Cập nhật:** 12/12/2026

#### Công cụ AI sử dụng & Lý do
| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **ChatGPT Codex (OpenAI Codex)** | Triển khai và tái cấu trúc mã nguồn lõi Module M5 & M7 (`src/flood_predictor/`), tích hợp dữ liệu vệ tinh/thời tiết/triều cường, mở rộng `CitywideFloodForecaster`, xây dựng backend FastAPI + SQLite WAL, kiểm toán bảo mật/lỗi toàn hệ thống (`AUDIT_REPORT.md`) và viết bộ unit/integration test | Tăng tốc lập trình các thành phần tính toán thủy văn, chuyển đổi schema dữ liệu M2–M5, tối ưu hiệu năng/bộ nhớ và sinh ma trận kiểm thử tự động bao phủ nhiều kịch bản biên | Tự đọc hiểu toàn bộ diff, tự chạy `pytest` trên môi trường Windows cục bộ, đối chiếu mực triều dự báo với số liệu quan trắc trạm Phú An và rà soát từng bản vá trước khi commit |
| **Antigravity (Gemini)** | Nghiên cứu tài liệu thủy văn/KPIs, tích hợp giao diện Web User/Dev (`build_ui.py`, `smartroute_demo.html`, `web/static/`), xây dựng tính năng dự báo thời tiết 7 ngày / 3 giờ kèm triều Phú An (`weather_forecast.py`), gỡ lỗi môi trường Windows (RAM 64-bit, UTF-8, Railway/Render), chuẩn hóa slide Beamer (`05b`, `08_kpis`, D6–D7) theo `ClaimFinal` và tổng hợp hồ sơ Lab 10 | Hỗ trợ đối chiếu nhanh giữa mã nguồn và tài liệu LaTeX Beamer, gỡ lỗi tương thích hệ điều hành Windows/triển khai web và rà soát nhất quán ký hiệu toán học | Tự kiểm tra thực tế trên trình duyệt (`server.py` và FastAPI `run_web.py`), chạy lại test tương ứng, rà soát thủ công toàn bộ công thức/đơn vị trên slide và tự thực hiện dữ liệu đối chứng thực địa |

#### Nhật ký chi tiết (6 Entries)
- **Entry 1 (15/10 – 21/10/2026 · Tuần 1–4 — Đặc tả Mục 2 & KPIs · Gemini / OpenAI Codex):**
  - *Yêu cầu:* Khảo sát nguồn dữ liệu thủy triều, lượng mưa, độ cao địa hình TP.HCM (Phú An, Open-Meteo, FABDEM); rà soát cấu trúc Mục 2 (*Inputs, Outputs, Non-Goals, Success Metrics*) cho báo cáo & slide Tuần 4.
  - *Kiểm chứng:* Tự mở kiểm tra khả năng truy cập từng nguồn dữ liệu, thống nhất phạm vi Bình Thạnh và tiêu chí KPIs với nhóm (21/10/2026).
- **Entry 2 (03/11 – 18/11/2026 · Tuần 5–7 — Pipeline M5, M2/GEE & Chi phí Cạnh Động M7 · OpenAI Codex & Gemini):**
  - *Yêu cầu:* Xây dựng `src/flood_predictor/` (`water_depth.py`, `phu_an.py`, `open_meteo.py`, `area.py`, `history.py`, `forecast.py`, `zoning.py`, `response_groups.py`), tích hợp GEE/Tomorrow.io/UTide (`harmonic_tide.py`, `rain_bias.py`), geocoding, và mô hình hóa suy giảm tốc độ theo ngập + độ trễ ổ gà trong chi phí cạnh (`4d9867d`, `6d67666`).
  - *Kiểm chứng:* Tự chạy bộ unit test (`test_area_flood.py`, `test_water_depth.py`, `test_harmonic_tide.py`, `test_gee_rain.py`, `test_rain_bias.py`, `test_road_input_contract.py`...) trên số liệu thực tế trạm Phú An và xác nhận khớp hợp đồng với nhánh `feat/osm-routing`.
- **Entry 3 (27/11 – 29/11/2026 · Tuần 9 — SmartRoute v2.0, $C_{\text{drain}}$ động, `Safety Buffer` PoNR & FastAPI/SQLite · OpenAI Codex & Gemini):**
  - *Yêu cầu:* Triển khai `FutureFloodForecaster`, $C_{\text{drain}}$ động theo triều/mưa/freeboard, $dH/dt$ & `safety_buffer.py` (PoNR), nâng cấp FABDEM/TPI runoff, mô hình tích nước B1 + bất định độ sâu, kết nối API bản đồ ngập 5 km & dựng backend FastAPI + SQLite WAL tách User/Dev.
  - *Kiểm chứng:* Chạy bộ test tích hợp (`test_future_forecast.py`, `test_safety_buffer.py`, `test_m5_server_integration.py`, `test_phase3_4_ingestion_and_ui.py`) và kiểm tra trực tiếp lớp ngập 5 km + PoNR trên trình duyệt.
- **Entry 4 (30/11 – 02/12/2026 · Tuần 10 — Toàn TP.HCM `CitywideFloodForecaster`, Kiểm toán `AUDIT_REPORT.md` & Thực địa · OpenAI Codex & Gemini):**
  - *Yêu cầu:* Mở rộng `CitywideFloodForecaster` (đa trạm triều, lưới mưa đa điểm, `hcmc_m2`, 300k cạnh), tài khoản SQLite, cấu hình Railway/Render, sửa đo RAM Windows 64-bit và kiểm toán vá lỗi bảo mật/logic toàn hệ thống (`AUDIT_REPORT.md`).
  - *Kiểm chứng:* Chạy lại toàn bộ test suite trên Windows 64-bit và tự đo đạc thực địa đối chứng Google Maps trên trục **Quốc lộ 13 – Bến xe Miền Đông – Cầu Bình Triệu** (không dùng AI sinh số liệu).
- **Entry 5 (03/12 – 08/12/2026 · Tuần 10–11 — `ClaimFinal` Slide Beamer M5, Section 8 KPIs & D6–D7 · Gemini & OpenAI Codex):**
  - *Yêu cầu:* Định dạng D6–D7, bổ sung bản đồ ngập DEM Bình Thạnh & ví dụ tính tay Triều+Mưa (`05b`), hoàn thiện Section 8 KPIs và chuẩn hóa ký hiệu toán học (`S_ID`, `Elev(S_ID)`, `NR(S_ID)`, `R_period(t_current)`, `time_of_day`) theo `ClaimFinal` (`4744f30`).
  - *Kiểm chứng:* Tự đối chiếu công thức, ký hiệu và ví dụ tính tay trên slide với cài đặt trong `src/flood_predictor/` trước khi merge `main`.
- **Entry 6 (11/12 – 12/12/2026 · Tuần 11 — Dự báo Thời tiết 7 ngày / 3 giờ, UTF-8 Windows & Video Demo M5 · OpenAI Codex & Gemini):**
  - *Yêu cầu:* Bổ sung `weather_forecast.py` (7 ngày / 3 giờ kèm triều Phú An), cưỡng chế UTF-8 trên Windows (`areas.py`, `boundary.py`, `elevation.py`, `graph_builder.py`), và tổng hợp hồ sơ Hạng mục 4a.
  - *Kiểm chứng:* Chạy `pytest` (`test_weather_forecast.py`, `test_areas.py`, `test_area_memory.py`); tự quay 3 video demo M5 bằng giọng Việt thật (Happy Flow & Exceptional Flow) trên YouTube:
    1. M5.1 (Thủy triều UTide + DEM & lưu vực sông): `https://youtu.be/MRpkG_S9Aw0`
    2. M5.2 (Mưa + Triều & $C_{\text{drain}}$): `https://youtu.be/ykbKxDM1mvQ`
    3. M5.3 (Live Flood Map 5 km — User App): `https://youtu.be/vVVi-fifUxQ`

### 5.4. Nguyễn Thái Bảo (`25125051`)
> **Nguồn file đầy đủ:** [`AI_Usage_Log_25125051_NguyenThaiBao.md`](./AI_Usage_Log_25125051_NguyenThaiBao.md) · **GitHub:** `ntbaoheyhey` · **Cập nhật:** 12/12/2026

#### Công cụ AI sử dụng & Lý do
| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **OpenAI Codex** | Viết và kiểm thử bộ định tuyến M2/M8, tích hợp dữ liệu cao độ, so sánh giờ khởi hành, chuẩn bị bản demo, sửa slide và soạn nhật ký | Một thay đổi về ngưỡng ngập hoặc giờ xuất phát có thể làm đổi cả tuyến đường; Codex giúp chạy lại cùng hành trình, lưu phản hồi API và đối chiếu kết quả trước đó | Lưu các ca kiểm thử, phản hồi HTTP, ảnh giao diện và số liệu đối chiếu $A^*$ với Dijkstra; kiểm tra 3 video Lab 10 đến từng khung hình |
| **Claude (Anthropic)** | Giải thích $A^*$ trong báo cáo nhóm, hỗ trợ soạn yêu cầu cho Codex ở Lab 04; đồng tác giả Git ở các thay đổi về trọng số $\alpha$, tuyến trung chuyển và đồ thị mở rộng | Chia yêu cầu định tuyến thành từng bước có kết quả kiểm tra được và diễn đạt rõ đánh đổi giữa thời gian đi, độ ngập và khả năng qua đường của xe | Đối chiếu bằng ví dụ tính tay, bộ kiểm thử ngưỡng xe, các trường hợp có/mất đường đến trạm và dữ liệu đồ thị |

#### Nhật ký chi tiết (8 Entries)
- **Entry 1 (21/10/2026 · Tuần 4 — Kiến trúc đồ thị và định tuyến · Claude):**
  - *Yêu cầu:* Giải thích cơ chế chọn đường của $A^*$ (chi phí đã đi + heuristic ước lượng) và tác động khi một đoạn đường tăng chi phí cho Mục 4.2.
  - *Kiểm chứng:* Tự tính tay ví dụ báo cáo rồi đối chiếu bằng mã (chi phí tuyến tăng từ 4 lên 6 sau khi đổi trọng số).
- **Entry 2 (01–06/11/2026 · Lab 04 — Dựng đồ thị Bình Thạnh, $A^*$ và dữ liệu cao độ FABDEM · Claude & OpenAI Codex):**
  - *Yêu cầu:* Dựng đồ thị từ OpenStreetMap, tìm tuyến theo chi phí động, loại đoạn vượt ngưỡng ngập và xuất độ cao dọc đoạn đường cho M5.
  - *Kiểm chứng:* Đối chiếu với NetworkX, kiểm tra tuyến chuẩn và lưu hồi quy; kiểm chứng ô raster FABDEM `N10E106` và định dạng đầu ra.
- **Entry 3 (16–20/11/2026 · Lab 06 — Demo định tuyến khi đoạn đường bị ngập · OpenAI Codex):**
  - *Yêu cầu:* Minh họa hành trình Hàng Xanh – Ung Văn Khiêm với Honda Vision khi vùng D5 bị ngập.
  - *Kiểm chứng:* Lúc 10:00 (ngập `0 cm`) xe đi qua D5; lúc 17:30 (ngập mô phỏng `32 cm > 20 cm` của Vision), phản hồi HTTP và bản đồ đều thể hiện tuyến vòng.
- **Entry 4 (27/11/2026 · Lab 07 — So sánh 9 giờ khởi hành · OpenAI Codex):**
  - *Yêu cầu:* So sánh 9 mốc cách nhau 15 phút, dự báo độ ngập tại thời điểm xe đến từng đoạn (`GET /api/departures`) và phân biệt đi nhanh nhất vs. đến đích sớm nhất.
  - *Kiểm chứng:* Chạy 11 kiểm thử; ở ca 18:30 đợi 2 giờ giảm `140 s` chạy xe nhưng đến đích muộn hơn; ca 15:59 kiểm tra riêng đoạn D5 khi nước tăng từ `0` lên `21 cm` lúc 16:00.
- **Entry 5 (01–04/12/2026 · Tuần 10 & Lab 08 — 3 chế độ $\alpha$ và tuyến 2 chặng `V_hub` · Claude & OpenAI Codex):**
  - *Yêu cầu:* Triển khai 3 chế độ An toàn / Bình thường / Gấp ($\alpha = 0.30 / 0.60 / 0.85$) và `plan_multimodal` đổi xe qua trạm khô khi xe cá nhân bị cô lập.
  - *Kiểm chứng:* Kiểm tra giữ vững ngưỡng ngập cứng khi đổi $\alpha$; benchmark Tuần 9 trên 20 ca cho 14 tuyến trực tiếp và 6 tuyến 2 chặng qua Hàng Xanh (thời gian đổi xe `600 s`).
- **Entry 6 (01/12/2026 · Tuần 10 — Mở rộng phạm vi đồ thị toàn TP.HCM · Claude):**
  - *Yêu cầu:* Mở rộng bản đồ từ Bình Thạnh sang nội thành & Thủ Đức, cho phép máy chủ chọn đồ thị theo bộ nhớ.
  - *Kiểm chứng:* Lưu mã kiểm tra đầu vào và số nút/cạnh sau rút gọn (đồ thị xe máy mở rộng: `146.954` nút, `330.998` cạnh có hướng).
- **Entry 7 (03 & 10/12/2026 · Tuần 11 — Rà slide `ClaimFinal` · OpenAI Codex):**
  - *Yêu cầu:* Minh họa 3 chế độ, 9 giờ khởi hành, trạm đổi xe bằng ảnh thật; sửa D10–D12 và dời slide ùn tắc theo khung giờ cạnh D4 (`fix/bao-claimfinal`).
  - *Kiểm chứng:* Đối chiếu từng slide với ảnh chụp từ giao diện SmartRoute và kiểm tra bản PDF xuất ra.
- **Entry 8 (10 & 12/12/2026 · Lab 10 — Tách video theo tính năng & lập AI Usage Log · OpenAI Codex & FFmpeg/ffprobe):**
  - *Yêu cầu:* Tách bản quay 4K thành 3 video độc lập theo từng tính năng (**Ba chế độ di chuyển** 41s, **Giờ vàng khởi hành** 22s, **Trung chuyển qua Hàng Xanh** 34s) để tự thu thuyết minh tiếng Việt giọng thật và lập AI Usage Log đối chiếu Git.
  - *Kiểm chứng:* Kiểm tra từng khung hình, phụ đề, giải mã cả 3 MP4 (`3840 × 2160 @ 30 fps`); phần thuyết minh do Nguyễn Thái Bảo tự thu bằng giọng Việt thật trước khi nộp.

### 5.5. Lê Quang Nguyên Phúc (`25125070`)
> **Nguồn file đầy đủ:** [`AI_Usage_Log_25125070_LeQuangNguyenPhuc.md`](./AI_Usage_Log_25125070_LeQuangNguyenPhuc.md) · **GitHub:** `PureMisery` · **Cập nhật:** 12/12/2026

#### Công cụ AI sử dụng & Lý do
| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **Antigravity (Gemini / Claude)** | Thiết kế đặc tả, sinh mã LLM Parser, Geocoder 3 tầng, Guardrails, RSS Ingestor, tích hợp Firebase/Translate và soạn slide Beamer LaTeX | Hỗ trợ nhanh các module phức tạp, giảm thời gian nghiên cứu tài liệu và chuẩn hóa cấu trúc kiểm thử | Sinh viên tự review, refactor, kiểm thử toàn bộ mã AI trước khi tích hợp và không commit khóa API/thông tin nhạy cảm |
| **Gemini API (Runtime trong hệ thống)** | Dịch vụ AI runtime giới hạn trong Module 1 của SmartRoute | Cung cấp khả năng phân tích ngôn ngữ tự nhiên tiếng Việt theo thời gian thực cho ứng dụng | Sinh viên tự cấu hình API key qua `.env`, kiểm tra phản hồi JSON và xác minh cơ chế fallback Regex offline khi lỗi runtime |

#### Nhật ký chi tiết (6 Entries)
- **Entry 1 (01/11 – 04/11/2026 · Tuần 4–5 — LLM Hazard Parser, `DeltaOverlay` & Spatial Matcher `feat/llm-hazard-parser` · Antigravity Gemini / Claude):**
  - *Yêu cầu:* Hỗ trợ đặc tả Lab 4, viết mã trích xuất nguy cơ từ văn bản (`llm_extractor.py`), mô hình suy giảm động (`delta_overlay.py` với $H(t) = H_{\text{peak}} e^{-\lambda \Delta t}$), trình khớp cạnh OSM (`spatial_matcher.py`) và `PhysicsFloodLoader` (`9a7cdc7` $\to$ `5feecb3`).
  - *Kiểm chứng:* Tự review, refactor, nối cầu đồng thuận với module của Phạm Trung Duy và kiểm tra tính nhất quán dữ liệu trên nhánh `feat/llm-hazard-parser`.
- **Entry 2 (17/11 – 18/11/2026 · Tuần 8 — Chuẩn hóa `parse_hazard_input`, Regex Offline `< 0.2 s` & Báo cáo MVP · Antigravity Gemini / Claude):**
  - *Yêu cầu:* Chuẩn hóa `parse_hazard_input()`, xây dựng cơ chế Dual-Mode fallback Regex offline `< 0.2 s` và hỗ trợ soạn báo cáo MVP Tuần 8 (M4/M6) cùng `DEMO_I61_CHEATSHEET.md` (`6c94f3d`, `296c757`).
  - *Kiểm chứng:* Kiểm thử tốc độ offline trên Windows, xác minh quy đổi tiếng lóng (như *"ngập gần nửa bánh xe"* $\to$ `30 cm`) và độ chính xác trước khi nộp.
- **Entry 3 (27/11/2026 · Tuần 9 — Firebase RTDB, Google Translate API, `query_parser.py` & `rss_ingestor.py` · Antigravity Gemini / Claude):**
  - *Yêu cầu:* Tích hợp `firebase_store.py`, `translator.py`, `query_parser.py` và `rss_ingestor.py` để thu thập và dịch dữ liệu nguy cơ (`581d421`).
  - *Kiểm chứng:* Tự cấu hình credentials bảo mật (không hardcode khóa API), kiểm thử kết nối RTDB, dịch ngôn ngữ và ingest RSS cục bộ.
- **Entry 4 (30/11/2026 · Tuần 9–10 — Geocoder 3 tầng & Sửa lỗi Audit `demo_fix` · Antigravity Gemini / Claude):**
  - *Yêu cầu:* Xây dựng Geocoder 3 tầng (VietMap v3, Wikidata alias fallback, OSM Photon), giao diện tìm kiếm + 10 địa điểm gần đây, đồng hồ VN, i18n EN/VI và sửa lỗi audit bảo mật `N-01`, `F-0002`–`F-0021` (`d15b33f`, `72e463a`, `7dd1a47`, `aaa159f`).
  - *Kiểm chứng:* Tích hợp biến môi trường `.env` (`VIETMAP_API_KEY`, `FIREBASE_DB_URL`), kiểm tra luồng tìm kiếm và chạy lại audit xác nhận khắc phục lỗi trên `demo_fix`.
- **Entry 5 (01/12 – 03/12/2026 · Tuần 10 — Tổng hợp CT M1/M4/M6 & Nâng cấp Slide thuyết trình · Antigravity Gemini / Claude):**
  - *Yêu cầu:* Tổng hợp nội dung CT (M1/M4/M6), nâng cấp các slide quyết định `D7`, `D11`, `D12`, tách `D20A`/`D20B`, phân biệt Data-Driven vs. Temporal và soạn Slide 22 (`8783c9b` $\to$ `4ac6b9f`).
  - *Kiểm chứng:* Tự biên soạn Beamer LaTeX, kiểm tra tính nhất quán nội dung và trình bày lại bằng giọng nói riêng.
- **Entry 6 (10/12 – 12/12/2026 · Tuần 11 `fix/phuc-claimfinal` — Từ đồng nghĩa Offline, Guardrails, Slide D1, VietMap trong `parse-query` & AI Summary · Antigravity Gemini / Claude):**
  - *Yêu cầu:* Xây dựng `offline_synonyms.py` (644 dòng), nâng cấp Guardrails chống prompt injection / tin mơ hồ / tên đường giả (`query_parser.py`, `llm_extractor.py`, `test_claimfinal_guardrails.py`), viết Slide `D1 (AI Boundary)`, soạn `AI_USAGE_SUMMARY_GROUP06.md` và nối `self.geocode_address()` vào `/api/v1/parse-query` (`4af0b17`, `da60ffc`).
  - *Kiểm chứng:* Tự rà soát `offline_synonyms.py`, chạy `pytest tests/hazard_parser/test_claimfinal_guardrails.py` pass **36/36 (0.82 s)**, kiểm thử Happy Flow & Exceptional Flow trên FastAPI local và Railway (`https://smartroute-demo.up.railway.app`), đồng thời kiểm tra ánh xạ trường hiển thị VietMap trong `geocoder_search.js` và `user.html`.

### 5.6. Đặng Thanh Toàn (`25125090`)
> **Nguồn file đầy đủ:** [`AI_Usage_Log_25125090_DangThanhToan.md`](./AI_Usage_Log_25125090_DangThanhToan.md) · **GitHub:** `Risa4224` · **Cập nhật:** 10/12/2026

#### Công cụ AI sử dụng & Lý do
| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **Claude (Claude Code / Desktop)** | Dựng khung kịch bản benchmark, kiểm chứng số liệu báo cáo/slide, soạn nháp tài liệu kỹ thuật Lab 04, Lab 06, Week 10 | Tăng tốc viết boilerplate script đánh giá và rà soát đồng bộ số liệu LaTeX trên nhiều file | Tự chạy lại script trên Windows, kiểm tra log thực tế, đối chiếu số liệu Google Maps và sửa lỗi phát sinh |
| **Antigravity (Gemini)** | Triển khai feature Lab 08 (`hf_analyzer`), chạy thực nghiệm benchmark $A^*$ vs. Dijkstra (`astar_vs_dijkstra_claimfinal.py`), cập nhật Slide Section 9, tổng hợp bảng Git Commit Log Summary | Gỡ lỗi môi trường Windows (UTF-8/PowerShell, `PYTHONUTF8=1`), viết unit/integration test và định dạng bảng LaTeX/Markdown | Tự kiểm tra `pytest`/`ruff`, chạy thực tế giao diện web (`run_web.py`), tự quay video demo giọng thật trên YouTube |

#### Nhật ký chi tiết (5 Entries)
- **Entry 1 (06/11 – 20/11/2026 · Tuần 4–8 — Thiết kế Benchmark & Đánh giá ban đầu M10 · Claude / Antigravity Gemini):**
  - *Yêu cầu:* Xây dựng bộ kịch bản kiểm thử Bình Thạnh (`S1–S3`, `V1–V3`, `I1–I4`), tách báo cáo tuần và chuẩn hóa cấu trúc nhánh `feat/benchmark-eval`, `feat/benchmark-eval-w8`.
  - *Kiểm chứng:* Tự chạy bộ test benchmark trên máy cá nhân, xác nhận V3 đạt `0%` vi phạm vùng ngập vượt ngưỡng $H_{\text{safe}}$.
- **Entry 2 (20/11/2026 · Lab 06 — Cảnh báo Hầm chui qua Overpass API `feat/underpass-warning` · Claude Code & Antigravity Gemini):**
  - *Yêu cầu:* Thiết kế module `src/smartroute/underpass/` dùng Overpass API kèm fallback OSM ngoại tuyến, không ảnh hưởng thuật toán $A^*$.
  - *Kiểm chứng:* Chạy live `python run_underpass.py refresh` (HTTP 200, 40 ways Bình Thạnh), `pytest` (`32 passed`), sửa tile map sang Esri World Street Map và tự quay video demo.
- **Entry 3 (28/11 – 30/11/2026 · Lab 08 — Bộ phân tích Tin báo Ngập bằng Hugging Face API `feat/hf-hazard-analyzer` · Antigravity Gemini):**
  - *Yêu cầu:* Tích hợp Hugging Face Inference API vào `/api/hf_analyze`, `/api/parse_hazard` và giao diện web để đánh giá độ khẩn cấp & lọc tin nhiễu.
  - *Kiểm chứng:* Chạy `ruff check` (`0` lỗi), `pytest` (`9/9 passed` + `3/3 replay server passed`), kiểm tra kết nối live Hugging Face Hub và quay video demo.
- **Entry 4 (01/12 – 04/12/2026 · Tuần 10 — Đối chiếu Thực địa 60 chuyến Google Maps & Slides 23–28 · Claude / Antigravity Gemini):**
  - *Yêu cầu:* Tổng hợp dữ liệu 60 chuyến Google Maps (tối 30/11/2026 tại Bình Thạnh), tính MAPE (`21,60%`, median `14,18%`), vẽ biểu đồ `pgfplots` và hoàn thiện Section 5 / Section 9 Beamer.
  - *Kiểm chứng:* Tự thu thập/kiểm tra số liệu đối chứng 60 chuyến thực tế, xác minh sai số và minh họa tuyến khô/ngập.
- **Entry 5 (10/12/2026 · Tuần 11 `ClaimFinal` & Lab 10 — Benchmark $A^*$ + Heuristic vs. Dijkstra & Git Commit Summary · Antigravity Gemini):**
  - *Yêu cầu:* Viết `benchmarks/routing/astar_vs_dijkstra_claimfinal.py` đo thực nghiệm trên đồ thị Bình Thạnh & TP.HCM, cập nhật Slide 27 Section 9 và tổng hợp Phần A Summary trong `Git_Commit_Log_Full.md`.
  - *Kiểm chứng:* Xác nhận số liệu thực nghiệm thật (Bình Thạnh giảm `-15,9%` cạnh `5.687 → 4.784`, TP.HCM giảm `-20,7%` cạnh `89.471 → 70.995`, sai lệch ETA `0,00 s`); tự chạy `run_web.py` và quay video demo M7 & M10 giọng Việt thật trên YouTube: `https://youtu.be/U4HOBC0ZID0`.

### 5.7. Trần Đức Toàn (`25125091`)
> **Nguồn file đầy đủ:** [`AI_Usage_Log_25125091_TranDucToan.md`](./AI_Usage_Log_25125091_TranDucToan.md) · **GitHub:** `Toan-Tran-lab` · **Cập nhật:** 12/12/2026

#### Công cụ AI sử dụng & Lý do
| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **Antigravity (Gemini)** | Nghiên cứu mô hình trễ đèn Webster (M3), triển khai cảnh báo tiếp cận & *Point of No Return* (M12), nối cơ chế Android/iOS Safari (`build_ui.py`, `gps_nav.js`), chuẩn hóa slide Beamer (`04b_`, `07b_`, `D2–D4`, `D20B`), soạn `TASK_ALLOCATION_GROUP06.md` và viết bộ test tự động | Tăng tốc viết boilerplate Python/JS, xử lý tương thích iOS Safari (audio unlock, visual flash, Web Audio beep), rà soát ký hiệu LaTeX và sinh test biên | Tự đọc hiểu diff, tự chạy `pytest` (`40/40 passed`) + Node VM giả lập iOS trên Windows, tự kiểm chứng từng khung hình UI |
| **OpenAI Codex / ChatGPT** | Gợi ý cấu trúc 3 vòng lặp CT cho M3 Webster, rà soát Mục 4.1 (Tuần 4) và báo cáo Tuần 8 (`SECTION_1_COMPUTATIONAL_THINKING.md`) | Tổ chức cấu trúc báo cáo kỹ thuật, so sánh SPaT vs. Webster và gợi ý test biên khi độ bão hòa $x \to 1$ | Đối chiếu công thức gốc Webster (1958), tự tính tay ví dụ slide và đối chiếu giao ước tích hợp với M5, M7, M8 |

#### Nhật ký chi tiết (6 Entries)
- **Entry 1 (15/10 – 21/10/2026 · Tuần 1–4 — Nghiên cứu Mục 4.1 *Traffic Signal Delay* & Đặc tả M3/M12 · ChatGPT / Antigravity Gemini):**
  - *Yêu cầu:* So sánh Track S-A (SPaT) vs. Track S-B (Webster) và chuẩn hóa công thức, ví dụ cho báo cáo & slide Tuần 4.
  - *Kiểm chứng:* Đối chiếu công thức gốc Webster (1958), tự tính tay ví dụ chu kỳ đèn Bình Thạnh và chốt kiến trúc tách ETA cùng nhóm.
- **Entry 2 (02/11 – 06/11/2026 · Tuần 5–6 — Cài đặt M3 Webster & M12 Cảnh báo 3 Cấp độ `feat/traffic-alert-system` · Antigravity Gemini / OpenAI Codex):**
  - *Yêu cầu:* Cài đặt `src/smartroute/signals/webster.py`, `smartroute_integrations/signal.py`, `src/smartroute/alerts/proximity.py` (`INFO/WARNING/CRITICAL`) kèm tài liệu & unit test (`2390512`, `6c9102b`, `3e8d588`, `763bfa1`).
  - *Kiểm chứng:* Chạy `pytest` (`test_webster_signal.py`, `test_traffic_alert.py`) cả ca thường và ca biên $x \to 1$, đồng bộ giao ước tích hợp với `feat/flood-predictor`.
- **Entry 3 (17/11/2026 · Tuần 7–8 — Tra cứu Độ trễ Nút giao, Cảnh báo Giọng nói Web Speech & Báo cáo Tuần 8 · Antigravity Gemini):**
  - *Yêu cầu:* Bổ sung tra cứu độ trễ nút giao theo khung giờ (`webster.py`), khởi tạo cảnh báo giọng nói tiếng Việt (`voice.py`) và hoàn thiện `SECTION_1_COMPUTATIONAL_THINKING.md` (`1898264`, `f8c7646`).
  - *Kiểm chứng:* Chạy `test_webster_lookup.py`, kiểm tra phát giọng nói tiếng Việt trực tiếp trên trình duyệt và trình bày tại buổi demo phòng I61.
- **Entry 4 (28/11 – 01/12/2026 · Tuần 9–10 — Động cơ *Point of No Return* (PoNR), Đa nền tảng Android/iOS Safari & Thực địa · Antigravity Gemini & OpenAI Codex):**
  - *Yêu cầu:* Cài đặt `point_of_no_return.py`, nối API PoNR và fallback đa nền tảng iOS Safari (`unlockMobileAudioAndSpeech`, `iosVisualFlashOverlay`, `playBeepSound`, `findBrowserEscapeJunction`) vào `server.py`, `build_ui.py`, `gps_nav.js` kèm `WEEK9_PNR_TELEMETRY.md` (`b29f0f9`, `8fd10d9`, `5f6de1f`, `4e4b65a`).
  - *Kiểm chứng:* Chạy toàn bộ test Python + Node VM (`test_point_of_no_return.py`, `test_ponr_server_ui.py`) PASS; tự đo đạc thực địa đối chứng Google Maps trên trục **Bán đảo Thanh Đa – Bình Quới** (không dùng AI sinh số liệu).
- **Entry 5 (02/12 – 08/12/2026 · Tuần 10–11 `ClaimFinal` — Slide Beamer M3/M12 & D2–D4, D20B · Antigravity Gemini):**
  - *Yêu cầu:* Hoàn thiện `04b_`, `07b_` (kèm ảnh `ponr_alert.jpg`, giải thích $\tau_{\text{buf}}$ `0 s / 300 s`) và sửa D2, D3, D4 theo `ClaimFinal` (`d880364`, merge `7ecaedd`).
  - *Kiểm chứng:* Tự rà soát toàn bộ ví dụ tính tay, biến/đơn vị và đối chiếu `claimfinal_task.md`.
- **Entry 6 (08/12 – 12/12/2026 · Tuần 11 Lab 10 — UI Tách ETA/PoNR, `TASK_ALLOCATION_GROUP06.md` & Video Demo M3/M12 · Antigravity Gemini):**
  - *Yêu cầu:* Lập `TASK_ALLOCATION_GROUP06.md` (`a6186cf`), nâng cấp UI tách tỷ lệ Chạy xe/Chờ đèn & vẽ nhánh thoát hiểm PoNR (`203ff7c`, `8924c0d`), chuẩn bị kịch bản demo và AI Usage Log cá nhân.
  - *Kiểm chứng:* Chạy `python build_ui.py --repo-only` (`0 corruption`) và **40/40 tests** của M3 & M12 PASS; tự quay & thuyết minh giọng Việt thật cho video demo M3 & M12 trên YouTube: `https://youtu.be/UITNs3wCPzg`.