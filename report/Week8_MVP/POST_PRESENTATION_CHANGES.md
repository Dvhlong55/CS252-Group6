# BÁO CÁO CẬP NHẬT SAU BUỔI PRE-PRESENTATION (POST-PRESENTATION)
## DỰ ÁN SMARTROUTE — NHÓM 06 (CS252 — WEEK 08)

> **Thời gian demo:** 13:30 – 15:30 Thứ Bảy, 21/11/2026 — Phòng I61  
> **Nhánh mã nguồn mới nhất:** `demo_fix` (đã kiểm thử và đồng bộ sau buổi demo)

---

## 1. TỔNG HỢP GÓP Ý CỦA THẦY / TA TRONG BUỔI DEMO & Q&A

Dưới đây là 7 góp ý trọng tâm được chắt lọc từ buổi trao đổi trực tiếp với thầy tại phòng I61:

1. **An toàn khi báo cáo sự cố lúc đang lái xe:**
   - Người dùng đang chạy xe ngoài đường không thể vừa lái vừa bấm điện thoại (vi phạm luật giao thông, nguy hiểm).
   - Cần ưu tiên cơ chế **rảnh tay (giọng nói / thao tác tối giản khi dừng đèn đỏ)** hoặc cử chỉ nhanh (VD: gõ mặt lưng trên iOS/Android).
2. **Xử lý dòng xe mới chưa có trong danh mục (`Tesla`, xe mới ra mắt...):**
   - Người dùng bình thường không thể tự cầm thước đi đo gầm xe.
   - Khi gặp xe chưa có trong database, hệ thống chỉ cần cho người dùng **nhập tên xe + chọn phân khúc/loại xe** (Tay ga, Xe số, Sedan, SUV...) để ước lượng ngưỡng an toàn mặc định, đồng thời ghi nhận lại để nhóm bổ sung dữ liệu chuẩn về sau.
3. **Tìm kiếm địa điểm tự do (Free-text Geocoding) thay vì chỉ chọn dropdown cố định:**
   - Hiện tại điểm đi/đến mới chỉ chọn từ danh sách cố định. Cần hỗ trợ gõ địa chỉ bất kỳ và xử lý chính xác các tuyến đường dài (VD: đường Phạm Thế Hiển rất dài, cần biết chính xác đoạn nào).
4. **Kết nối dữ liệu thủy văn thực tế (Trạm thủy văn + DEM NASA + Mưa) & Chọn Ngày/Giờ:**
   - Dữ liệu trạm thủy văn công bố mực nước sông (VD: 1,7 m) nhưng không phải độ sâu ngập trên mặt đường; cần kết hợp cao độ nền **DEM (NASA)** và lượng mưa để tính độ sâu ngập thực tế trên từng đoạn đường.
   - Bộ chọn thời gian hiện mới có **Giờ (`17:30`)**, cần bổ sung thêm **Ngày/Tháng** để dự báo ngập theo lịch triều cường từng ngày.
5. **Hiển thị danh sách / bản đồ toàn bộ các điểm ngập tại TP.HCM:**
   - Người dùng (không có nhu cầu tìm đường ngay) vẫn muốn xem tổng quan các điểm đang ngập trên bản đồ hoặc dạng danh sách thay vì chỉ thấy điểm ngập trên lộ trình đang chọn.
6. **Cảnh báo âm thanh khi đến gần điểm ngập & Demo thực tế:**
   - Cần phát cảnh báo chủ động cho người lái khi sắp đi vào vùng ngập (thay vì phải nhìn màn hình).
7. **Đánh giá lại tính năng Ổ gà (Pothole):**
   - Việc phát hiện ổ gà qua cảm biến rung điện thoại dễ bị nhiễu (đường gồ ghề hoặc xe rung bình thường cũng kích hoạt), cần cân nhắc lọc ngưỡng rung đủ mạnh hoặc thu gọn phạm vi trong bản Final để tập trung vào bài toán cốt lõi là **ngập lụt**.

---

## 2. CÁC NÂNG CẤP & CẬP NHẬT ĐÃ THỰC HIỆN NGAY SAU BUỔI DEMO (NHÁNH `demo_fix`)

Ngay sau buổi demo & Q&A tại phòng I61, nhóm đã triển khai trực tiếp các nâng cấp theo đúng góp ý của thầy lên nhánh `demo_fix`:

