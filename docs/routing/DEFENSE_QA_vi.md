# Ghi chú bảo vệ M2/M8 — Nguyễn Thái Bảo

Tài liệu để tự học và diễn tập. Bảo cần đọc, chạy và giải thích mã trước khi xác
nhận phần khai báo AI; kiểm thử tự động không thay thế việc hiểu bài.

### 1. Bài toán của em là gì?

M2 biến dữ liệu đường OSM thành đồ thị có hướng, đa cạnh và lưu sẵn để chạy offline.
M8 tìm đường tối ưu theo mô hình chi phí đã chọn, loại cạnh bị cấm và kiểm tra lại
độc lập. Đầu vào gồm A, B, thời điểm xuất phát và loại xe; đầu ra có đường đi,
thời gian từng thành phần, độ sâu, phương án khác và trạng thái.

### 2. Vì sao A* vẫn tối ưu?

Với snapshot, trọng số không âm và không đổi trong một truy vấn. Heuristic là
khoảng cách đường chim bay chia tốc độ tối đa của đồ thị. Chiều dài cạnh không
nhỏ hơn khoảng cách thẳng, còn các khoản chậm trễ không âm. Bất đẳng thức tam
giác cho tính nhất quán; khi lấy đích khỏi heap thì nhãn của nó là tối ưu.

### 3. “Tối ưu” là tối ưu theo cái gì?

Theo snapshot trọng số và các giả định trong routing_config.yaml. Không đồng
nghĩa với nhanh nhất tuyệt đối ngoài đường. V1 tối ưu mét; V2/V3 tối ưu giây.
Thời gian dự đoán của V1 vẫn là giây, không lấy số mét làm ETA.

### 4. Tại sao dùng vô cực thay vì 10⁶?

Nếu đường vòng mất hơn một triệu giây, thuật toán vẫn có thể chọn cạnh bị phạt
một triệu. Độ sâu vượt ngưỡng là điều cấm, không phải một khoản phí. Mã bỏ cạnh
vô cực trước khi đưa nhãn vào heap. Có phản ví dụ chạy được trong benchmark.

### 5. Cùng nước ngập, vì sao scooter và SUV khác nhau?

Ngưỡng mô hình là 0,20 m và 0,50 m. Với độ sâu 0,32 m, scooter không được đi;
SUV còn trong tầng 2 nên có thể đi với chi phí tăng. Đây là giả định thiết kế của
nhóm, không phải khuyến cáo lái xe qua vùng ngập thật.

### 6. Đúng bằng ngưỡng thì sao?

H = H_safe vẫn cho phép, chi phí gấp ba W_base. Lớn hơn ngưỡng thì vô cực.
H > 0,50 m cấm mọi xe. CLOSED luôn cấm, kể cả SUV, và không tự hết do decay/TTL.
Kiểm thử riêng các mốc 0,049; 0,05; H_safe; H_safe + epsilon; 0,501 m.

### 7. Tại sao thời điểm đến cạnh quan trọng?

Đến một đoạn đường sau vài phút khác với thời điểm vừa xuất phát. Core gọi hàm
chi phí bằng t0 cộng thời gian đã tích lũy. Toy test cho thấy khởi hành lúc 599 s
vẫn phải tránh cạnh đóng lúc 600 s nếu đến cạnh đó sau mốc này.

### 8. FIFO có được bảo đảm không?

Không được mặc định cho dữ liệu động. Nước rút hoặc TTL làm cạnh từ cấm thành
được đi có thể khiến xuất phát muộn đến sớm hơn. Test bắt được điều này. Facade
hiện dùng snapshot lúc xuất phát, đúng phạm vi báo cáo W4, nên FIFO giữ trong
một truy vấn. Verifier vẫn kiểm tra báo cáo gốc ở thời điểm đến cạnh. Lấy mẫu
FIFO chỉ là phép phát hiện lỗi, không chứng minh mọi thời điểm giữa hai mẫu.

### 9. Vì sao kiểm tra lại sau khi đã tìm đường?

Để phát hiện đường bị sửa, key cạnh sai, timestamp/tổng chi phí sai hoặc hazard
thay đổi. Verifier đi lại toàn bộ đường, cộng lại từng thành phần và kiểm tra
ngưỡng. Nếu không đạt, trả NO_SAFE_ROUTE với đường rỗng; không trả tuyến nguy hiểm.

### 10. Nếu nguồn dữ liệu đã cũ?

Vẫn có thể tính tuyến bằng dữ liệu hiện có nếu kiểm tra an toàn thành công, nhưng
trạng thái phải là DEGRADED_DATA và giải thích dữ liệu cũ. “Không thấy báo cáo”
không chứng minh đường khô; giới hạn này phải nói rõ khi demo.

### 11. Nếu DEM sai 10 cm?

Mô-đun này chưa gắn DEM: elevation_status là unavailable, không gán cao độ bằng
không. Nếu mô-đun dự đoán sau này dùng DEM sai, quy tắc cấm vẫn đúng về mặt mã
nhưng đầu vào có thể sai. Cần đánh giá sai số, xác nhận báo cáo và biên dự phòng;
không thể sửa vấn đề bằng tuyên bố A* tối ưu.

### 12. Vì sao chỉ Bình Thạnh?

Để giới hạn dữ liệu, RAM và thời gian demo. Lần xây dựng này dùng bbox dự phòng
đã cho vì truy vấn tên không resolve DNS; đó là hình chữ nhật xấp xỉ, không phải
biên hành chính đã xác nhận. Có buffer để bớt cắt đường sát mép. Không tải cả HCMC.

### 13. Tại sao không dùng Google Maps API hoặc ML tìm đường?

