# Tờ Ghi Chú Thực Chiến Demo Phòng I61 — Nguyên Phúc (M4 & M6)

> **Thời gian xuất hiện chính:** Phút `02:00 – 10:00` (Live Demo) & `14:00 – 20:00` (Q&A)  
> **Vị trí đứng:** Bên cạnh **Hoàng Long** (người điều khiển màn hình chiếu) và **Trung Duy** (người giải thích bộ lọc P7)

---

## 1. 3 Câu Tin Báo Chuẩn Ghi Ra Giấy Để Gõ Trực Tiếp Lúc Demo

Gõ nguyên văn từng câu vào ô Textbox *"Nhập tin báo cộng đồng"* trên màn hình của Hoàng Long:

1. **Câu 1 — Báo ngập sâu (xe máy chết máy, quy đổi tiếng lóng):**
   ```text
   Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe
   ```
   - **Đầu ra kỳ vọng từ `parse_hazard_input()`:**
     - `street`: `"Nguyễn Gia Trí"`
     - `depth_cm`: `30` (quy đổi tự động từ `"gần nửa bánh xe"`)
     - `hazard_type`: `"FLOOD"`
     - `lat`, `lon`: `(10.8035, 106.7152)`
   - *Mẹo phối hợp P7:* Nếu bộ lọc của Duy yêu cầu $N \ge 2$ mới lên bản đồ, có thể gửi thêm 1 tin xác nhận thứ hai (ví dụ: `"Đường D2 đoạn Hutech ngập 30cm xe chết máy"`) để Duy chỉ cho hội đồng thấy xác suất đồng thuận bật lên $\ge 0.75$ (99%).

2. **Câu 2 — Báo ổ gà nguy hiểm (kích hoạt cảnh báo âm thanh của Đức Toàn):**
   ```text
   Ung Văn Khiêm có ổ gà to ở làn xe máy
   ```
   - **Đầu ra kỳ vọng từ `parse_hazard_input()`:**
     - `street`: `"Ung Văn Khiêm"`
     - `depth_cm`: `0`
     - `hazard_type`: `"POTHOLE"`
     - `lat`, `lon`: `(10.8062, 106.7165)`

3. **Câu 3 — Tin báo rác / thiếu địa chỉ (kiểm chứng cơ chế tự loại nhiễu):**
   ```text
   Trời mưa to quá
   ```
   - **Đầu ra kỳ vọng từ `parse_hazard_input()`:**
     - `street`: `None`, `depth_cm`: `0`, `hazard_type`: `"NONE"`, `lat`: `None`, `lon`: `None`, `is_valid`: `False`
     - Hệ thống tự động bỏ qua, không vẽ điểm ngập giả và không đẩy vào hàng đợi P7.

---

## 2. Kịch Bản Nhịp Phối Hợp Trên Sân Khấu (Phút 02 – 10)

1. **Phúc gõ Câu 1:** Đọc to cho khán phòng: *"Em sẽ nhập một câu tiếng Việt đời thường hoàn toàn không có con số cụ thể: 'Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe'."* $\to$ Bấm **Gửi tin** $\to$ Chỉ lên kết quả JSON bóc tách ra `"Nguyễn Gia Trí"`, `30 cm`, `(10.8035, 106.7152)`.
2. **Duy tiếp lời (P7):** Giải thích cơ chế lọc đồng thuận $r \le 50\,\text{m}$, $\Delta t \le 5\,\text{phút}$, $N \ge 2 \implies$ Điểm ngập chính thức ghim lên Delta Overlay & bản đồ.
3. **Long thao tác đổi xe:** Chọn **Xe tay ga Vision (`20 cm`)** $\to$ Tuyến xanh né điểm ngập `30 cm` qua Điện Biên Phủ. Đổi sang **SUV (`50 cm`)** $\to$ Cho phép đi thẳng.
4. **Phúc gõ Câu 2 & Câu 3:** Chứng minh AI bóc được ổ gà (`POTHOLE`) cho nút *Simulate Drive* phát loa, và khi gõ *"Trời mưa to quá"* thì AI tự loại tin rác trong dưới `0.2 giây`.

---

## 3. Trả Lời Nhanh Nếu Hội Đồng Hỏi Phản Biện (Q&A)

- **Nếu mạng Phòng I61 rớt hoặc API LLM chậm thì sao?**  
  $\to$ *"Hàm `parse_hazard_input` thiết kế theo kiến trúc Dual-Mode. Nếu gọi LLM (Gemini/OpenAI) quá timeout 2 giây hoặc không có mạng, module tự động chuyển sang bộ Regex + từ điển phương ngữ tiếng Việt offline (`_extract_rule_based`), tốc độ đo được dưới `5 ms` cho cả 3 câu (nhanh hơn ngưỡng `0.2s` của nhóm rất nhiều)."*
- **Làm sao cập nhật điểm ngập mới mà không làm đơ thuật toán $A^*$?**  
  $\to$ *"Nhờ bảng băm `InMemoryDeltaOverlay` (Module M6) truy xuất $O(1)$ theo cạnh `(u, v, key)`. Đồ thị OSMnx gốc giữ nguyên bất biến; khi tìm đường tại thời điểm $t_0$, router đọc snapshot đóng băng kết hợp công thức suy giảm mũ $H(t) = H_{\text{peak}} e^{-\lambda \Delta t}$ và khóa thủy văn Phú An."*
