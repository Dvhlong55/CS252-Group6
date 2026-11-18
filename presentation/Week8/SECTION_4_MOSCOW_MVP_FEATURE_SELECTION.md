# Mục 4: MVP Feature Selection (Bảng Phân Bổ MoSCoW) & Lộ Trình Tuần 8 vs Tuần 10

> **Dự án:** SmartRoute — Hệ thống Định tuyến Né ngập & Cảnh báo Nguy hiểm (Quận Bình Thạnh, TP.HCM)  
> **Học phần:** CS252 — Computational Thinking | **Nhóm:** 06 (Lớp APCS)  
> **Người phụ trách:** Đỗ Viết Hoàng Long (MSSV: `25125024` — Team Leader)  
> **Tài liệu phục vụ:** Hồ sơ Pre-Presentation Tuần 08 (`Group06.zip`) & Demo Phòng I61

---

## 1. Phương Pháp Luận Phân Loại MoSCoW Cho MVP (Tuần 08)

Trong khuôn khổ môn học Computational Thinking (CS252), phiên bản **Minimum Viable Product (MVP)** trình diễn tại Phòng I61 (Tuần 08) cần tập trung tối đa vào **tính khả thi (Feasibility)**, **độ ổn định thực chiến (Demo Stability)** và chứng minh được **4 trụ cột Computational Thinking** trong bài toán giao thông thực tế tại Quận Bình Thạnh.

