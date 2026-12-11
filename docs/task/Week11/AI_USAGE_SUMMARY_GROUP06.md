# BÁO CÁO TÓM TẮT QUY TRÌNH SỬ DỤNG AI & LÝ DO (AI USAGE SUMMARY & RATIONALE)
**Học phần:** CS252 — Tư duy Máy tính (Computational Thinking) | Học kỳ Thu 2026–2027 · Lớp 25A01, FIT@HCMUS  
**Đồ án nhóm:** *SmartRoute — Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time* (Địa bàn thí điểm: Quận Bình Thạnh, TP. Hồ Chí Minh)  
**Kho mã nguồn:** [GitHub - Dvhlong55/CS252-Group6](https://github.com/Dvhlong55/CS252-Group6)  
**Hạng mục nộp:** Lab 10 — Hạng mục 4b: AI Usage Declaration (Summary & Rationale)  
**Tác giả bản tổng hợp (4b):** Lê Quang Nguyên Phúc (`25125070`)  
**Điều phối viên Phụ lục Nhật ký đầy đủ (4a):** Phạm Tiến Dũng (`25125041`)  
**Ngày phát hành:** 08/12/2026  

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
| 1 | Đỗ Viết Hoàng Long | `25125024` | `Dvhlong55` | Team Lead, Architecture, Web UI (`server.py`, `build_ui.py`), D5 Trust & D13 Look-up Table | Claude, Gemini | Kiểm tra mã nguồn giao diện, review toàn bộ PR, chạy thử nghiệm hệ thống tích hợp cục bộ. | Xem [Phần 5.1](#51-đỗ-viết-hoàng-long-25125024) |
| 2 | Phạm Trung Duy | `25125010` | `myNameIsDy` | M4 & M6 (138+ vehicle catalog, Noisy-OR consensus filter 50m/300s $\ge 80\%$, Formal Spec) | Google Antigravity (Gemini) | Kiểm tra tính chính xác của bộ lọc xác suất Noisy-OR và 4 mức $H_{\text{safe}}$ qua bộ test đơn vị và kiểm chứng thực địa. | Xem [Phần 5.2](#52-phạm-trung-duy-25125010) |
| 3 | Phạm Tiến Dũng | `25125041` | `dogsidtp` | M5 & M7 (UTide 30-day tide forecast, DEM Tide+Rain flood depth, $dH/dt$ & safety_buffer, KPIs) | Claude, Gemini | Đối chiếu kết quả dự báo thủy triều với trạm quan trắc Phú An và dữ liệu lịch sử Bình Thạnh và chạy bộ test thủy văn. | Xem [Phần 5.3](#53-phạm-tiến-dũng-25125041) |
| 4 | Nguyễn Thái Bảo | `25125051` | `ntbaoheyhey` | M2, M8 & M11 (OSMnx graph, FABDEM elevation, Time-Dependent A*, 9 departure slots, V_hub multimodal transfer, FastAPI) | OpenAI Codex, Claude | Kiểm tra tính tối ưu của đường đi A*, tái chạy bộ kiểm thử (pytest/ruff/mypy) và đối chiếu thời gian chạy trên đồ thị OSMnx Bình Thạnh. | Xem [Phần 5.4](#54-nguyễn-thái-bảo-25125051) |
| 5 | Lê Quang Nguyên Phúc | `25125070` | `PureMisery` | M1 & M6 (Vietnamese LLM Query/Hazard Parser, offline Regex fallback & synonyms, Guardrails, RSS news ingestor, DeltaOverlay) | Google Antigravity (Gemini) | Chạy bộ kiểm thử tự động `pytest` (`tests/hazard_parser/`) gồm Happy Flow, nhiễu dự báo, tên đường giả, prompt injection và chế độ Regex offline. | Xem [Phần 5.5](#55-lê-quang-nguyên-phúc-25125070) |
| 6 | Đặng Thanh Toàn | `25125090` | `Risa4224` | M10 (Binh Thanh evaluation scenarios S1-S3/SC1-SC3, 60-trip Google Maps comparison, Limitations) | Claude, Gemini | Đối chiếu trực tiếp số liệu thực địa 60 chuyến đi với mốc thời gian Google Maps thực tế. | Xem [Phần 5.6](#56-đặng-thanh-toàn-25125090) |
| 7 | Trần Đức Toàn | `25125091` | `Toan-Tran-lab` | M3 & M12 (Webster signal delay decomposition, 3-tier proximity alerts & Point of No Return escape turn, Android/iOS TTS/Flash fallback) | Gemini, OpenAI Codex | Kiểm tra độ trễ cảnh báo âm thanh/rung và tính chính xác của mô hình độ trễ tín hiệu Webster. | Xem [Phần 5.7](#57-trần-đức-toàn-25125091) |

---

## V. Phụ lục: Full AI Usage Logs của 7 thành viên (Phối hợp Hạng mục 4a — Phạm Tiến Dũng)

*(Phần này được cấu trúc sẵn sàng để Điều phối viên Phạm Tiến Dũng (`25125041`) trực tiếp nhúng nhật ký phiên làm việc và câu lệnh (raw prompt/session logs) của từng thành viên mà không cần định dạng lại.)*

### 5.1. Đỗ Viết Hoàng Long (`25125024`)
- *(Chờ Phạm Tiến Dũng bổ sung full prompt/session log của Đỗ Viết Hoàng Long theo Hạng mục 4a.)*

### 5.2. Phạm Trung Duy (`25125010`)
- *(Chờ Phạm Tiến Dũng bổ sung full prompt/session log của Phạm Trung Duy theo Hạng mục 4a.)*

### 5.3. Phạm Tiến Dũng (`25125041`)
- *(Chờ Phạm Tiến Dũng bổ sung full prompt/session log của Phạm Tiến Dũng theo Hạng mục 4a.)*

### 5.4. Nguyễn Thái Bảo (`25125051`)
- *(Chờ Phạm Tiến Dũng bổ sung full prompt/session log của Nguyễn Thái Bảo theo Hạng mục 4a.)*

### 5.5. Lê Quang Nguyên Phúc (`25125070`)
- *(Chờ Phạm Tiến Dũng bổ sung full prompt/session log của Lê Quang Nguyên Phúc theo Hạng mục 4a.)*

### 5.6. Đặng Thanh Toàn (`25125090`)
- *(Chờ Phạm Tiến Dũng bổ sung full prompt/session log của Đặng Thanh Toàn theo Hạng mục 4a.)*

### 5.7. Trần Đức Toàn (`25125091`)
- *(Chờ Phạm Tiến Dũng bổ sung full prompt/session log của Trần Đức Toàn theo Hạng mục 4a.)*