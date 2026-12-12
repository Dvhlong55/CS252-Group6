# Full AI Usage Log — Trần Đức Toàn (`25125091`)

> **Học phần:** CS252 — Computational Thinking (Lớp 25A01)  
> **Dự án nhóm:** Group 06 — SmartRoute  
> **Thành viên:** Trần Đức Toàn — MSSV: `25125091` — GitHub: `Toan-Tran-lab`  
> **Mục đích:** Nộp cho phụ trách Hạng mục 4a (Phạm Tiến Dũng) để tổng hợp hồ sơ **AI Usage Declaration** trong `Group06_ZipTool.zip` (Lab 10).  
> **Cập nhật:** 12/12/2026

---

## 1. Tóm tắt công cụ AI sử dụng & Lý do

| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **Antigravity (Gemini)** | Hỗ trợ nghiên cứu tài liệu mô hình độ trễ đèn Webster (M3), triển khai hệ thống cảnh báo tiếp cận & *Point of No Return* (M12), nối cơ chế đa nền tảng Android/iOS Safari (`build_ui.py`, `gps_nav.js`), chuẩn hóa slide Beamer (`04b_`, `07b_`, `D2–D4`, `D20B`) theo `ClaimFinal`, soạn bảng phân công `TASK_ALLOCATION_GROUP06.md` và viết bộ test tự động | Tăng tốc viết boilerplate Python/JavaScript, xử lý tương thích trình duyệt Safari iOS (audio unlock, visual flash, Web Audio beep), rà soát nhất quán ký hiệu toán học LaTeX và sinh test biên | Tự đọc hiểu toàn bộ mã nguồn/diff, tự chạy lại `pytest` (`40/40 passed`) và kiểm thử Node VM giả lập iOS trên Windows, tự kiểm chứng từng khung hình UI và chịu trách nhiệm nội dung vấn đáp |
| **OpenAI Codex / ChatGPT** | Gợi ý cấu trúc ban đầu cho 3 vòng lặp Tư duy Máy tính (M3 Webster) và rà soát tài liệu kỹ thuật Mục 4.1 (Tuần 4), báo cáo Tuần 8 (`SECTION_1_COMPUTATIONAL_THINKING.md`) | Hỗ trợ tổ chức cấu trúc báo cáo kỹ thuật, so sánh rõ hai hướng SPaT vs. Webster và gợi ý test biên khi độ bão hòa $x \to 1$ | Đối chiếu trực tiếp với công thức gốc Webster (1958), tự tính tay ví dụ minh họa trên slide và đối chiếu giao ước tích hợp với các module M5, M7, M8 của nhóm |

---

## 2. Nhật ký sử dụng AI chi tiết (Full AI Log — Group 06 SmartRoute)

### Entry 1 — Tuần 1–4: Nghiên cứu Mục 4.1 (*Traffic Signal Delay*) & Đặc tả M3/M12 (Milestone W4)
- **Thời gian:** 15/10/2026 – 21/10/2026
- **Công cụ:** ChatGPT / Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):** Hỗ trợ khảo sát hai hướng mô hình hóa độ trễ đèn tín hiệu giao thông (Track S-A: SPaT thời gian thực vs. Track S-B: độ trễ kỳ vọng ngẫu nhiên theo công thức hàng đợi Webster), chuẩn hóa công thức, ký hiệu và ví dụ cho Mục 4.1 trong báo cáo và slide Tuần 4.
- **Phần AI hỗ trợ:** Tóm tắt ưu/nhược điểm giữa SPaT và Webster trong bối cảnh hạ tầng giao thông TP.HCM chưa công khai tín hiệu SPaT; hỗ trợ định dạng công thức LaTeX và bảng so sánh.
- **Tự thực hiện & Kiểm chứng:** Tự đối chiếu công thức gốc Webster (1958), tính tay ví dụ chu kỳ đèn đặc trưng khu vực Bình Thạnh và cùng cả nhóm chốt kiến trúc tách tổng ETA thành thời gian di chuyển + thời gian chờ đèn đỏ.

