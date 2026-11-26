# Kho Dữ Liệu Đối Chứng Thực Tế — Google Maps Ground Truth (Quận Bình Thạnh)

Thư mục này dùng để lưu trữ tập dữ liệu **Human Ground Truth** từ app Google Maps trên điện thoại của 7 thành viên, phục vụ kiểm chứng độ chính xác ETA (MAPE) và bắt điểm mù ngập lụt cho hệ thống **SmartRoute**.

---

## 1. Quy Định Thu Thập (Cập Nhật Mới Nhất)

- **Ngày thường (Khô ráo):** **3 ngày / 1 lần** (mỗi bạn làm 1 đợt gồm 3 khung giờ: Sáng `07:30–08:30`, Trưa `12:00–13:00`, Chiều `17:30–18:30`).
- **Ngày mưa / Triều cường (Dữ liệu vàng):** **10 lần / ngày mưa** (tranh thủ mở Google Maps ngay lúc mưa to hoặc triều cường dâng để bắt các tuyến đường ngập mà Google Maps vẫn chỉ xe máy đi vào).
- **Bằng chứng bắt buộc:** Mọi dòng dữ liệu **phải đính kèm ảnh chụp màn hình điện thoại** (hiển thị rõ tuyến đường, số phút ETA, màu kẹt xe và giờ trên góc điện thoại) lưu vào đúng thư mục tên mình trong `screenshots/<ten_thanh_vien>/`.

---

## 2. Cách Điền Dữ Liệu Vào `gmaps_trips.csv`

1. Mở file [gmaps_trips.csv](gmaps_trips.csv) (có thể mở bằng Excel, VS Code hoặc copy sang Google Sheets rồi xuất CSV).
2. Điền đầy đủ các cột:
   - `id`: Số thứ tự tăng dần.
   - `collector`: Tên thành viên thực hiện.
   - `date`: Ngày đo (`YYYY-MM-DD`).
   - `time_slot`: Khung giờ (`Sáng (07:45)`, `Trưa (12:15)`, `Chiều (17:45)`...).
   - `weather`: `Khô ráo` / `Mưa vừa` / `Mưa lớn` / `Triều cường`.
   - `origin` / `destination`: Điểm xuất phát và điểm đến.
   - `gmaps_eta_min`: Thời gian Google Maps báo (tính bằng **phút**, chọn chế độ **Xe máy** hoặc **Ô tô** ghi rõ nếu cần).
   - `distance_km`: Quãng đường (km).
   - `traffic_color`: `Xanh` / `Cam` / `Đỏ`.
   - `passes_flood_point`: `Có` hoặc `Không` (tuyến Google Maps chỉ có đi qua điểm ngập không?).
   - `flood_note`: Ghi chú thêm (ví dụ: *Ngập nửa bánh xe nhưng Google vẫn báo xanh*).
   - `screenshot_file`: Đường dẫn ảnh chụp màn hình tương ứng (ví dụ: `screenshots/hoang_long/01_hangxanh.png`).

---

## 3. Phân Công 7 Trục Đường (Do Hoàng Long Điều Phối)

| Thư mục ảnh | Thành viên | Trục đường phụ trách (Quận Bình Thạnh) |
| :--- | :--- | :--- |
| `screenshots/hoang_long/` | Đỗ Viết Hoàng Long | Điện Biên Phủ – Ngã tư Hàng Xanh – Cầu Sài Gòn |
| `screenshots/thai_bao/` | Nguyễn Thái Bảo | Xô Viết Nghệ Tĩnh – Ung Văn Khiêm |
| `screenshots/nguyen_phuc/` | Lê Quang Nguyên Phúc | Nguyễn Gia Trí (D2) – D5 – Khu vực HUTECH / Ngoại Thương |
| `screenshots/trung_duy/` | Phạm Trung Duy | Đinh Bộ Lĩnh – Bạch Đằng – Phan Chu Trinh |
| `screenshots/tien_dung/` | Phạm Tiến Dũng | Quốc lộ 13 – Bến xe Miền Đông – Cầu Bình Triệu |
| `screenshots/duc_toan/` | Trần Đức Toàn | Bán đảo Thanh Đa – Bình Quới |
| `screenshots/thanh_toan/` | Đặng Thanh Toàn | Phan Đăng Lưu – Nơ Trang Long – Chợ Bà Chiểu |
