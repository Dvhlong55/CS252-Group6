# Full AI Usage Log — Đỗ Viết Hoàng Long (`25125024`)

> **Học phần** — CS252 · Computational Thinking · Lớp 25A01  
> **Dự án nhóm** — Group 06 · SmartRoute  
> **Thành viên** — Đỗ Viết Hoàng Long · MSSV `25125024` · GitHub `Dvhlong55`  
> **Mục đích** — Phụ lục nhật ký sử dụng AI cá nhân (Hạng mục 4 — AI Usage Declaration, Lab 10).  
> **Cập nhật** — 12/12/2026

---

## 1. Tóm tắt công cụ AI sử dụng & lý do

| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **Google Gemini / Antigravity** | Soạn HTML5/JS cho giao diện người dùng (`user.html`), hỗ trợ viết unit test cho D14/D7A, rà soát đồng bộ slide–report–code và chuyển đổi định dạng `.docx` / `.pptx`. | Giúp dựng nhanh giao diện End-User gọn sạch và kiểm tra chéo các sai lệch số liệu giữa 94 slide Beamer, báo cáo 29 trang và mã nguồn Python. | Trực tiếp kiểm tra từng file giao diện trên trình duyệt, chạy `pytest` cho toàn bộ logic D14 & D7A, kiểm tra cấu trúc XML của `document.docx` và đối chiếu từng trang PDF bằng mắt thường. |

---

## 2. Nhật ký sử dụng AI chi tiết (Giao diện, Kiểm thử & Hoàn thiện tài liệu)

*(Ghi chú: Toàn bộ phần phân tích bài toán, đề xuất khung phân rã Decomposition, phần lớn các Design Decisions và định hướng thảo luận giữa các sub-group do Đỗ Viết Hoàng Long tự thực hiện, không dùng AI.)*

### Entry 1 — Tuần 5–8 · Xây dựng Giao diện Web (HTML5/JS PWA) & Tích hợp End-to-End

- **Thời gian** — 11/2026 – đầu 12/2026.
- **Công cụ** — Google Gemini.
- **Nội dung yêu cầu (prompt tóm tắt)** — Thiết kế giao diện web End-User gọn nhẹ (`smartroute_demo.html` / `user.html`) hiển thị bản đồ Leaflet, form nhập điểm đi/đến, chọn phương tiện, tách chi tiết ETA, biểu đồ giờ khởi hành, tin báo sự cố và luồng dẫn đường GPS.
- **Phần AI hỗ trợ** — Sinh mã khung HTML/CSS/JavaScript cho các modal/panel, hỗ trợ xử lý các lỗi tích hợp liên nền tảng như checksum LF của file GraphML trên Windows và fallback NLP parse độ ngập `30cm`.
- **Tự thực hiện & kiểm chứng** — Long trực tiếp khởi tạo cấu trúc repo chuẩn môn học, kết hợp nhánh của các thành viên vào pipeline End-to-End, chạy thử trực tiếp trên trình duyệt tại `http://127.0.0.1:8000/` và kiểm tra tất cả luồng Happy Flow / Exceptional Flow.

### Entry 2 — Tuần 9–10 · Rà soát đồng bộ Slide & Báo cáo LaTeX (`main.tex`, `document.tex`)

- **Thời gian** — 01–08/12/2026.
- **Công cụ** — Google Gemini.
- **Nội dung yêu cầu (prompt tóm tắt)** — Tạo mẫu slide Decision chuẩn 6 bước (`sample_decision.tex`, `skill_decision.md`), rà soát đồng bộ slide–report–code và sửa lỗi theo góp ý từ `RECORDING_32_LESSONS.md`.
- **Phần AI hỗ trợ** — Chuyển đổi thuật ngữ nội bộ sang ngôn ngữ phổ thông dễ hiểu, kiểm tra chính tả/layout Beamer và đối chiếu chéo số liệu benchmark giữa báo cáo và slide.
- **Tự thực hiện & kiểm chứng** — Biên dịch `pdflatex` nhiều lượt, đọc soát toàn bộ 94 trang `main.pdf` và 29 trang `document.pdf`, tự chỉnh lại bảng phân công đóng góp của nhóm trong Mục 5.4 cho khớp lịch sử Git thực tế.

### Entry 3 — Tuần 11 · Viết Unit Test cho D14/D7A & Đóng gói `.docx`/`.pptx`

- **Thời gian** — 08–12/12/2026.
- **Công cụ** — Google Gemini / Antigravity.
- **Nội dung yêu cầu (prompt tóm tắt)** — Hỗ trợ viết bộ kiểm thử `tests/test_suite/test_claimfinal_d5_d13.py` cho `UserTrustStore` (D14) và bảng tra cứu tĩnh 5 bậc 20% $\Phi_{\text{water}}$ (D7A); đồng bộ slide/report với mã nguồn (`proximity.py`, `delta_overlay.py`); chuyển `document.tex` sang `document.docx` và xuất `main.pdf` sang `main.pptx`.
- **Phần AI hỗ trợ** — Sinh bộ test case cho `test_claimfinal_d5_d13.py`, tiền xử lý bảng `tabularx`/khối `align*` cho Pandoc, và xuất slide PNG 350 DPI sang PowerPoint.
- **Tự thực hiện & kiểm chứng** — Chạy `pytest` đạt **24 passed** trên `tests/crowd_consensus/` và `test_claimfinal_d5_d13.py`; kiểm tra trực tiếp file `document.docx` (đủ 10 bảng, 917 công thức `<m:oMath>`, sạch ký tự `&=` thừa) và `main.pptx` (94 slide `2205×1241 px`) trong `docs/presentation/Perfect/submit/`.