### Entry 2 — Tuần 5–6: Cài đặt Mô hình Đèn tín hiệu Webster (M3) & Cảnh báo Tiếp cận 3 Cấp độ (M12) (`feat/traffic-alert-system`)
- **Thời gian:** 02/11/2026 – 06/11/2026 (`2390512`, `6c9102b`, `3e8d588`, `763bfa1`)
- **Công cụ:** Antigravity (Gemini) / OpenAI Codex
- **Nội dung yêu cầu (Prompt tóm tắt):**
  1. Cài đặt mô hình độ trễ đèn đỏ Webster theo 3 vòng lặp Tư duy Máy tính trong `src/smartroute/signals/webster.py` kèm cầu nối `smartroute_integrations/signal.py` và unit test `tests/routing/test_webster_signal.py`.
  2. Cài đặt động cơ cảnh báo tiếp cận 3 cấp độ (`INFO / WARNING / CRITICAL`) trong `src/smartroute/alerts/proximity.py` kèm `tests/routing/test_traffic_alert.py`, hỗ trợ tra cứu `dict` chuẩn (`763bfa1`) và viết tài liệu hướng dẫn (`docs/traffic_alert/README.md`, `REPORT_traffic_alert.md`).
- **Phần AI hỗ trợ:** Dựng khung module Python, hàm xử lý ngưỡng bão hòa tránh chia cho 0 khi $x \to 1$, bộ unit test cho các ngưỡng khoảng cách/mực nước và dàn ý tài liệu kỹ thuật.
- **Tự thực hiện & Kiểm chứng:** Tự chạy `pytest` trên máy cá nhân kiểm tra toàn bộ ca thường và ca biên (`test_webster_signal.py`, `test_traffic_alert.py`), đồng bộ hóa giao ước tích hợp với nhánh `feat/flood-predictor` của nhóm.

### Entry 3 — Tuần 7–8: Bảng Tra cứu Độ trễ Nút giao, Cảnh báo Giọng nói Web Speech & Báo cáo Tuần 8 (`1898264`, `f8c7646`)
- **Thời gian:** 17/11/2026
- **Công cụ:** Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):** Bổ sung hàm tra cứu nhanh độ trễ nút giao theo khung giờ (`src/smartroute/signals/webster.py`, `tests/routing/test_webster_lookup.py`), khởi tạo module cảnh báo giọng nói tiếng Việt (`src/smartroute/alerts/voice.py`) phục vụ demo mô phỏng phòng I61 và hoàn thiện báo cáo Tư duy Máy tính Tuần 8 (`docs/traffic_alert/SECTION_1_COMPUTATIONAL_THINKING.md`).
- **Phần AI hỗ trợ:** Viết mã tra cứu độ trễ nút giao, cấu trúc thông điệp Web Speech tiếng Việt, bộ unit test tra cứu và rà soát mạch lập luận 4 trụ cột Tư duy Máy tính trong báo cáo.
- **Tự thực hiện & Kiểm chứng:** Chạy kiểm thử tự động `test_webster_lookup.py`, kiểm tra phát giọng nói cảnh báo tiếng Việt trực tiếp trên trình duyệt và phối hợp trình bày giải thích mô hình Webster trong buổi demo phòng I61.

