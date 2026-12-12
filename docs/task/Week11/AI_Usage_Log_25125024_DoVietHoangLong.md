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

## 2. Nhật ký sử dụng AI chi tiết

### Entry 1 — Soạn HTML5/JS cho giao diện người dùng (`user.html`)

- **Thời gian** — 11/2026 – 12/2026.
- **Công cụ** — Google Gemini / Antigravity.
- **Phần AI hỗ trợ** — Soạn mã khung HTML5/CSS/JavaScript cho giao diện người dùng cuối (`user.html`) gọn sạch.
- **Tự thực hiện & kiểm chứng** — Trực tiếp kiểm tra từng tính năng giao diện trên trình duyệt tại `http://127.0.0.1:8000/` và quay video kiểm thử các luồng Happy Flow / Exceptional Flow.

### Entry 2 — Hỗ trợ viết unit test cho D14/D7A

- **Thời gian** — 12/2026.
- **Công cụ** — Google Gemini / Antigravity.
- **Phần AI hỗ trợ** — Hỗ trợ viết bộ kiểm thử đơn vị (`tests/test_suite/test_claimfinal_d5_d13.py`) cho mô hình Credit Score (D14) và bảng tra cứu 5 bậc $\Phi_{\text{water}}$ (D7A).
- **Tự thực hiện & kiểm chứng** — Trực tiếp chạy `pytest` cục bộ, xác nhận toàn bộ logic D14 & D7A đều đạt yêu cầu.

### Entry 3 — Rà soát đồng bộ slide–report–code & chuyển đổi `.docx` / `.pptx`

- **Thời gian** — 12/2026.
- **Công cụ** — Google Gemini / Antigravity.
- **Phần AI hỗ trợ** — Kiểm tra chéo các sai lệch số liệu giữa 94 slide Beamer, báo cáo 29 trang và mã nguồn Python; hỗ trợ chuyển đổi `document.tex` sang `document.docx` và `main.pdf` sang `main.pptx`.
- **Tự thực hiện & kiểm chứng** — Tự đọc soát lại từng trang PDF, kiểm tra cấu trúc bảng và công thức toán trong `document.docx` cũng như độ nét của `main.pptx`.
