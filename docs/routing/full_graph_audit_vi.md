# Kiểm tra SmartRoute Bình Thạnh ngày 21/11/2026

Bản tích hợp cục bộ nằm trên `codex/full-graph-routing`, xuất phát từ `origin/demo_fix@29a7a82`. Bản thuyết trình cũ nằm trên `demo@bf4f162`. Các số dưới đây dùng giờ Việt Nam và dữ liệu mô phỏng của ngày 21/11. Các báo cáo cộng đồng dùng cho phép thử chạy trên tiến trình riêng.

## Phạm vi repo

Đã lấy các đầu nhánh từ remote, lập danh mục cây tệp của đủ 17 nhánh và đọc 466 phiên bản nội dung văn bản khác nhau trong phần nguồn, cấu hình và tài liệu đã quét. Toàn bộ 260 phiên bản tệp Python trong số này đọc được bằng AST. Với 14 nhánh có test, mỗi lần chạy dùng một bản trích xuất từ đúng commit, với bộ test tập trung vào chức năng của nhánh. Tổng cộng 453 test qua và 5 test bỏ qua. Ba nhánh còn lại được kiểm tra cấu trúc tài liệu PDF hoặc gói trình bày.

| Nhánh remote | Commit | Kiểm tra trên nhánh |
|---|---|---|
| `demo` | `bf4f162` | test_matrix_repair.py · 4 passed |
| `demo_fix` | `29a7a82` | test_fallback.py · 255 passed |
| `docs/bao-week4-presentation` | `dba980a` | 2 tài liệu hoặc gói trình bày |
| `docs/lab04-25125051` | `1ba2dc9` | test_search.py · 9 passed |
| `docs/lab04-25125070` | `376e054` | test_llm_extractor.py · 10 passed |
| `docs/project-report-w4` | `813d9dc` | 1 tài liệu hoặc gói trình bày |
| `feat/benchmark-eval` | `764f21a` | test_benchmark_s1.py · 4 passed |
| `feat/benchmark-eval-w8` | `c6b9b3c` | test_benchmark_w8.py · 74 passed, 5 skipped |
| `feat/crowd-probability` | `c14d499` | test_filter.py · 8 passed |
| `feat/flood-predictor` | `6d67666` | test_flood_history.py · 8 passed |
| `feat/llm-hazard-parser` | `35b7060` | test_osm_integration.py · 9 passed |
| `feat/osm-routing` | `0cc9ec8` | test_search.py · 9 passed |
| `feat/osm-routing-week8` | `ca79d13` | test_week8_proof.py · 2 passed |
| `feat/streamlit-demo` | `f5c6823` | test_api.py · 20 passed |
| `feat/traffic-alert-system` | `f8c7646` | test_traffic_alert.py · 9 passed |
| `feat/underpass-warning` | `d5ecd23` | test_underpass.py · 32 passed |
| `main` | `c9aa4dc` | 2 tài liệu hoặc gói trình bày |

## Các lỗi có thể tái hiện

- Trên `51d248c`, trình duyệt có thể vẽ tuyến OSRM lưu sẵn dù API đã trả tuyến A*. Bến xe Miền Đông cũ → HUTECH, xe tay ga lúc 17h30, hiển thị 4,1 km và 6 phút trong khi API cùng lúc trả 3.389,4 m. Có thể khởi động mô phỏng trên tuyến đỏ vượt ngưỡng. Giờ chọn chỉ đổi kịch bản ngập, còn A* dùng giờ của máy chủ.
- Trên cùng bản cũ, A* nhúng khớp Dijkstra ở 576/576 lượt khác điểm với trọng số riêng. Chấm lại cùng các điểm đã gắn vào đường bằng mô hình V3 cho thấy 146 lượt chậm hơn phương án tối thiểu. Khi giữ cả tập cạnh được đi và vùng ngập của trình duyệt, riêng cách tính trọng số đã đổi kết quả ở 127 lượt. Trong tập 160 ca trình diễn ban đầu, hai con số tương ứng là 26 và 22. Tổng cộng 20.075 cạnh có thời gian nhúng lệch quá 0,05 giây so với thời gian chạy cơ sở của GraphML.
- Có 43 cạnh gắn `motorcycle=no`; tuyến xe máy cũ dùng ít nhất một cạnh như vậy trong 54 lượt của bộ 648. Bản sửa xét nhãn theo loại xe, chặn đường cấm hoặc yêu cầu giấy phép và chỉ cho đường `destination` xuất hiện ở đầu hoặc cuối hành trình. Mỗi hướng và mỗi cạnh song song giữ hình học riêng.
- Trên Nguyễn Xí, đĩa báo ngập thử nghiệm bán kính 80 m cách một đoạn đường khoảng 79 m. Điểm mẫu gần nhất của cách kiểm tra cũ cách 86,74 m. Bản sửa kiểm tra khoảng cách đến từng đoạn hình học, hiệu lực của báo cáo và độ sâu lớn nhất khi các vùng chồng lên nhau.
- Tin còn chờ, báo ổ gà và tin hết hạn từng có thể kích hoạt tránh ngập trên máy. Bản mới dùng cùng danh sách ngập đã xác thực cho tìm đường và lúc bấm Bắt đầu, kể cả khi phải dùng đồ thị nhúng sau phản hồi máy chủ. Độ sâu bằng ngưỡng được xử lý theo quy tắc của mô hình. Giới hạn chung là 50 cm, kể cả khi người dùng nhập gầm xe cao hơn. Báo rõ đơn vị mét được giữ đúng đơn vị.
- Bản mới của nhóm bổ sung 75 đoạn phố và danh sách năm lưu vực. Trên bản đó, việc hiển thị một vùng trong danh sách chưa bảo đảm API đã áp độ sâu vùng ấy vào đồ thị. Bản tích hợp dùng cùng độ sâu theo ngày giờ cho cả năm vùng. Riêng vùng chính vẫn áp vào các cạnh hành lang D5/Nguyễn Gia Trí theo thiết kế của nhóm. Bản đồ tô các cạnh bị tác động.

