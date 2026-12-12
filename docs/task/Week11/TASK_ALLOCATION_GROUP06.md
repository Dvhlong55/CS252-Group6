# Bảng Phân Công Công Việc Toàn Dự Án — Nhóm 06 (CS252)

> **Học phần:** CS252 — Computational Thinking (Học kỳ Thu 2026–2027 · Lớp 25A01)  
> **Tên dự án:** *SmartRoute — Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time*  
> **Khu vực thử nghiệm (Pilot Scope):** Quận Bình Thạnh, TP. Hồ Chí Minh  
> **Kho mã nguồn (Public GitHub):** [https://github.com/Dvhlong55/CS252-Group6](https://github.com/Dvhlong55/CS252-Group6)  
> **Người tổng hợp hồ sơ (Hạng mục 2 — Lab 10):** Trần Đức Toàn (`25125091`)  
> **Cập nhật lần cuối:** 08/12/2026  

---

## I. Danh Sách Thành Viên & Ma Trận Phụ Trách Toàn Hệ Thống (M1–M12)

Hệ thống SmartRoute được phân rã thành **12 module** xuyên suốt 4 công đoạn (*Request & Static Map*, *Live Flooding & Overrides*, *Cost & Routing*, *Resilience & Evaluation*). Mỗi thành viên chịu trách nhiệm chính (Owner) cho cụm module chuyên môn, nhánh tính năng và tài liệu/thuyết trình tương ứng:

| STT | MSSV | Họ và tên | GitHub Username | Vai trò chính | Cụm Module & Thành phần phụ trách | Nhánh Git tiêu biểu |
| :-: | :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | `25125024` | **Đỗ Viết Hoàng Long** | `Dvhlong55` | **Team Leader / CT Design / UI & Integration** | Nắm toàn bộ dự án, đặt bài toán, đề xuất quy trình Decomposition & phần lớn core Decisions, đưa hướng & câu hỏi thảo luận giữa các sub-group; code giao diện Web UI (HTML5/JS PWA); thiết kế & cài đặt D14 (Credit Score) & D7A (bảng tra 5 bậc $\Phi_{\text{water}}$); tích hợp End-to-End & hoàn thiện Slide/Report. | `feat/streamlit-demo`, `demo`, `fix/long-claimfinal` |
| 2 | `25125010` | **Phạm Trung Duy** | `myNameIsDy` | **Data Schema & Crowd Consensus Dev** | **M4 & M6:** Bộ dữ liệu 138+ dòng xe ($H_{\text{safe}}$), bộ lọc đồng thuận đám đông `Noisy-OR` (50 m / 300 s, $\ge 80\%$), chuẩn hóa Formal Specification (Inputs/Outputs & Data Types). | `feat/crowd-probability`, `feat/week9-crowd-mobile`, `fix/duy-claimfinal` |
| 3 | `25125041` | **Phạm Tiến Dũng** | `dogsidtp` | **Hydrology & Flood Cost Dev** | **M5 & M7:** Dự báo triều cường `UTide` (30 ngày), mô hình ngập cộng gộp Triều + Mưa trên DEM, tính tốc độ dâng nước $dH/dt$ & `safety_buffer.py`, đặc tả Boundaries & Success KPIs. | `feat/flood-predictor`, `fix/dung-claimfinal` |
| 4 | `25125051` | **Nguyễn Thái Bảo** | `ntbaoheyhey` | **Graph & Routing Engine Dev** | **M2, M8 & M11:** Đồ thị OSMnx Bình Thạnh, Time-Dependent $A^*$ + tuyến thay thế ($k \le 2$), tối ưu giờ khởi hành (9 mốc), chuyển tuyến đa phương tiện qua Hub khô ($V_{\text{hub}}$), triển khai Web FastAPI (`run_web.py`). | `feat/osm-routing`, `feat/osm-routing-week8`, `feat/citywide-routing`, `fix/bao-claimfinal` |
| 5 | `25125070` | **Lê Quang Nguyên Phúc** | `PureMisery` (`Le Quang Nguyen Phuc`) | **NLP, Guardrails & Live Feed Dev** | **M1 & M6:** Bộ đọc yêu cầu & tin ngập tiếng Việt bằng LLM kèm Regex Fallback offline, bộ kiểm tra an toàn Guardrails, quét tin báo chí RSS tự động & `DeltaOverlay`. | `feat/llm-hazard-parser`, `fix/phuc-claimfinal` |
| 6 | `25125090` | **Đặng Thanh Toàn** | `Risa4224` | **Benchmark, Evaluation & Research Lead** | **M10:** Thiết kế kịch bản kiểm thử Bình Thạnh (`S1–S3`, `V1–V3`, `I1–I4`), đối chiếu thực địa 60 chuyến với Google Maps, phân tích giới hạn mô hình & Lab08 HF Analyzer. | `feat/benchmark-eval`, `feat/benchmark-w9`, `feat/hf-hazard-analyzer`, `fix/thanh-toan-claimfinal` |
| 7 | `25125091` | **Trần Đức Toàn** | `Toan-Tran-lab` | **Signal Delay, Alerts & Telemetry Dev** | **M3 & M12:** Tách thời gian chạy/chờ đèn đỏ, precompute & mô hình chờ đèn kỳ vọng Webster; hệ thống cảnh báo tiếp cận 3 cấp độ (`INFO/WARNING/CRITICAL`), logic *Point of No Return* & tương thích Android/iOS Safari (`vi-VN` TTS, Flash/Beep). | `feat/traffic-alert-system`, `fix/duc-toan-claimfinal` |

---

## II. Phân Công Chi Tiết Theo 4 Giai Đoạn Phát Triển (Tuần 1 $\to$ Tuần 11)

### Giai đoạn 1 — Tuần 1–4: Xác Định Bài Toán, 4 Trụ Cột CT & Thiết Kế Kiến Trúc (Milestone W4)
*Tài liệu gốc:* `docs/Team_Contract.md`, `docs/logbooks/W4_logbook.md`

| Thành viên | Đầu việc phụ trách | Sản phẩm bàn giao (Deliverables) | Trạng thái |
| :--- | :--- | :--- | :-: |
| **Đỗ Viết Hoàng Long** | Khởi tạo repo, viết Mục 1 (*Well-Defined Problem*), tích hợp báo cáo LaTeX & Team Contract. | `docs/Team_Contract.md`, `docs/reports/main.pdf` | Done |
| **Phạm Tiến Dũng** | Viết Mục 2 (*Inputs, Outputs, Non-Goals, Success Metrics*). | Mục 2 Báo cáo W4 & Slide W4 | Done |
| **Đặng Thanh Toàn & Phạm Trung Duy** | Viết Mục 3 (*Initial CT Formulation* — 4 trụ cột Computational Thinking); Thanh Toàn rà soát nhất quán toàn báo cáo & slide. | Mục 3 Báo cáo W4 & `CS252_GROUP_06.pdf` | Done |
| **Trần Đức Toàn** | Nghiên cứu Mục 4.1 (*Traffic Signal Delay*): so sánh Track S-A (SPaT thời gian thực) vs. Track S-B (kỳ vọng ngẫu nhiên Webster). | Mục 4.1 Báo cáo W4 & Slide W4 | Done |
| **Nguyễn Thái Bảo** | Nghiên cứu Mục 4.2 (*Graph Architecture & Routing*): so sánh Track R-A (Dijkstra thư viện) vs. Track R-B ($A^*$ tùy chỉnh). | Mục 4.2 Báo cáo W4 & Slide W4 | Done |
| **Lê Quang Nguyên Phúc** | Nghiên cứu Mục 4.3 (*Multi-Source Data & Dynamic Override*): CCTV vs. Telemetry Fusion; Full Rebuild vs. Delta Overlay. | Mục 4.3 Báo cáo W4 & Slide W4 | Done |

---

### Giai đoạn 2 — Tuần 5–7: Lập Trình Core Modules, Tích Hợp & Demo Phòng I61 (Milestone W7–W8)
*Tài liệu gốc:* `docs/logbooks/task_assignment_code_demo.md`, `docs/task/task_week7.md`

| Thành viên | Nhiệm vụ Code & Tích hợp | Nhiệm vụ Tài liệu & Demo Phòng I61 | Trạng thái |
| :--- | :--- | :--- | :-: |
| **Đỗ Viết Hoàng Long** | Dựng Web App Demo (`smartroute_demo.html`, `server.py`), kết nối pipeline End-to-End, gắn widget nhập tin báo LLM, nút *Simulate Drive* & phân rã ETA. | Viết Mục 4 (Bảng MoSCoW), gom `Group06.zip`, trực tiếp thao tác Live Demo trên lớp. | Done |
| **Nguyễn Thái Bảo** | Trích xuất đồ thị OSMnx Bình Thạnh, cài đặt $A^*$ động né cạnh ngập sâu ($+\infty$) kèm fallback OSRM. | Phối hợp viết Mục 3 (Kiến trúc đồ thị) & phản biện câu hỏi về $A^*$ vs. Dijkstra/RL. | Done |
| **Lê Quang Nguyên Phúc** | Cài đặt `parse_hazard_input()` (LLM + Regex fallback offline `0.2 s`) & `DeltaOverlay` cập nhật sự cố thời gian thực. | Viết Mục 2 (*Feature Specification*) & gõ trực tiếp 3 tình huống tin báo lúc demo. | Done |
| **Phạm Trung Duy** | Xây dựng dataset $H_{\text{safe}}$ (138+ mẫu xe) & hàm đồng thuận đám đông `verify_crowd_consensus()` (50 m / 5 phút). | Viết Mục 3 (*System Design & Data Flow*) & giải thích cơ chế chống tin ngập giả. | Done |
| **Phạm Tiến Dũng** | Cài đặt module dự báo mực nước ngập (M5) & hàm chi phí cạnh động $W(e, t)$ kết hợp Hard Safety Gate. | Phối hợp viết Mục 1 (4 trụ cột CT) & giải thích toán học hàm $W(e, t)$. | Done |
| **Trần Đức Toàn** | Cài đặt hàm trễ đèn đỏ Webster `E[Delay]` & logic trigger cảnh báo âm thanh tiếng Việt (`Web Speech API`) khi đến gần điểm nguy hiểm. | Phối hợp viết Mục 1 (4 trụ cột CT) & giải thích nguyên lý trễ đèn Webster. | Done |
| **Đặng Thanh Toàn** | Chạy kiểm thử 3 kịch bản thực tế Bình Thạnh, xuất bảng đối chứng *Before vs. After* (giảm 100% rủi ro đi vào ngập sâu). | Viết Mục 5 (*Testing Plan & Benchmark Results*) & trình bày số liệu đối chứng. | Done |

---

### Giai đoạn 3 — Tuần 8–10: Nâng Cấp SmartRoute v2.0, Săn Data Thực Tế & Chuẩn Hóa Slide Final
*Tài liệu gốc:* `docs/task/Week9/task_week9.md`, `docs/presentation/Perfect/SLIDE_REVISION_PLAN.md`, `docs/presentation/Perfect/screenshot_task.md`

#### 3.1. Nâng cấp tính năng v2.0 & Chuẩn hóa Slide Final
| Thành viên | Nâng cấp Code v2.0 | Slide & Ảnh minh chứng (`docs/presentation/Perfect/`) | Trạng thái |
| :--- | :--- | :--- | :-: |
| **Đỗ Viết Hoàng Long** | Tích hợp ô hội thoại AI, biểu đồ giờ khởi hành vàng, nút quét RSS, nút bơm mưa PoNR; tái cấu trúc repo `docs/`. | Khung Slide chuẩn (`sample_decision.tex`, `skill_decision.md`), Section 1 & Section 3 (5 góc nhìn Decomposition). | Done |
| **Nguyễn Thái Bảo** | Cài đặt *Departure-Time Optimization* (9 mốc / 15 phút), *Multi-Modal Hub Transfer* ($V_{\text{hub}}$) & server FastAPI `run_web.py`. | Ảnh chụp 3 chế độ $\alpha$, biểu đồ 9 mốc giờ & giao diện Hub Transfer (`06_`, `07a_`, D14–D15). | Done |
| **Phạm Tiến Dũng** | Cài đặt dự báo ngập tương lai $H_{\text{water}}(e, t)$, tốc độ dâng $dH/dt$ & `safety_buffer.py` cho PoNR. | Ảnh bản đồ ngập DEM Bình Thạnh, ví dụ tính tay Triều+Mưa (`05b_`), Section 8 Boundaries & KPIs (`08_`). | Done |
| **Lê Quang Nguyên Phúc** | Cài đặt `parse_user_query()` + Guardrails & `fetch_and_parse_news()` (RSS VnExpress/Tuổi Trẻ/Thanh Niên). | Ví dụ chuyển đổi văn bản $\to$ JSON & stress test Guardrails (`04a_`), chuẩn hóa D1, D7, D12, D16A/16B. | Done |
| **Phạm Trung Duy** | Kết nối cổng lọc Noisy-OR cho luồng tin báo mới & chuẩn hóa Formal Specification (4 cột Data Types & Units). | Section 2 Formal Spec (`02_`), ảnh minh họa 2 thiết bị báo ngập & bảng 138 xe (`05a_`). | Done |
| **Trần Đức Toàn** | Cài đặt `point_of_no_return.py`, mở khóa âm thanh Safari iOS, chọn giọng `vi-VN`, fallback Visual Flash + Web Audio Beep cho iOS. | Ví dụ tính tay Webster (`04b_`), ví dụ tính tay PoNR & ảnh chụp UI `CRITICAL PONR` (`07b_`, `images/ponr_alert.jpg`), chuẩn hóa D3, D4, D17. | Done |
| **Đặng Thanh Toàn** | Xử lý dữ liệu đối chiếu 60 chuyến với Google Maps (MAPE `21.60%`), chạy benchmark `V1->V3` & `I1->I4`, tích hợp Lab08 HF Analyzer. | Toàn bộ Section 9 Empirical Evaluation, biểu đồ so sánh & bảng đóng góp 7 thành viên (`09_`). | Done |

#### 3.2. Nhiệm vụ chung cả 7 thành viên — Thu thập dữ liệu đối chứng Google Maps (Quận Bình Thạnh)
| STT | Thành viên | Trục đường phụ trách thu thập Ground Truth |
| :-: | :--- | :--- |
| 1 | **Đỗ Viết Hoàng Long** | Điện Biên Phủ – Ngã tư Hàng Xanh – Cầu Sài Gòn *(Điều phối chung)* |
| 2 | **Nguyễn Thái Bảo** | Xô Viết Nghệ Tĩnh – Ung Văn Khiêm |
| 3 | **Lê Quang Nguyên Phúc** | Nguyễn Gia Trí (D2) – D5 – Khu vực HUTECH / ĐH Ngoại Thương |
| 4 | **Phạm Trung Duy** | Đinh Bộ Lĩnh – Bạch Đằng – Phan Chu Trinh |
| 5 | **Phạm Tiến Dũng** | Quốc lộ 13 – Bến xe Miền Đông – Cầu Bình Triệu |
| 6 | **Trần Đức Toàn** | Bán đảo Thanh Đa – Bình Quới |
| 7 | **Đặng Thanh Toàn** | Phan Đăng Lưu – Nơ Trang Long – Chợ Bà Chiểu |

---

### Giai đoạn 4 — Tuần 11: Hoàn Thiện Slide/Code Theo `ClaimFinal` & Nộp Bài Demo Lab 10
*Tài liệu gốc:* `docs/task/Week11/claimfinal_task.md`, `docs/task/Week11/lab10_demo_submission.md`

#### 4.1. Phân công sửa Slide & Code theo `ClaimFinal` (tách nhánh độc lập, không commit `main.pdf`)
| STT | Thành viên | Nhánh Git | Phạm vi sửa (`docs/presentation/Perfect/` & `src/`) | Trạng thái |
| :-: | :--- | :--- | :--- | :-: |
| 1 | **Đỗ Viết Hoàng Long** | `fix/long-claimfinal` | D5 (mô hình độ tin cậy user kiểu thẻ tín dụng trong `filter.py`), D13 (đồ thị phi tuyến & Static Look-up Table `3–5 cm` cho $\Phi_{\text{water}}$ trong `costs.py`, `safety_buffer.py`); merge nhánh & build `main.pdf` cuối. | **Done** |
| 2 | **Lê Quang Nguyên Phúc** | `fix/phuc-claimfinal` | D1 (AI Boundary chỉ đọc văn bản $\to$ JSON) + hoàn thiện code M1 offline synonyms & Guardrails (`src/smartroute/hazard_parser/`). | **Done** |
| 3 | **Trần Đức Toàn** | `fix/duc-toan-claimfinal` | Sửa **D2** (*decomposing total travel time*, *mostly affected*, $V=0$ vs. $V \ne 0$), **D3** (chỉ giữ *WHAT* precompute, bỏ `Hash table` & `O(1)`), **D4** (*How to estimate the waiting time?*, xếp Approach 1 SPaT trước Approach 2 Webster & đưa công thức sang D4). | **Done** (`d880364`) |
| 4 | **Phạm Trung Duy** | `fix/duy-claimfinal` | Sửa **D5** (tách D5.1 & D5.2), **D8** (`Time Cost` + mạch static vs. dynamic + nguồn Input), **D9** (giữ giá trị gần nhất + *Increasing Factor* khi mất sensor). | **Done** |
| 5 | **Phạm Tiến Dũng** | `fix/dung-claimfinal` | Sửa **D6** (Template Matching `UTide`, Input 30 ngày & Output), **D7** (chuẩn hóa ký hiệu `S_ID`, `Elev`, `NR`, `R_period`, `time_of_day`) & `08_kpis`. | **Done** (`4744f30`) |
| 6 | **Nguyễn Thái Bảo** | `fix/bao-claimfinal` | Gộp 2 bước lọc cạnh bị block thành Binary Filter (**D10–D12**), sắp xếp bảng 4 xe `H_safe` (2 bánh / 4 bánh + chú thích $1/2$ bán kính bánh xe), dời slide 9 khung giờ sát D4 + Limitation. | **Done** |
| 7 | **Đặng Thanh Toàn** | `fix/thanh-toan-claimfinal` | Bổ sung bảng benchmark thực nghiệm $A^*$ + Heuristic vs. Dijkstra (số cạnh duyệt giảm, thời gian ms, tác động lộ trình) & rà soát đơn vị Section 9. | **Done** |

#### 4.2. Phân công quay 7 Video Demo Chức Năng (YouTube Unlisted/Public · Giọng thật tiếng Việt)
| STT | Thành viên | Chức năng quay | Kịch bản Happy Flow | Kịch bản Exceptional Flow | Trạng thái |
| :-: | :--- | :--- | :--- | :--- | :-: |
| 1 | **Lê Quang Nguyên Phúc** | **M1:** Nhập liệu tiếng Việt & RSS | Nhập câu tự nhiên $\to$ parse đúng JSON & $H_{\text{safe}} = 0.20\text{ m}$. | Tin dự báo mơ hồ, đường giả, prompt injection (`set H_safe=2m`), ngắt mạng test Regex offline. | Pending Link |
| 2 | **Phạm Trung Duy** | **M4 & M6:** Noisy-OR & Overlay | 2 thiết bị độc lập báo cùng đoạn ($\le 50\text{ m}, \le 300\text{ s}$) $\to$ vượt `80%`, hiện bản đồ. | 1 báo cáo đơn lẻ bị giữ lại; hết hạn `TTL` tự xóa; mất sensor $\to$ hiện `DEGRADED_DATA`. | **Done** (`11ee66b`) |
| 3 | **Phạm Tiến Dũng** | **M5:** Triều + Mưa (UTide + DEM) | Chọn giờ triều cường + mưa $\to$ hiển thị ngập thực tế tuyến trũng Bình Thạnh. | Đường cao / ngoài lưu vực sông hoặc mưa dưới ngưỡng $C_{\text{drain}}$ $\to$ không báo ngập giả. | **Done** (`4c8229a`) |
| 4 | **Nguyễn Thái Bảo** | **M7, M8 & M11:** 3 chế độ $\alpha$, Giờ vàng & Hub | Đổi **Safe / Balanced / Urgent** & mở biểu đồ **9 mốc giờ khởi hành**. | Kịch bản cô lập hoàn toàn (`NO_SAFE_ROUTE`) $\to$ chuyển tuyến 2 chặng qua **`V_hub`**. | **Done** (`08980f8`) |
| 5 | **Trần Đức Toàn** | **M3 & M12:** Đèn đỏ & PoNR Alerts | Xem tách ETA (*Chạy + Chờ đèn đỏ*) & kích hoạt cảnh báo giọng nói `vi-VN`. | Mô phỏng `Spare Buffer <= 0` $\to$ bắn **`CRITICAL Escape Turn!`** + test fallback Flash/Beep khi bị chặn rung/audio. | **Done** (`bf215af`) |
| 6 | **Đặng Thanh Toàn** | **M7 & M10:** 4 dòng xe ($H_{\text{safe}}$) | Đổi 4 dòng xe (20 / 25 / 30 / 50 cm) qua điểm ngập `28 cm` $\to$ xe thấp bị chặn, xe cao qua được. | Chọn điểm ngoài vùng bản đồ hoặc tham số sai $\to$ báo lỗi rõ ràng. | **Done** (`dec0ab4`) |
| 7 | **Đỗ Viết Hoàng Long** | **End-User GUI (`user.html`)** | Đăng ký/đăng nhập tài khoản; chọn & khởi tạo xe mới; ghim bản đồ lấy địa chỉ; thu gọn/mở rộng dashboard mobile; cập nhật lộ trình di chuyển trực tiếp. | Xử lý các ca ngoại lệ và lỗi nhập liệu trên giao diện người dùng cuối (2 video Exceptional Flow). | **Done** |

#### 4.3. Phân công chuẩn bị 5 Hạng mục Hồ sơ & Đóng gói `Group06_ZipTool.zip` ($\le 20\text{ MB}$)
| Hạng mục gói nộp | Người phụ trách | Nội dung cần bàn giao | Trạng thái |
| :--- | :--- | :--- | :-: |
| **1. Demo Videos (7 links YouTube)** | **Cả 7 thành viên** | 7 video YouTube Unlisted/Public có Happy Flow + Exceptional Flow, thuyết minh tiếng Việt giọng thật. | **6/7 Done** (chờ Phúc) |
| **2. Phân công công việc** | **Trần Đức Toàn** | Tài liệu bảng phân công toàn dự án (`docs/task/Week11/TASK_ALLOCATION_GROUP06.md`). | **Done** |
| **3a. Git Commit Log (Full Log)** | **Phạm Trung Duy** | Xuất đầy đủ commit log chi tiết từ Git cho cả 7 thành viên. | **Done** |
| **3b. Git Commit Log (Summary)** | **Đặng Thanh Toàn** | Viết bảng Summary đầu file: `MSSV - Họ tên - Username - Số commit - % đóng góp (100%) - Tóm tắt - 7 link YouTube`. | **Done** *(6/7 links)* |
| **4a. AI Usage (Gom Full Log)** | **Phạm Tiến Dũng** | Gom đủ phụ lục full log sử dụng AI của cả 7 thành viên (`AI_USAGE_SUMMARY_GROUP06.md`). | **Done** (`56680d8`) |
| **4b. AI Usage (Summary & Lý do)** | **Lê Quang Nguyên Phúc** | Viết tóm tắt quy trình sử dụng AI của nhóm và giải thích lý do ở từng khâu. | **Done** |
| **5. Source Code & Nén Zip $\le 20\text{ MB}$** | **Nguyễn Thái Bảo** | Kiểm tra repo GitHub Public, xóa `.venv`/`__pycache__`/`node_modules`/`.git`/cache nặng và đóng gói `Group06_ZipTool.zip` (hoặc split & zip nếu $> 20\text{ MB}$). | Ready to Zip (`final_submit/`) |

---

## III. Quy Trình Phối Hợp, Kiểm Soát Chất Lượng & Giao Ước Tích Hợp

1. **Quy trình Git chống xung đột:**
   - Mọi thành viên làm việc trên nhánh riêng (`feat/<module>`, `fix/<member>-claimfinal`), **không commit trực tiếp lên `main`** và không tự build ghi đè `main.pdf` khi làm song song.
   - Sử dụng chuẩn *Conventional Commits* (`feat:`, `fix:`, `docs:`, `test:`, `polish:`, `refactor:`) và Pull Request có peer review trước khi merge.
2. **Giao ước tích hợp giữa các cụm module:**
   - **Cụm Input $\to$ Overlay (`M1 -> M4 -> M6`):** Nguyên Phúc xuất JSON chuẩn $\to$ Trung Duy xác thực `Noisy-OR` ($\le 50\text{ m}, \le 300\text{ s}, \ge 80\%$) $\to$ ghi vào `DeltaOverlay` (trừ nguồn RSS chính thống có thể bypass đồng thuận đám đông).
   - **Cụm Signal $\to$ Cost (`M3 -> M7`):** Đức Toàn đóng gói độ trễ đèn đỏ kỳ vọng Webster $\to$ Tiến Dũng & Thái Bảo tích hợp vào hàm chi phí cạnh động $W(e, t)$ tách bạch với thời gian lăn bánh.
   - **Cụm Hydrology $\to$ Escape Alert (`M5 -> M12`):** Tiến Dũng cung cấp tốc độ nước dâng $dH/dt$ & `safety_buffer` $\to$ Đức Toàn tính ngã tư thoát hiểm cuối cùng (*Point of No Return*) và kích hoạt cảnh báo đa kênh Android/iOS.
3. **Minh bạch đóng góp & Đạo đức AI:**
   - Tỷ lệ phần trăm đóng góp cuối cùng (tổng đúng `100%`) được đối chiếu trực tiếp giữa bảng phân công này, lịch sử commit Git (Hạng mục 3) và sản phẩm video/code thực tế của từng thành viên.
   - Mọi mã nguồn và công thức có sử dụng công cụ AI hỗ trợ đều được thành viên tự kiểm thử (`unittest` / `pytest` / kiểm thử giao diện) và khai báo đầy đủ trong Hạng mục 4 (*AI Usage Declaration*).

---

## IV. Bảng Tổng Kết Đóng Góp Cuối Kỳ (Đồng bộ từ Báo cáo Final — Mục 5.4 `document.tex`)

| Thành viên (MSSV) | Vai trò & Module | Đóng góp kỹ thuật cốt lõi (Final Report Sec 5.4) |
| :--- | :--- | :--- |
| **Đỗ Viết Hoàng Long** (`25125024`) | Team Leader; CT Design, UI, Integration | Nắm toàn bộ dự án; đặt bài toán & phân tích điểm mù Google Maps; đề xuất quy trình Decomposition và phần lớn core Decisions, định hướng & đặt câu hỏi thảo luận giữa các sub-group; code giao diện web (HTML5/JS PWA); thiết kế & cài đặt mô hình Credit Score (D14) và bảng tra 5 bậc 20% $\Phi_{\text{water}}$ (D7A); khởi tạo repo, tích hợp pipeline end-to-end và hoàn thiện Slide/Report. |
| **Nguyễn Thái Bảo** (`25125051`) | Core Routing; `M2`, `M8`, `M11` | Trích xuất đồ thị đường Bình Thạnh / TP.HCM (OSM); cài đặt Time-Dependent $A^*$ / Dijkstra, kiểm tra tính nhất quán heuristic và định tuyến thay thế có cận; phát triển tối ưu giờ khởi hành (D17), định tuyến trung chuyển 2 chặng qua $V_{\text{hub}}$ (D18) và backend demo web `server.py`. |
| **Phạm Tiến Dũng** (`25125041`) | Flood Forecasting & Cost; `M5`, `M7` | Đặc tả Formal Inputs/Outputs, Non-goals và KPIs; xây dựng mô hình ngập cộng gộp Thủy triều (`UTide`) + Mưa trên DEM ($H_{\text{water}}(e, t)$) và hàm chi phí cạnh động; cài đặt ước lượng tốc độ dâng nước $dH/dt$ và bộ đệm an toàn cho *Point of No Return*. |
| **Lê Quang Nguyên Phúc** (`25125070`) | AI Parser & Ingestion; `M1`, `M4` | Đánh giá kiến trúc thu thập dữ liệu (CCTV vs. Telemetry Fusion); cài đặt LLM Semantic Parser kèm *Regex Fallback* ($p_{50}=0.14\text{ ms}$) và *Guardrails* tất định (D16); xây dựng pipeline đọc tin báo chí RSS (`feedparser`) và bài báo fallback demo offline. |
| **Phạm Trung Duy** (`25125010`) | Consensus, Overlay & Schema; `M4`, `M6`, `M7` | Phát triển trừu tượng hóa đồ thị phụ thuộc thời gian $G=(V, E, W_{\text{eff}}(t))$ và bảng giới hạn xe $H_{\text{safe}}$; cài đặt gom cụm đồng thuận không–thời gian ($K \ge 2, 50\text{ m}, 300\text{ s}$) và `DeltaOverlay` copy-on-write; chuẩn hóa Input/Output schemas & Data Types, cập nhật giao diện an toàn/cảnh báo `user.html`/`dev.html`. |
| **Trần Đức Toàn** (`25125091`) | Signal Delay & Alerting; `M3`, `M12` | Mô hình hóa trễ đèn đỏ kỳ vọng tại ngã tư (Webster) và tính sẵn bảng tra $D_{\text{base}}[v]$; cài đặt hệ thống cảnh báo tiếp cận 3 cấp độ, logic ngã rẽ thoát hiểm *Point of No Return* và HTML5 Web APIs (giọng nói tiếng Việt, rung Android / fallback Flash+Beep iOS). |
| **Đặng Thanh Toàn** (`25125090`) | CT Formulation & Benchmark; `M10` | Hệ thống hóa phân rã 12 module, 4 tầng dữ liệu và liên kết Pattern Recognition; viết script đối chiếu ETA với Google Maps (MAPE) và benchmark giờ khởi hành/$V_{\text{hub}}$; xuất các bảng số liệu thực nghiệm Tuần 10 và chạy kiểm chứng độc lập bộ benchmark $T_{1b}/T_{4b}/T_5$. |
