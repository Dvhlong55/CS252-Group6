# Full AI Usage Log — Đỗ Viết Hoàng Long (`25125024`)

> **Học phần** — CS252 · Computational Thinking · Lớp 25A01  
> **Dự án nhóm** — Group 06 · SmartRoute  
> **Thành viên** — Đỗ Viết Hoàng Long · MSSV `25125024` · GitHub `Dvhlong55`  
> **Mục đích** — Phụ lục cá nhân cho Phạm Tiến Dũng tổng hợp Hạng mục 4a, AI Usage Declaration của Lab 10.  
> **Cập nhật** — 12/12/2026

---

## 1. Tóm tắt công cụ AI sử dụng & lý do

| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng bởi sinh viên |
| :--- | :--- | :--- | :--- |
| **Google Gemini / Antigravity** | Phân tích bài toán từ giai đoạn khởi tạo đồ án, lên khung quy trình phân rã (Decomposition), chuẩn bị bộ câu hỏi định hướng thảo luận/debate giữa các sub-group, soạn HTML5/JS cho giao diện người dùng (`user.html`), hỗ trợ viết unit test cho D14/D7A, rà soát đồng bộ slide–report–code và chuyển đổi định dạng `.docx` / `.pptx`. | Giúp tăng tốc độ hệ thống hóa tài liệu, dựng nhanh giao diện End-User gọn sạch và kiểm tra chéo các sai lệch số liệu giữa 94 slide Beamer, báo cáo 29 trang và mã nguồn Python. | Trực tiếp kiểm tra từng file giao diện trên trình duyệt, chạy `pytest` cho toàn bộ logic D14 & D7A, kiểm tra cấu trúc XML của `document.docx` và đối chiếu từng trang PDF bằng mắt thường. |
| **Claude (Anthropic)** | Hỗ trợ phản biện và tinh chỉnh cách diễn đạt *Human Language* cho các trang Problem Definition, Abstraction và 4-Pillar Linkage trong suốt quá trình phát triển đồ án và hoàn thiện hồ sơ báo cáo. | Loại bỏ văn phong nặng tính kỹ thuật/AI, bảo đảm slide và báo cáo trình bày mạch lạc theo đúng 4 trụ cột Computational Thinking và 6 chế độ suy luận. | Tự đọc soát, chỉnh sửa toàn bộ câu chữ và trực tiếp điều phối các buổi thảo luận nhóm để thống nhất quyết định cuối cùng. |

---

## 2. Nhật ký sử dụng AI chi tiết (Khởi tạo đồ án $\to$ Hoàn thiện sản phẩm)

### Entry 1 — Tuần 1–4 · Khởi tạo đồ án, Đặt bài toán & Phân công thảo luận nhóm

- **Thời gian** — 10/2026.
- **Công cụ** — Claude, Google Gemini.
- **Nội dung yêu cầu (prompt tóm tắt)** — Từ yêu cầu bài toán *Well-Defined Problem* và 4 trụ cột *Computational Thinking* của đồ án, phân tích các điểm mù thực tế của Google Maps khi trời mưa/triều cường tại TP.HCM, đề xuất khung phân rã 5 góc nhìn (Functional, Data-Driven, Temporal, Structural, Object-Oriented) và lập bộ câu hỏi mở để các sub-group thảo luận/debate chọn phương án thiết kế.
- **Phần AI hỗ trợ** — Gợi ý cấu trúc bảng so sánh phương án (Options compared), rà soát tính đầy đủ của Input/Output/Constraints và chuẩn hóa các tiêu chí dừng phân rã (*Single Responsibility, Understandable, Independent*).
- **Tự thực hiện & kiểm chứng** — Long tự xác định bài toán cốt lõi của SmartRoute tại quận Bình Thạnh, đề xuất phần lớn các Design Decisions và trực tiếp điều phối các buổi debate giữa các nhóm nhỏ để chốt kiến trúc 12 module trước khi giao cho từng thành viên triển khai.

### Entry 2 — Tuần 5–8 · Xây dựng Giao diện Web (HTML5/JS PWA) & Tích hợp End-to-End

