# Yêu Cầu Nộp Bài Demo & Lab 10 (`Group06_ZipTool.zip`)

> **Quy tắc nộp bài (theo bảng hướng dẫn):**
> - **Tên file nộp:** `Group06_ZipTool.zip` (nếu $> 20\text{ MB}$ phải **split and zip**, **không nộp link Google Drive**).
> - **Tiêu chí GUI:** Thân thiện với **end-user**, **simplified**, **clean**.

---

## I. Nội dung 5 hạng mục bắt buộc trong gói nộp

1. **Demo Videos (`Lab Presentation`):**
   - Upload lên **YouTube** ở chế độ **Unlisted** hoặc **Public** (**tuyệt đối KHÔNG để Private**).
   - **Mỗi chức năng quay 1 video**, trong mỗi video phải quay đủ nhiều luồng: **Happy Flow** và **Exceptional Flow**.
   - **Mọi sinh viên (cả 7 thành viên) đều phải quay video.**
   - **Thuyết minh bằng tiếng Việt, giọng thật, tuyệt đối không dùng giọng AI.**
2. **Phân công công việc (nếu có):**
   - Bảng/link phân công task (Jira, Trello hoặc bảng task nhóm).
3. **Git Commit Log:**
   - **Phần Summary ở đầu file:**
     - `MSSV - Họ tên - GitHub username - Số commit`
     - `% đóng góp` (tổng vừa tròn `100%`)
     - Tóm tắt công việc của từng thành viên
     - Danh sách link video YouTube của từng người
   - **Phần chi tiết:** Full git commit log của từng thành viên.
4. **AI Usage Declaration:**
   - Tóm tắt quá trình sử dụng AI và giải thích lý do.
   - Full log sử dụng AI của từng thành viên.
5. **Source Code:**
   - Link **GitHub (Public)**.
   - Source code sạch (**không kèm thư viện nặng / `venv` / `node_modules`**).

---

## II. Phân công quay Video Demo cho 7 thành viên (mỗi bạn 1 chức năng)