Đề bài yêu cầu tự triển khai thuật toán, giải thích được và chạy offline. Chúng
em không có dữ liệu chuyến đi để huấn luyện/đánh giá ML đáng tin. LLM chỉ hỗ trợ
phân tích báo cáo ở mô-đun khác, không quyết định chi phí hay tính đường.

### 14. Dijkstra khác A* ở đâu? Độ phức tạp?

Dijkstra ưu tiên g; A* ưu tiên g+h. Hai hàm dùng cùng một vòng heap để tránh hai
bản logic lệch nhau. Với đồ thị đường có số cạnh song song bị chặn, thời gian là
O((V+E) log V). Heap bỏ nhãn cũ khi pop. Chỉ số mở rộng và độ trễ thực tế có CSV;
không nói A* luôn nhanh hơn chỉ vì lý thuyết.

### 15. Vì sao giữ key của cạnh?

Hai đoạn đường có thể cùng nối u đến v nhưng độ dài/chi phí/hazard khác nhau.
Chỉ lưu danh sách node sẽ mất thông tin cạnh đã chọn. EdgeID là (u,v,key), dạng
JSON là chuỗi u:v:key; bộ kiểm tra và overlay cùng dùng khóa này.

### 16. Vì sao không lấy ba đường ngắn nhất bằng Yen?

Yen chính xác cho thứ tự đường đơn tĩnh nhưng các đường đầu có thể gần như trùng.
Chúng em cần lựa chọn hữu ích cho UI nên dùng phạt cạnh 1,4 lần, giới hạn độ trùng
và ETA rồi kiểm tra an toàn lại. Benchmark hai mươi cặp đo cả thời gian lẫn độ đa
dạng. Không tuyên bố phương pháp phạt tìm đúng đường ngắn thứ hai.

### 17. Benchmark chứng minh được điều gì, chưa chứng minh gì?

Nó kiểm tra thuật toán trên cùng dữ liệu và mô phỏng có seed. Không có nhật ký
chuyến đi thật; “truth” là mô phỏng. Tuyến baseline gặp ngập bị loại khỏi thống
kê thời gian hoàn thành, nên phải xem số chuyến hoàn thành và tập cặp an toàn
chung trước khi nói tiết kiệm bao nhiêu phần trăm.

### 18. Thay đổi nào có bằng chứng cải thiện?

Streaming GraphML giảm peak RAM so với đọc cả cây XML. Bỏ gọi hàm chi phí cho
node đã chốt giảm công việc thừa. A* giảm số node mở rộng; biên dịch snapshot
trước giảm tính lại chi phí cho nhiều cặp OD cùng ngữ cảnh. CSV có cả thời gian
setup; NetworkX tĩnh vẫn nhanh hơn core Python trong phép đo này.

### 19. Determinism có bao gồm latency không?

Đường đi, chi phí, phương án khác và JSON mặc định giống nhau khi cùng phiên bản
đồ thị/cấu hình/feed. Latency phụ thuộc máy nên không nằm trong to_dict() mặc định;
muốn đo thì bật include_telemetry=True. Heap dùng ID node và thứ tự cạnh ổn định.

### 20. Còn thiếu gì trước khi coi là sản phẩm thực tế?

Chưa có dữ liệu hiệu chuẩn, DEM, luật rẽ đầy đủ, ingest/consensus thật và quan trắc
đi đường. Cần nối bridge với mã đồng đội, xác nhận ranh giới, version dữ liệu và
đánh giá ngoài thực địa. Bộ kiểm thử hiện bảo vệ mô hình, không chứng nhận an toàn
vật lý. Bảo phải tự đọc và hiểu mã trước khi ký khai báo AI mới.

## Kịch bản demo hai phút (offline)

**0:00–0:20:** Nêu đầu vào/đầu ra và chỉ file graphml.gz + meta có checksum. Mạng
có thể tắt. Nếu cần bản đồ nền offline, UI phải đóng gói tiles; Folium CDN không
phải dữ liệu offline tự động.

**0:20–0:45:** Chạy tuyến thường, giải thích các cột drive/signal/hazard và latency.
Lần đầu gồm tải cache; các truy vấn tiếp theo trong cùng tiến trình tái sử dụng graph.

```bash
.venv/bin/python -m smartroute.routing.cli --from '10.8016,106.7110' --to '10.7950,106.7218' --vehicle SCOOTER_AUTO --model V3 --alternatives 0
```

**0:45–1:20:** Cùng một cạnh OSM, đưa báo cáo **mô phỏng** 0,32 m, so sánh xe.
Các ID này có trong graph full và fixture; t0 cố định giúp tái lập.

```bash
.venv/bin/python -m smartroute.routing.cli --from 366419346 --to 14086099584 --depart '1970-01-01T00:00:00+00:00' --vehicle SCOOTER_AUTO --flood-edge 366419346:12437015526:0 --depth 0.32 --alternatives 0
.venv/bin/python -m smartroute.routing.cli --from 366419346 --to 14086099584 --depart '1970-01-01T00:00:00+00:00' --vehicle SUV --flood-edge 366419346:12437015526:0 --depth 0.32 --alternatives 0
```

**1:20–1:40:** Chỉ dòng giải thích scooter loại cạnh vượt ngưỡng. SUV có hazard_s
và có thể giữ cạnh. Thêm `--json` để xem EdgeID/độ sâu; UI vẽ coords và màu trạng thái.
Đừng gọi đây là dữ liệu ngập thật hay lời khuyên đi qua nước ngập.

**1:40–2:00:** Mở evidence/BENCHMARKS.md: zero critical encounters của V3, bảng
Dijkstra/A*, bộ golden và safety sweep. Kết bằng giới hạn snapshot và mô phỏng.