- **Thời gian** — 11/2026 – đầu 12/2026.
- **Công cụ** — Google Gemini.
- **Nội dung yêu cầu (prompt tóm tắt)** — Thiết kế giao diện web End-User gọn nhẹ (`smartroute_demo.html` / `user.html`) hiển thị bản đồ Leaflet, form nhập điểm đi/đến, chọn phương tiện, tách chi tiết ETA, biểu đồ giờ khởi hành, tin báo sự cố và luồng dẫn đường GPS.
- **Phần AI hỗ trợ** — Sinh mã khung HTML/CSS/JavaScript cho các modal/panel, hỗ trợ xử lý các lỗi tích hợp liên nền tảng như checksum LF của file GraphML trên Windows và fallback NLP parse độ ngập `30cm`.
- **Tự thực hiện & kiểm chứng** — Long trực tiếp khởi tạo cấu trúc repo chuẩn môn học, kết hợp nhánh của các thành viên vào pipeline End-to-End, chạy thử trực tiếp trên trình duyệt tại `http://127.0.0.1:8000/` và kiểm tra tất cả luồng Happy Flow / Exceptional Flow.

### Entry 3 — Tuần 9–10 · Hoàn thiện Slide 4 Pillars & Báo cáo LaTeX (`main.tex`, `document.tex`)

- **Thời gian** — 01–08/12/2026.
- **Công cụ** — Claude, Google Gemini.
- **Nội dung yêu cầu (prompt tóm tắt)** — Tạo mẫu slide Decision chuẩn 6 bước (`sample_decision.tex`, `skill_decision.md`), viết mục 1 (*Problem Definition*), mục 3 (*Decomposition*), trang liên kết *4-Pillar Linkage*, và rà soát lỗi "án tại hồ sơ" / "xem phim" theo góp ý từ `RECORDING_32_LESSONS.md`.
- **Phần AI hỗ trợ** — Chuyển đổi thuật ngữ nội bộ sang ngôn ngữ phổ thông dễ hiểu, kiểm tra chính tả/layout Beamer và đối chiếu chéo số liệu benchmark giữa báo cáo và slide.
- **Tự thực hiện & kiểm chứng** — Biên dịch `pdflatex` nhiều lượt, đọc soát toàn bộ 94 trang `main.pdf` và 29 trang `document.pdf`, tự chỉnh lại bảng phân công đóng góp của nhóm trong Mục 5.4 cho khớp lịch sử Git thực tế.

### Entry 4 — Tuần 11 · Cài đặt Core D14 (Credit Score), D7A (5-Step $\Phi_{\text{water}}$ LUT) & Đóng gói `.docx`/`.pptx`

- **Thời gian** — 08–12/12/2026.
- **Công cụ** — Google Gemini / Antigravity.
- **Nội dung yêu cầu (prompt tóm tắt)** — Triển khai mô hình đánh giá uy tín người dùng kiểu Credit Score (`UserTrustStore` trong `filter.py`) và bảng tra cứu tĩnh 5 bậc 20% cho $\Phi_{\text{water}}$ (`costs.py`, `safety_buffer.py`) kèm unit test; đồng bộ slide/report với mã nguồn (`proximity.py`, `delta_overlay.py`); chuyển `document.tex` sang `document.docx` (giữ công thức toán Word & bảng) và xuất `main.pdf` sang `main.pptx`.
- **Phần AI hỗ trợ** — Viết bộ kiểm thử `tests/test_suite/test_claimfinal_d5_d13.py`, tiền xử lý bảng `tabularx`/khối `align*` cho Pandoc, và xuất slide PNG 350 DPI sang PowerPoint.
- **Tự thực hiện & kiểm chứng** — Chạy `pytest` đạt **24 passed** trên `tests/crowd_consensus/` và `test_claimfinal_d5_d13.py`; kiểm tra trực tiếp file `document.docx` (đủ 10 bảng, 917 công thức `<m:oMath>`, sạch ký tự `&=` thừa) và `main.pptx` (94 slide `2205×1241 px`) trong `docs/presentation/Perfect/submit/`.