## Kiểm tra đồ thị và tuyến

- Đối chiếu đủ **9.654 nút, 21.928 cạnh có hướng** và **21.205 đỉnh trung gian** với GraphML đã kiểm checksum. Có 45 cạnh tự nối. Bốn dòng từng trông như bị đảo hình học đều là cặp tự nối song song gần bằng chiều dài. Ghép đúng khóa cạnh cho hình học khớp cả bốn.
- Với xe máy, đồ thị có 21.819 cạnh công cộng, 34 cạnh chỉ để ra/vào điểm đến và 75 cạnh bị loại. Các cạnh có thể tiếp cận chạm 9.631 nút và tạo 14 thành phần liên thông mạnh. Với ô tô, các số tương ứng là 17.636, 3.562 và 730 cạnh, 9.585 nút và 69 thành phần. Các số thành phần này chỉ xét quyền đi trên từng cạnh, trước quy tắc ra/vào và vùng ngập.
- Kiểm tra cận dưới heuristic và chi phí trên tất cả cạnh theo từng loại xe. Dùng script thực sự đóng trong HTML, đối chiếu với Dijkstra của SciPy trên đồ thị có trạng thái cho đường chỉ được ra/vào. Kiểm lại nút gắn vào đường, hướng, chuỗi cạnh, quãng đường, chi phí và trạng thái không có đường.
- **56.448/56.448 tổ hợp giao diện** khớp. Đây là 84 điểm đi × 84 điểm đến × 4 loại xe × 2 giờ khởi hành, 10h00 và 17h30. Có 55.296 kết quả đi được hoặc trùng nút và 1.152 kết quả không có tuyến phù hợp. Thêm **1.024 cặp lấy mẫu với hạt giống cố định** ngoài danh sách, 934 kết quả đi được và 90 không có tuyến, khớp cả 1.024. Các cặp tọa độ tùy ý còn lại và các giờ khác chưa được duyệt hết.
- Chạy headless hai lượt trên đủ 648 tổ hợp của chín địa danh ban đầu. Khi có máy chủ, toàn bộ 648 hình tuyến, điểm đầu/cuối và số liệu khớp nguồn A*. Khi dùng đồ thị nhúng, ETA khớp sau làm tròn. Cả 60 tuyến so sánh vượt ngưỡng đều khóa Bắt đầu. Thử hai ghim mới, dán tọa độ, trùng điểm, ngoài vùng, chuyển sang một tuyến khác, mất API, báo cáo từ phiên khác, giới hạn xe tự nhập, hầm và quay lại Bắt đầu.
- Rà 232 bản ghi OSRM lưu sẵn của API cũ. Có 224 hình đường liên tục và 8 trường hợp Hàng Xanh đến chính nó có một tọa độ. Không còn đoạn đi rồi lùi ngay lại trên cùng khúc đường trong bộ này.
- Đối chiếu độ sâu của cả năm vùng giữa Python và JavaScript ở 5.856 mốc cách nhau 15 phút trong tháng 11 và tháng 12/2026. Cả 5.856 mốc khớp.
- Hai ghim gần `10.80170, 106.71110` và `10.80440, 106.71350`, xe tay ga lúc 10h00, cho 627,7 m và 99,3 giây. Bản HTML mở từ tệp vẫn vẽ được mạng đường, nhận tọa độ và trả 99,33 giây khi chặn toàn bộ mạng.
- Bến xe Miền Đông cũ → ĐH HUTECH bằng xe tay ga có ngưỡng 20 cm cho **2.955,7 m · 447,2 giây** lúc 10h00 và **3.333,7 m · 1.030,6 giây** lúc 17h30. Tuyến chiều tránh vùng vượt ngưỡng, qua ba nút tín hiệu và có 64,8 giây chờ đèn trong mô hình. Sóng triều, mưa và tốc độ theo giờ trong demo là các giá trị mô phỏng. ETA thực địa còn phụ thuộc giao thông và các hạn chế rẽ/làn chưa được biểu diễn trong đồ thị.