### Entry 4 — Tuần 9–10: Động cơ *Point of No Return* (PoNR), Tương thích Đa nền tảng Android/iOS Safari & Khảo sát Thực địa (`b29f0f9`, `8fd10d9`, `5f6de1f`, `4e4b65a`)
- **Thời gian:** 28/11/2026 – 01/12/2026
- **Công cụ:** Antigravity (Gemini) & OpenAI Codex
- **Nội dung yêu cầu (Prompt tóm tắt):**
  1. Thiết kế và cài đặt `src/smartroute/alerts/point_of_no_return.py` cùng `tests/routing/test_point_of_no_return.py` để phát hiện ngã tư thoát hiểm cuối cùng (*Point of No Return*) khi nước dâng nhanh ($dH/dt > 0$, `safety_buffer <= 0`).
  2. Nối API PoNR và giải pháp tương thích đa nền tảng Android/iOS Safari (`unlockMobileAudioAndSpeech`, `selectVietnameseVoice`, fallback `iosVisualFlashOverlay` + `playBeepSound` khi iOS Safari không hỗ trợ `navigator.vibrate`, kèm `findBrowserEscapeJunction` khi ngoại tuyến) vào `server.py`, `build_ui.py`, `smartroute_demo.html`, `web/static/js/gps_nav.js` và kiểm thử tích hợp Node VM (`tests/routing/test_ponr_server_ui.py`).
  3. Soạn tài liệu kỹ thuật `docs/traffic_alert/WEEK9_PNR_TELEMETRY.md`.
- **Phần AI hỗ trợ:** Triển khai mã nguồn `point_of_no_return.py`, các helper âm thanh/nháy viền đỏ JS cho Safari iOS, viết kịch bản kiểm thử Node VM giả lập iPhone Safari và sửa lỗi đồng bộ nhánh khi tích hợp lên Week 10 `main`.
- **Tự thực hiện & Kiểm chứng:**
  - Chạy toàn bộ bộ kiểm thử Python + Node VM (`test_point_of_no_return.py`, `test_ponr_server_ui.py`) đều PASS, xác minh sửa triệt để lỗi khoảng cách cứng (`50 mét`) trong chuỗi TTS.
  - Trực tiếp thực hiện thu thập dữ liệu đối chứng thực tế với Google Maps trên trục đường được phân công (**Bán đảo Thanh Đa – Bình Quới**, không dùng AI sinh số liệu thực địa).

### Entry 5 — Tuần 10–11 (`ClaimFinal`): Hoàn thiện Slide Beamer M3, M12 & Quyết định D2, D3, D4, D20B (`787efdf`, `fd7f311`, `093a672`, `0db6516`, `d880364`)
- **Thời gian:** 02/12/2026 – 08/12/2026
- **Công cụ:** Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):**
  1. Hoàn thiện slide ví dụ tính tay độ trễ đèn Webster (`04b_`), ví dụ tính tay *Point of No Return* kèm ảnh chụp giao diện thực tế `ponr_alert.jpg` (`07b_`), và giải thích cơ sở chọn ngưỡng $\tau_{\text{buf}}$ (`0 s` cho CRITICAL, `300 s` khớp bước thời gian 5 phút của M5 — `0db6516`).
  2. Chỉnh sửa D2, D3, D4 trong `docs/presentation/Perfect/decisions/mod1_3_input_map_signals.tex` theo góp ý `ClaimFinal` (`d880364`): làm rõ tách tổng thời gian di chuyển ($V=0$ vs. $V \ne 0$), giữ *WHAT* precompute tại D3 (bỏ chi tiết cài đặt `Hash table`/`O(1)`), sắp xếp Approach 1 SPaT trước Approach 2 Webster và chuyển công thức Webster sang D4.
- **Phần AI hỗ trợ:** Chỉnh sửa cú pháp LaTeX Beamer, căn bố cục tránh tràn khung, rà soát thuật ngữ tiếng Anh tự nhiên và đối chiếu sự nhất quán công thức giữa slide với mã nguồn.
- **Tự thực hiện & Kiểm chứng:** Tự kiểm tra toàn bộ ví dụ tính tay, ý nghĩa từng biến/đơn vị, đối chiếu kỹ yêu cầu `claimfinal_task.md` và merge sạch nhánh `fix/duc-toan-claimfinal` vào `main` (`7ecaedd`).

