# BẢNG ĐÚC KẾT KINH NGHIỆM XƯƠNG MÁU TỪ RECORDING 32
*(Dành riêng cho Nhóm 06 — Chuẩn bị bảo vệ lại đồ án CS252)*

---

## PHẦN 1: 3 NGUYÊN TẮC "SỐNG CÒN" CỦA THẦY KHI CHẤM BÀI

### 1. Nguyên tắc "Án tại hồ sơ" (Slide-Driven Grading)
* **Thầy nói:** Thầy chỉ chấm trên Slide, không mở file Report dày cộm ra đọc hộ; lúc chấm Final, thầy bỏ **1 tiếng ngồi soi từng slide một**. Bất kỳ chỗ nào thầy đọc không hiểu là **bị trừ điểm ngay lập tức**.
* **Kinh nghiệm rút ra:** Mỗi slide phải là một thực thể độc lập, tự giải thích được nội dung của chính nó. **Tuyệt đối không để xảy ra tình trạng "như coi phim"** (ký hiệu xuất hiện ở slide này nhưng bắt người xem phải chờ 2–3 slide sau mới thấy định nghĩa).

### 2. Lời cảnh báo đanh thép: "RÁC CỦA AI" (AI Hallucination Penalty)
* **Thầy nói:** Bất cứ thuật ngữ đao to búa lớn nào đưa lên slide mà khi hỏi đến: sinh viên không hiểu, bạn cùng nhóm không hiểu, ông thầy không hiểu $\implies$ **Thầy coi là "Rác của AI", cho 0 điểm và phạt cực nặng**!
* **Kinh nghiệm rút ra:**
  * Cắt bỏ toàn bộ những từ ngữ "lạ", những thuật ngữ gượng ép từ AI (như *"Copy-on-Delta"*, *"dấu cộng $O(1)$"*).
  * Thay vào đó, dùng từ ngữ chuyên môn cốt lõi của môn học (ví dụ: *"Bảng băm trên bộ nhớ đệm (In-memory Hash Table)"*, *"Độ phức tạp truy vấn $O(1)$"*).
  * **Quy tắc nhóm:** Mọi thành viên phải hiểu 100% từng chữ trên slide. Không bao giờ được biện hộ: *"Phần này do bạn khác làm nên em không rõ"*.

### 3. Đơn vị tính & Kiểu dữ liệu phải chuẩn chỉ từng mi-li-mét
* **Thầy nói:** Không được ghi chung chung kiểu `"float"`, `"int"`. Giá trị đó là gì, kiểu dữ liệu gì và **đơn vị tính là gì** (giây hay phút, mét hay cm) phải ghi tường minh.

---

## PHẦN 2: KINH NGHIỆM SỬA LỖI CỤ THỂ CHO TỪNG PHẦN TRÊN SLIDE

### 1. Slide Problem Definition & Sample Output
* **Lỗi cũ bị bắt:** Đưa các thông số kỹ thuật viết tắt khó hiểu như *"0% risk, HC,..."* vào Sample Output khiến người bình thường đọc không thể hiểu.
* **Kinh nghiệm sửa:**
  * Sample Output bắt buộc phải viết bằng **Human Language** (ngôn ngữ tự nhiên mà người dùng nhìn thấy trên màn hình).
  * Phải thể hiện trực quan:
    * **Primary Route:** Tuyến đường đi qua các phố nào, tổng thời gian ETA, bảng bóc tách thời gian (chạy bao nhiêu phút, chờ đèn bao nhiêu phút, dự phòng ngập bao nhiêu phút).
    * **Alternative Route:** Chỉ rõ lộ trình dự phòng đi qua những đường nào.
    * **Điều kiện kích hoạt:** Ghi rõ điều kiện kích hoạt đường dự phòng (ví dụ: *Kích hoạt khi tuyến chính có điểm ngập $\ge H_{\text{safe}}$*).

### 2. Slide Formal Specification (Abstraction Data Types)
* **Lỗi cũ bị bắt:** Ghi bảng biến số hời hợt (*"Tên đường và float"*), thiếu đơn vị tính, bắt người đọc phải tự suy đoán.
* **Kinh nghiệm sửa:** Lập bảng chuẩn 4 cột rõ ràng:
  * **Tên trường:** `ETA_total`, `Flood_Depth`, `H_safe`...
  * **Bản chất ý nghĩa:** Tổng thời gian di chuyển thực tế, độ sâu ngập nước, độ cao gầm xe an toàn...
  * **Kiểu dữ liệu:** `Float`, `Integer`, `String`...
  * **Đơn vị chuẩn:** Ghi rõ cả đơn vị tính toán và đơn vị hiển thị (ví dụ: *Lưu trữ: giây (seconds) — Hiển thị UI: phút (minutes); Độ sâu: mét (m)*).

### 3. Slide Target KPIs & Metrics
* **Lỗi cũ bị bắt:** Đưa số liệu mâu thuẫn, mập mờ kiểu `< 1 ms / 0.5s` và không giải trình được cơ sở đo (so với cái gì, Ground Truth ở đâu).
* **Kinh nghiệm sửa:**
  * **Không dùng dấu xuyệt mập mờ:** Tách bạch rõ ràng giữa độ trễ cập nhật bảng ngập ($\le 1\text{ ms}$) và độ trễ tìm đường của thuật toán $A^*$ ($\le 500\text{ ms}$).
  * **Nêu rõ Ground Truth:** Chỉ rõ sai số ETA tính bằng cách đối sánh giữa thời gian ước tính của thuật toán so với hành trình xe chạy thực tế trên tuyến đường thử nghiệm (Ground-truth telemetry).