Thay vì cố gắng nhồi nhét tất cả các tính năng dự kiến vào một bản build chưa hoàn thiện, nhóm 06 áp dụng phương pháp luận **MoSCoW (Must-Have, Should-Have, Could-Have, Won't-Have)** để vạch rõ ranh giới giữa:
1. **MVP Tuần 08 (Sống còn cho Live Demo & Phòng I61):** Các module cốt lõi chứng minh trọn vẹn luồng dữ liệu End-to-End từ tin báo đến bản đồ né ngập.
2. **Bản phát hành Final Tuần 10 (Mở rộng quy mô & Hoàn thiện sản phẩm thương mại):** Các mô hình thủy văn phân giải cao, mở rộng toàn bộ TP.HCM và tích hợp sâu phần cứng IoT.

---

## 2. Bảng Phân Bổ Tính Năng Theo Khung MoSCoW

| Mã | Tính Năng Hệ Thống | Phân Loại MoSCoW | Kế Hoạch Triển Khai | Trạng Thái Tuần 08 | Cơ Sở & Lý Do Lựa Chọn (Rationale) |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **F1** | **Bóc tách tin báo tiếng Việt (LLM + Regex Dual-Mode)** | **Must-Have** | **Tuần 08 (MVP)** | **Đã hoàn thành** (1.5 ms offline) | Tin báo từ người đi đường là dữ liệu đầu vào sống còn; bắt buộc có cơ chế Fallback Regex offline để app không bao giờ bị treo khi phòng I61 mất kết nối mạng. |
| **F2** | **Bộ lọc đồng thuận không-thời gian P7** | **Must-Have** | **Tuần 08 (MVP)** | **Đã hoàn thành** (Quorum $K \ge 2$) | Loại bỏ tin báo giả, tin rác mạng xã hội theo bán kính $\le 50\,\text{m}$ và cửa sổ $\le 300\,\text{s}$; đảm bảo tính toàn vẹn dữ liệu cho đồ thị. |
| **F3** | **Lớp phủ bộ nhớ tạm thời In-Memory Delta Overlay** | **Must-Have** | **Tuần 08 (MVP)** | **Đã hoàn thành** ($\mathcal{O}(1)$ lookup) | Tránh việc tải lại và rebuild đồ thị tĩnh 22.000 cạnh của Bình Thạnh ($15\text{–}30\,\text{s}$), cho phép cập nhật điểm ngập tức thời trong $\le 5\,\mu\text{s}$. |
| **F4** | **Tra cứu gầm xe 138 mẫu & Lọc an toàn $H_{\text{safe}}$** | **Must-Have** | **Tuần 08 (MVP)** | **Đã hoàn thành** (138 dòng xe) | Cá nhân hóa an toàn: xe Honda Vision ($20\,\text{cm}$) phải tự động né ngập, trong khi SUV Fortuner ($50\,\text{cm}$) được phép lưu thông tối ưu. |
| **F5** | **Tìm đường né ngập đa tầng (A* + 3-Layer Fallback)** | **Must-Have** | **Tuần 08 (MVP)** | **Đã hoàn thành** (160/160 cặp tuyến) | Thuật toán A* động tính trọng số $W(e,t)$; chuỗi dự phòng OSRM Matrix đảm bảo không bao giờ vẽ đường chim bay hoặc đâm xuyên nhà. |
| **F6** | **Mô hình trễ đèn tín hiệu Webster tại giao lộ** | **Should-Have** | **Tuần 08 (MVP)** | **Đã hoàn thành** (Hàng Xanh, D2) | Đưa độ trễ chờ đèn đỏ ($+27.1\,\text{s}$) vào hàm chi phí ETA để thời gian dự kiến khớp với thực tế giờ cao điểm tại Bình Thạnh. |
| **F7** | **Giao diện Web tối giản & Bong bóng Apple Maps** | **Should-Have** | **Tuần 08 (MVP)** | **Đã hoàn thành** (Single button) | Tinh gọn tối đa giao diện: 1 nút bấm "Bắt đầu", bảng so sánh lộ trình trực quan cắm thẳng vào tâm đường, loại bỏ thuật ngữ kỹ thuật thừa. |
| **F8** | **Mô phỏng xe chạy & Cảnh báo âm thanh Web Speech TTS** | **Should-Have** | **Tuần 08 (MVP)** | **Đã hoàn thành** (Audio + Rung) | Tăng tính thuyết phục khi live demo: xe lăn bánh dọc lộ trình và tự động phát giọng nói cảnh báo khi tiếp cận ổ gà trong bán kính $30\,\text{m}$. |
| **F9** | **Cập nhật thủy văn vi mô theo trạm đo triều Phú An** | **Could-Have** | **Tuần 10 (Final)** | *Chuyển Tuần 10* | Đòi hỏi đồng bộ API thủy văn liên tục; Tuần 08 sử dụng kịch bản đỉnh triều 17:30 ($32\,\text{cm}$) đã được kiểm chứng để đảm bảo độ ổn định live demo. |
| **F10** | **Bổ sung thẻ loại mặt đường OSM `surface=asphalt`** | **Could-Have** | **Tuần 10 (Final)** | *Chuyển Tuần 10* | Đồ thị OpenStreetMap hiện tại thiếu tag `surface` trên $100\%$ các cạnh; việc khảo sát thực địa và enrich dữ liệu toàn diện sẽ thực hiện ở Tuần 10. |
| **F11** | **Mở rộng phạm vi ra toàn bộ 24 quận huyện TP.HCM** | **Won't-Have** | **Tuần 10+ (V1.0)** | *Không làm Tuần 8* | Pilot tập trung sâu vào "điểm nóng" ngập lụt Quận Bình Thạnh; mở rộng toàn thành phố đòi hỏi hạ tầng máy chủ đồ thị phân tán lớn hơn. |
| **F12** | **Tích hợp cảm biến phần cứng IoT gắn trên xe máy** | **Won't-Have** | **Nghiên cứu sau** | *Ngoài phạm vi môn học* | Vượt ngoài phạm vi đề tài môn học CS252 (tập trung vào thuật toán và Computational Thinking trên nền dữ liệu số). |

---

## 3. Rationale Chi Tiết Cho Quyết Định Đóng Gói MVP Tuần 08

### 3.1. Tại sao F1, F2, F3, F4, F5 bắt buộc là Must-Have trong Tuần 08?
1. **Khép kín luồng giá trị cốt lõi (Core Value Loop):** Người dùng nhập câu nói tự nhiên $\to$ Hệ thống hiểu $\to$ Xác thực độ tin cậy $\to$ Đối chiếu gầm xe $\to$ Tìm đường an toàn $\to$ Xuất bản đồ. Nếu thiếu bất kỳ mắt xích nào trong 5 tính năng này, sản phẩm không thể gọi là "Viable" (khả dụng).
2. **Khắc phục hoàn toàn rủi ro Live Demo tại Phòng I61:**
   - **Rủi ro mạng:** Nhờ Dual-Mode (F1) và 3-Layer Fallback Chain (F5), app vẫn chạy mượt mà ngay cả khi ngắt toàn bộ Internet.
   - **Rủi ro giật lag:** Nhờ In-Memory Delta Overlay (F3), độ trễ phản hồi luôn duy trì dưới $5\,\text{ms}$, không bắt người chấm phải chờ xoay vòng tải đồ thị.

### 3.2. Tại sao F9 và F10 được dời sang Tuần 10?
1. **Tránh nhiễu số đo trong buổi chấm điểm:** Mô hình triều động thời gian thực (F9) nếu gặp biến động ngoài ý muốn tại thời điểm 13:30 thứ Bảy có thể làm lệch kịch bản ngập $32\,\text{cm}$ tại D2/Ung Văn Khiêm. Cố định snapshot $17:30$ đảm bảo mọi người trong phòng demo đều quan sát thấy hành vi chuyển hướng rõ ràng.
2. **Khối lượng công việc làm sạch dữ liệu OSM (F10):** Đồ thị Bình Thạnh có 21.928 cạnh nhưng $0$ cạnh có sẵn tag `surface`. Việc gán nhãn thủ công hoặc crawl lại toàn bộ bản đồ cần 1–2 tuần xử lý sau Tuần 8.

---

## 4. Kế Hoạch Bàn Giao & Triển Khai Tuần 08 $\to$ Tuần 10

```
[Tuần 08: MVP Live Demo (Phòng I61)]
  ├── Code: Pipeline src/main.py + Web Demo smartroute_demo.html + server.py
  ├── Data: Graph Bình Thạnh (21.928 cạnh) + 160 cặp tuyến chuẩn OSRM
  └── Docs: Hồ sơ Pre-Presentation (Group06.zip) + Kịch bản live app
           │
           ▼
[Sau Thứ Bảy 21/11: Thu thập Feedback & Đánh giá của Thầy/TA]
           │
           ▼
[Tuần 09 – 10: Final Product Polish]
  ├── Enrich dữ liệu mặt đường OSM (F10: surface tags)
  ├── Kết nối API triều cường tự động GSMaP / Phú An (F9)
  └── Đóng gói báo cáo tổng kết toàn khóa môn học CS252
```