## Module và giao diện

| Module | Người dùng xem hoặc làm gì trong bản tích hợp |
|---|---|
| Mạng đường và A* | Ghim riêng A/B, nhập tọa độ hoặc chọn trong 84 gợi ý. Các điểm được nối với nút hợp lệ gần nhất theo loại xe và chiều đi. Chi tiết hiển thị khoảng cách từ mỗi ghim tới nút. Giới hạn của dự án là 300 m. |
| Phương tiện và đồng thuận | Chọn xe có sẵn hoặc nhập ngưỡng, gửi báo cáo bằng tiếng Việt. Danh sách tách rõ nguồn mô hình, tin chờ xác thực và tin đã xác thực, gồm tin từ phiên khác trên cùng máy chủ. |
| Thời gian và tín hiệu | Xem số đèn, số giây chờ và phần thời gian tăng do nước trên chính tuyến đang chọn. Tuyến đỏ so sánh ghi rõ thời gian khi đường khô. |
| Độ sâu, triều, mưa | Xem mực triều Phú An và lượng mưa mô phỏng theo giờ đã chọn, độ sâu trên tuyến và năm vùng mô hình. Nguồn Open-Meteo, Earth Engine, trạm và quy trình hiệu chuẩn vẫn là các công cụ nhập dữ liệu riêng. |
| FABDEM | Xem cao độ địa hình thấp nhất/cao nhất theo EGM2008 và số cạnh có mẫu. Kho dữ liệu có 21.809 cạnh có giá trị, 119 cạnh thiếu. Giá trị thiếu được giữ riêng. |
| Hầm và đường ngầm | Dùng module của nhánh `feat/underpass-warning`. Tìm theo đúng ID cạnh OSM trên tuyến, gộp đoạn liên tiếp. Có 13 cạnh hầm/đường ngầm trong lớp đồ thị này. Hầm chui Nguyễn Hữu Cảnh đã hiện trên một tuyến ô tô thử bằng tọa độ. Nhãn hầm là thông tin địa hình, không tự sinh độ sâu ngập. |
| Dẫn đường, cảnh báo | Kiểm tra lại tuyến trước khi mô phỏng. Khi một lựa chọn đã thay đổi, giao diện yêu cầu chọn lại. Bản đồ dùng nhãn trạng thái trong trang. |
| Streamlit và benchmark | Streamlit dùng cùng giao diện và thuật toán với HTML. Khi cấu hình `SMARTROUTE_DEMO_URL` tới máy chủ demo, các phiên dùng chung báo cáo. Bộ benchmark, phép đối chiếu và dữ liệu đánh giá nằm trong công cụ kiểm thử. |

## Chạy lại

`python server.py 5598` mở bản web trên cổng 5598. `python build_ui.py --repo-only` tạo lại HTML. Khi nguồn GraphML hoặc các lớp bổ sung thay đổi, chạy `python scripts/export_demo_graph.py` trước khi dựng HTML. Với Streamlit, cài extra `streamlit` rồi chạy `streamlit run app.py`.

`python -m pytest tests/routing/test_browser_graph.py tests/test_suite/test_verified_flood_routing.py` kiểm tra đồ thị nhúng, Dijkstra độc lập, tọa độ tùy ý và luồng báo ngập HTTP. `python -m pytest tests -q` chạy bộ test tích hợp.

Lần chạy tích hợp đạt 801 test qua, 5 bỏ qua, 1 loại khỏi lượt chạy và 34 kiểm tra con qua. Kiểm tra kiểu trên 20 tệp của bộ định tuyến cũng hoàn tất.