### 4. Slide Decomposition & Các Module (M6 Hash Table, M8 $k=2$)
* **Lỗi cũ bị bắt:** Thầy không hiểu M6 Hash Table dùng để làm gì, tại sao lại cần Hash Table; M8 ghi $k=2$ nhưng không ai hiểu con số 2 là gì.
* **Kinh nghiệm sửa:**
  * **Giải thích M6 (Delta Overlay Hash Table):**
    * *Tại sao cần:* Tránh việc phải tốn thời gian rebuild lại toàn bộ đồ thị giao thông $G=(V, E)$ mỗi khi có điểm ngập mới xuất hiện.
    * *Cơ chế:* Sử dụng một Bảng băm (Hash Table) lưu tạm thời các đoạn đường bị ngập theo cặp `(Edge_ID: Depth)`.
    * *So sánh:* Nếu không có M6 $\implies$ hệ thống bị đơ $15\text{--}30\text{ s}$ để dựng lại đồ thị; Có M6 $\implies$ thuật toán tra cứu độ sâu tức thời với độ phức tạp $O(1)$, thời gian cập nhật $< 1\text{ ms}$.
  * **Giải thích M8 ($k=2$):**
    * Ghi rõ: Tham số $k=2$ là **chặn trên số lượng lộ trình thay thế (Alternative Routes)** sinh ra từ thuật toán $K$-Shortest Paths để tránh làm rối mắt người dùng.

### 5. Slide Pattern Recognition (Giải thích quy nạp thực tế)
* **Lỗi cũ bị bắt:** Dùng cụm từ tiếng Anh *"2-3H inland phase"* mà không giải thích bản chất thực tế, nói tiếng Việt không ai hiểu.
* **Kinh nghiệm sửa:**
  * Phát biểu rõ ràng: *"Quy luật trễ pha triều cường 2–3 tiếng: Đỉnh triều đo tại trạm hải văn ven biển (Nhà Bè, Vũng Tàu) phải mất từ 2 đến 3 tiếng sau mới truyền sâu vào hệ thống kênh rạch nội đô (kênh Nhiêu Lộc, kênh Tẻ) để gây ngập các tuyến đường trũng như Trần Xuân Soạn hay Ung Văn Khiêm."*
  * Chỉ rõ ứng dụng vào giải pháp: Quy luật này giúp hệ thống dự báo trước nguy cơ ngập cho các chuyến đi khởi hành sau đó 2 tiếng.

### 6. Slide Toán học & Hàm cản nước ($\Phi_{\text{water}}$)
* **Lỗi cũ bị bắt:** Công thức $\Phi_{\text{water}}$ có 3 miền giá trị nhưng không giải thích cụ thể từng miền giá trị, bị thầy nghi ngờ là công thức ảo.
* **Kinh nghiệm sửa:** Vẽ hoặc ghi rõ ràng 3 nhánh giá trị:
  1. **Miền an toàn ($H_{\text{water}} < 5\text{ cm}$):** Nước không đáng kể, hệ số cản $= 1$ (xe chạy với vận tốc bình thường).
  2. **Miền cản trở ($5\text{ cm} \le H_{\text{water}} < H_{\text{safe}}$):** Nước gây lực cản làm xe đi chậm lại, vận tốc giảm theo tỷ lệ của độ sâu nước.
  3. **Miền cấm tuyệt đối ($H_{\text{water}} \ge H_{\text{safe}}$):** Nước ngập qua cổ pô/gầm xe, gán trọng số chi phí $W = +\infty$ để loại bỏ hoàn toàn đoạn đường này.

---

## PHẦN 3: KỊCH BẢN PHÒNG THỦ VẤN ĐÁP KHI LÊN BẢO VỆ LẠI

1. **Khi thầy hỏi về một thuật ngữ kỹ thuật trên slide:**
   * Không đọc lại chữ trên slide.
   * Giải thích ngay bằng bản chất thực tế: *Nó là cái gì $\rightarrow$ Nó giải quyết vấn đề gì $\rightarrow$ Nếu không có nó thì hệ thống bị lỗi gì.*
2. **Nếu thầy hỏi: "Cái này là AI sinh ra đúng không?":**
   * Tự tin trả lời: *"Dạ thưa thầy, toàn bộ mô hình toán và logic này là do nhóm tự phân tích và thiết kế. Nhóm chỉ dùng AI để hỗ trợ kiểm tra ngữ pháp tiếng Anh và format văn bản. Nhóm xin phép giải thích chi tiết bản chất công thức này..."* (và giải thích trôi chảy 3 miền giá trị hoặc cơ chế bảng băm như ở trên).
3. **Thái độ khi bị bắt bẻ:**
   * Luôn mang theo giấy bút ghi nhận ngay lập tức: *"Dạ nhóm em đã hiểu ý thầy và đã cập nhật lại đơn vị tính/sample output trên slide này như sau..."*