### Entry 6 — Tuần 11 (Lab 10): Hoàn thiện UI Tách ETA/PoNR, Lập Bảng Phân Công Nhóm 06 & Chuẩn Bị Video Demo M3/M12 (`a6186cf`, `203ff7c`, `8924c0d`)
- **Thời gian:** 08/12/2026 – 12/12/2026
- **Công cụ:** Antigravity (Gemini)
- **Nội dung yêu cầu (Prompt tóm tắt):**
  1. Tổng hợp tài liệu **Hạng mục 2 Lab 10** — `docs/task/Week11/TASK_ALLOCATION_GROUP06.md` (`a6186cf`) bao quát đủ 7 thành viên và 4 giai đoạn từ Tuần 1 đến Tuần 11.
  2. Nâng cấp giao diện Demo UI (`build_ui.py`, `smartroute_demo.html` — `203ff7c`, `8924c0d`): hiển thị thanh phân tách trực quan tỷ lệ *Chạy xe / Chờ đèn* trong `Chi tiết tuyến`, vẽ nhánh thoát hiểm PoNR dự phòng, lược bỏ các nhãn nội bộ (`M3`, `M5`, `Webster`) để giao diện gọn sạch cho end-user và phân biệt rõ màu banner cảnh báo `WARNING` (cam) vs. `CRITICAL` (đỏ).
  3. Hỗ trợ chuẩn bị kịch bản luồng demo Happy Flow & Exceptional Flow cho chức năng **M3 & M12** (tuyến ĐH Ngoại Thương CS2 → Bến xe Miền Đông, kích hoạt tự động `navigationHazards`, PoNR `CRITICAL` và giả lập iOS Safari) và lập hồ sơ AI Usage Log cá nhân này.
- **Phần AI hỗ trợ:** Viết mã cập nhật giao diện `build_ui.py`, chạy sinh lại `smartroute_demo.html`, hỗ trợ chuẩn hóa bố cục tài liệu `TASK_ALLOCATION_GROUP06.md` và đối chiếu lịch sử commit Git để lập bảng AI Usage Log.
- **Tự thực hiện & Kiểm chứng:**
  - Chạy `python build_ui.py --repo-only` (`0 corruption`) và chạy lại toàn bộ **40/40 unit/integration tests** của M3 & M12 (`test_webster_signal.py`, `test_webster_lookup.py`, `test_traffic_alert.py`, `test_point_of_no_return.py`, `test_ponr_server_ui.py`).
  - Tự rà soát từng khung hình giao diện thực tế, tự thu âm thuyết minh bằng **giọng tiếng Việt thật** cho 2 video demo độc lập và upload lên YouTube:
    1. Phân tách ETA & Độ trễ đèn tín hiệu (M3): `https://youtu.be/6uSDSPIl18Y`
    2. Cảnh báo tiếp cận ngập, Point of No Return & Dự phòng iOS (M12): `https://youtu.be/E0nJgNHdkUQ`

---

## 3. Cam kết học thuật (Academic Integrity)
- Toàn bộ mã nguồn, công thức tính độ trễ đèn Webster (M3), thuật toán *Point of No Return* (M12) và nội dung slide có AI hỗ trợ đều đã được sinh viên đọc hiểu, tự kiểm thử thực tế trên máy cá nhân và chịu trách nhiệm khi vấn đáp.
- Trong hệ thống runtime của SmartRoute, cả Module M3 (Webster) và Module M12 (cảnh báo tiếp cận & PoNR) đều vận hành hoàn toàn tất định bằng công thức toán học/hình học, **không** sử dụng LLM để ước lượng độ trễ hay ra quyết định cảnh báo an toàn.
- Không có API key, mật khẩu hay thông tin nhạy cảm nào bị đưa lên kho mã nguồn.
- Video thuyết minh demo Lab 10 được thực hiện bằng giọng tiếng Việt thật của sinh viên, không sử dụng giọng thuyết minh AI.

**Người khai báo:** Trần Đức Toàn (`25125091`)  
**Ngày:** 12 / 12 / 2026