| Hạng mục góp ý của thầy | Giải pháp & Nâng cấp đã thực hiện sau buổi demo (`demo_fix`) |
| :--- | :--- |
| **1. Bổ sung chọn Ngày/Tháng + Nối dữ liệu Trạm thủy văn Phú An, Cao độ DEM NASA/FABDEM & Mưa** *(Góp ý #4)* | • Bổ sung bộ chọn **Ngày (`#departureDateInput`) + Giờ (`#departureTimeInput`)** để dự báo ngập cho ngày mai hoặc bất kỳ khung giờ nào trong tương lai.<br>• Kết nối trực tiếp hàm `calculate_h_water` (`src/flood_predictor/water_depth.py`) vào `server.py` (`/api/hydrology` & `/api/route`) và giao diện: quy đổi mực nước sông tại **Trạm Phú An ($H_{\text{tide}}$)** trừ **Cao độ mặt đường DEM NASA/FABDEM V1-2 ($z_{\text{road}}$, hệ quy chiếu Hòn Dấu $\Delta = -0.89\,\text{m}$)** cộng **Lượng mưa tích lũy ($R_{\text{mm}}$)** thành độ sâu ngập thực tế trên mặt đường ($H_{\text{water}}$ tính bằng $\text{cm}$).<br>• Hiển thị thanh **Telemetry Thủy văn thời gian thực** (`🌊 Phú An: 1.72m (BĐ III) • 🌧️ 35mm • 🛰️ DEM: 5 điểm ngập`) ngay dưới ô chọn ngày giờ. |
| **2. Xem danh sách & bản đồ toàn bộ các điểm ngập tại TP.HCM / Bình Thạnh** *(Góp ý #5)* | • Bổ sung nút **`🌊 5`** trên thanh tiêu đề và Modal **Bản đồ & Danh sách Điểm ngập (`#floodOverviewModal`)** cho phép người dùng không cần tìm đường vẫn xem được toàn bộ 5 vùng trũng thủy văn thực tế (Ung Văn Khiêm, Nguyễn Hữu Cảnh, Ngô Tất Tố – Rạch Văn Thánh, Rạch Xuyên Tâm – Bùi Đình Túy, Nguyễn Xí – Rạch Lăng) cùng các điểm ngập do cộng đồng báo.<br>• Bấm vào từng điểm ngập sẽ bay tới vị trí đó trên bản đồ và hiển thị công thức quy đổi `Trạm Phú An - Cao độ DEM + Mưa = Độ sâu ngập (cm)`. |
| **3. Gõ tìm kiếm địa điểm tự do & Chia đoạn cho các tuyến đường dài (`Đoạn đầu / Đoạn giữa / Đoạn cuối`)** *(Góp ý #3)* | • Bổ sung ô tìm kiếm trực tiếp **`🔍 Gõ tìm đường / đoạn đường`** (`#streetSearchInput`) cùng **75 phân đoạn đường thực tế** (`Đoạn đầu`, `Đoạn giữa`, `Đoạn cuối`) trích xuất từ đồ thị OSM Bình Thạnh cho 25 trục đường dài (Bình Quới, Điện Biên Phủ, Xô Viết Nghệ Tĩnh, Ung Văn Khiêm, Nguyễn Hữu Cảnh, Phạm Văn Đồng, Nơ Trang Long, Phan Văn Trị, Lê Quang Định...), cho phép chọn nhanh `[Đi từ A]` hoặc `[Đến B]`. |
| **4. Cảnh báo âm thanh TTS chủ động khi xe tiến gần vùng ngập & Tinh gọn loại sự cố (bỏ Ổ gà)** *(Góp ý #6, #7)* | • Khi mô phỏng dẫn đường (`startDriveSimulation`), hệ thống giám sát toàn bộ các vùng ngập thủy văn và tin báo cộng đồng, tự động kích hoạt **giọng nói tiếng Việt (Web Speech API TTS) + Rung thiết bị + Banner cảnh báo** khi xe tiến vào bán kính tiếp cận vùng ngập.<br>• Loại bỏ chip `Ổ gà` khỏi bảng báo cáo sự cố để tránh nhiễu cảm biến rung và tập trung vào bài toán cốt lõi là **Ngập nước, Lô cốt, Kẹt xe**. |
| **5. Sửa lỗi kỹ thuật & Kiểm thử toàn diện** | • Sửa xung đột fallback `ROUTING_UNAVAILABLE` sang `runClientAStar` trên đồ thị 9.654 nút / 21.928 cạnh; đồng bộ bán kính né ngập `85m` và khóa dẫn đường khi ngập ngay điểm đi/đến vượt gầm xe.<br>• Chuẩn hóa kiểm tra SHA-256 `CRLF`/`LF` trên Windows trong `graph_builder.py` & `.gitattributes`. **Kết quả test:** `144/144` tuyến A\* PASS, `39/39` routing tests PASS, `3/3` end-to-end verified flood routing PASS, `686+` unit tests PASS. |

---

## 3. KẾ HOẠCH HOÀN THIỆN CHO FINAL PRESENTATION (WEEK 10)

Các hạng mục lớn cần thời gian thu thập dữ liệu và tích hợp sâu sẽ được hoàn thiện trong giai đoạn Week 08 → Week 10:

1. **Tích hợp bộ chọn Ngày/Tháng + Dữ liệu thủy văn thực (Góp ý #4):**
   - Kết nối trực tiếp module `flood_predictor` (DEM NASA + triều cường trạm Phú An + dữ liệu mưa) với `server.py` và bổ sung bộ chọn **Ngày + Giờ** trên giao diện.
2. **Tìm kiếm địa điểm tự do & Geocoding chính xác theo đoạn đường (Góp ý #3):**
   - Tích hợp ô tìm kiếm địa chỉ tự do (Nominatim / OSM geocoder cục bộ) và xử lý chia đoạn đối với các tuyến đường dài như Phạm Thế Hiển, Ung Văn Khiêm.
3. **Chế độ xem toàn cảnh điểm ngập TP.HCM (Góp ý #5):**
   - Bổ sung lớp hiển thị toàn bộ các điểm ngập đang hoạt động trên bản đồ kèm danh sách lọc nhanh theo quận/tuyến đường.
4. **Cảnh báo âm thanh TTS chủ động & Tinh gọn tính năng ổ gà (Góp ý #6, #7):**
   - Kích hoạt cảnh báo giọng nói tự động khi xe mô phỏng/GPS tiến vào bán kính `100m` trước điểm ngập; đánh giá lại hoặc đặt ngưỡng rung cao cho tính năng ổ gà để tránh báo giả.