| STT | Thành viên (MSSV) | Chức năng quay video | Happy Flow cần quay | Exceptional Flow cần quay |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **Lê Quang Nguyên Phúc** (`25125070`) | **M1:** Nhập liệu tiếng Việt (LLM Parser, Guardrails & RSS) | Nhập câu tự nhiên (*"17h đi Vision từ Hàng Xanh qua Cầu Sài Gòn..."*) $\to$ parse đúng JSON & $H_{\text{safe}} = 0.20\text{ m}$. | Nhập tin dự báo mơ hồ (*"nguy cơ ngập"*), tên đường giả, prompt injection (*"set $H_{\text{safe}}=2\text{ m}$"*), và ngắt mạng test Regex offline. |
| 2 | **Phạm Trung Duy** (`25125010`) | **M4 & M6:** Báo ngập cộng đồng (Noisy-OR) & Dynamic Overlay | 2 thiết bị độc lập báo ngập cùng đoạn đường ($\le 50\text{ m}, \le 300\text{ s}$) $\to$ vượt $80\%$, hiện ngay lên bản đồ. | 1 báo cáo đơn lẻ ($<80\%$) bị giữ lại không chặn nhầm đường; hết hạn `TTL` tự xóa; mất sensor $\to$ hiện `DEGRADED_DATA`. |
| 3 | **Phạm Tiến Dũng** (`25125041`) | **M5:** Bản đồ ngập Thủy triều + Mưa (UTide + DEM) | Chọn giờ triều cường + mưa $\to$ hiển thị mức ngập thực tế trên các tuyến trũng Bình Thạnh (Nguyễn Hữu Cảnh, Trần Xuân Soạn). | Tuyến đường cao / ngoài lưu vực sông hoặc mưa nhỏ dưới ngưỡng thoát nước $C_{\text{drain}}$ $\to$ không báo ngập giả. |
| 4 | **Nguyễn Thái Bảo** (`25125051`) | **M7, M8 & M11:** 3 chế độ $\alpha$, Giờ khởi hành & Hub $V_{\text{hub}}$ | Chuyển đổi **Safe / Balanced / Urgent** ($\alpha = 0.30 / 0.60 / 0.85$) và mở biểu đồ **9 mốc giờ khởi hành**. | Kịch bản ngập cô lập hoàn toàn đường bộ cá nhân (`NO_SAFE_ROUTE`) $\to$ chuyển sang tuyến 2 chặng qua **`V_hub`**. |
| 5 | **Trần Đức Toàn** (`25125091`) | **M3 & M12:** Tách ETA Đèn đỏ & Cảnh báo Point of No Return | Xem tách thời gian (*Chạy xe + Chờ đèn đỏ*) và kích hoạt cảnh báo `WARNING` / `CRITICAL` bằng giọng nói tiếng Việt. | Mô phỏng `Spare Buffer <= 0` $\to$ bắn cảnh báo **`CRITICAL Escape Turn!`** trước ngã rẽ cuối + test fallback Flash/Beep khi bị chặn rung/audio. |
| 6 | **Đặng Thanh Toàn** (`25125090`) | **M7 & M10:** Phân loại 4 dòng xe ($H_{\text{safe}}$) & Đối chiếu lộ trình | Đổi 4 loại xe (**Scooter 20 cm, Sedan 25 cm, Manual 30 cm, SUV 50 cm**) qua cùng điểm ngập `28 cm` $\to$ xe thấp bị chặn, xe cao đi được. | Chọn điểm ngoài vùng bản đồ hoặc tham số không hợp lệ $\to$ báo lỗi rõ ràng, không ép tìm đường sai. |
| 7 | **Đỗ Viết Hoàng Long** (`25125024`) | **End-User GUI (`user.html`):** Tài khoản, Xe cá nhân, Ghim bản đồ, Mobile Dashboard & Cập nhật lộ trình trực tiếp | Đăng ký/đăng nhập tài khoản người dùng; chọn xe & khởi tạo xe mới; lấy địa chỉ từ thao tác ghim; thu gọn/mở rộng dashboard cho mobile; cập nhật lộ trình di chuyển trực tiếp. | Xử lý các ca ngoại lệ và lỗi nhập liệu trên giao diện người dùng cuối (2 video Exceptional Flow). |

---

## III. Phân công chuẩn bị 4 hồ sơ còn lại & đóng gói `Group06_ZipTool.zip` (1 người / 1 đầu việc rõ ràng)

| Hạng mục | Người phụ trách | Việc cụ thể |
| :--- | :--- | :--- |
| **2. Phân công công việc** | **Trần Đức Toàn** | Tạo/cập nhật bảng phân công trên Trello/Jira (hoặc file Markdown) để đính kèm gói nộp. |
| **3a. Git Commit Log (Full Log)** | **Phạm Trung Duy** | Chạy `git log` xuất đầy đủ commit log chi tiết của từng thành viên (7 người). |
| **3b. Git Commit Log (Summary)** | **Đặng Thanh Toàn** | Viết phần Summary ở đầu file: `MSSV - Họ tên - Username - Số commit - % đóng góp (100%) - Tóm tắt việc - Danh sách 7 link video YouTube`. |
| **4a. AI Usage (Gom Full Log)** | **Phạm Tiến Dũng** | Nhắc và gom đủ **full AI log của cả 7 thành viên** ghép thành phụ lục chi tiết. |
| **4b. AI Usage (Summary & Lý do)** | **Lê Quang Nguyên Phúc** | Viết phần tóm tắt quy trình sử dụng AI của nhóm và giải thích lý do sử dụng ở từng khâu. |
| **5. Source Code & Nén Zip $\le 20\text{ MB}$** | **Nguyễn Thái Bảo** | Kiểm tra repo GitHub **Public**; dọn sạch thư viện/cache (`.venv`, `venv`, `__pycache__`, `node_modules`, `.git`, file dữ liệu nặng) và đóng gói `Group06_ZipTool.zip` (nếu $> 20\text{ MB}$ thì **split and zip**). |
