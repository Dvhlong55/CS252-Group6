# Kế hoạch triển khai module dự báo độ sâu ngập H_water

Ngày lập: 02/11/2026. Trạng thái: đề xuất triển khai, chưa huấn luyện hoặc đo độ chính xác. Nguồn dự báo mưa đã chọn: Open-Meteo. Nguồn mực nước biển gồm triều để thử nghiệm: Open-Meteo Marine API; cần kiểm chứng khả năng chuyển thành mực nước địa phương tại Bình Thạnh. Nguồn quan trắc địa phương và nhãn ngập chưa chốt.

Cập nhật nguồn địa phương: đã triển khai adapter bản tin `HCMC_TVHN` từ kttvnb.vn cho trạm Phú An, xuất riêng thực đo và dự báo đỉnh/chân triều. Luồng lịch sử có thể dùng `--phu-an-csv` để thay lượt tải Marine API bằng số thực đo trạm. Dữ liệu hiện có là các mốc cực trị, không phải số đo liên tục theo giờ. Nhãn ngập và mốc cao độ đường vẫn nằm ngoài phạm vi triển khai hiện tại.

Cập nhật triển khai M5: đã thêm `src/flood_predictor/water_depth.py` với hàm B0 `calculate_h_water`, nhận cao độ M2 qua `road_elevation_m`. `HistoricalWaterEstimator` dùng CSV mưa và cực trị Phú An để tái dựng H_water lịch sử, nội suy tuyến tính có giới hạn giữa hai cực trị khác loại và trả provenance. Tham số thoát nước, liên thông và độ lệch mốc cao độ cấu hình được; chưa hiệu chỉnh bằng nhãn ngập. Đầu ra là `UNCALIBRATED` hoặc `NO_DATA`, không coi nội suy là số thực đo. Phạm vi bổ sung này thay cho việc trì hoãn tính H_water nêu ở các ghi chú trước.

## 1. Mục tiêu và phạm vi

Kế hoạch mở rộng tính toàn bộ mạng đường theo vùng nguồn mưa/triều, nhóm tham số và heatmap được trình bày riêng trong [area_flood_prediction_plan.md](area_flood_prediction_plan.md). Đây là thiết kế cho bước tiếp theo; module tính toàn vùng chưa được triển khai.

Cập nhật 03/11/2026: M2 tạm để trống theo yêu cầu người dùng. Module ngập sẽ dùng provider dữ liệu đường giả lập theo [m2_flood_input_contract.md](m2_flood_input_contract.md), không phụ thuộc code graph/cao độ/routing M2. Tài liệu hợp đồng liệt kê trường bắt buộc, tùy chọn, giá trị giả lập và các tham số thủy văn thuộc cấu hình module ngập. M2 thật được bổ sung sau bằng adapter cùng giao diện.

Cập nhật đầu vào địa chỉ: đã có `src/input_understanding/geocoding.py` dùng Photon/OpenStreetMap, trả tọa độ và mức khớp; CLI lịch sử nhận `--address` để lấy mưa theo tọa độ đã giải. Kết quả không rõ cần chọn ứng viên, không tự quay về tọa độ mặc định. Hộp tìm kiếm Bình Thạnh hiện là phạm vi gần đúng; map-matching vào edge và kiểm tra polygon thuộc M2.

Cập nhật phạm vi triển khai theo yêu cầu người dùng: trước mắt chỉ code lấy lịch sử mưa/mực nước từ Open-Meteo và chuẩn bị đặc trưng, chưa cần kiểm chứng thực địa hoặc cao độ đường. Module đầu tiên đặt tại `src/flood_predictor/`; dùng Historical Weather API (ERA5) cho mưa lịch sử, Marine API cho mực nước, lưu raw/CSV/manifest. Các yêu cầu hiệu chỉnh, nhãn ngập và H_water dưới đây thuộc giai đoạn sau, không chặn việc thu thập dữ liệu. Kiểm thử phần mềm vẫn thực hiện để đảm bảo lấy và lưu đúng dữ liệu.

Xây dựng module trả về `H_water(e, t0)` — độ sâu nước trên mặt đường, đơn vị mét, tại đoạn đường `e` và thời điểm khởi hành `t0`. Phân biệt đại lượng này với mực nước tại trạm triều, vốn đo theo một mốc cao độ.

Module nối vào kiến trúc đã mô tả trong báo cáo: `M4 lấy dữ liệu → M5 dự báo độ sâu → M6 snapshot/overlay → M7 chi phí theo xe → M8 tìm đường`; M2 cấp thuộc tính đường, M10 đánh giá. Hiện `src/main.py` và `requirements.txt` còn trống; đây là kế hoạch xây module mới.

Phạm vi MVP đề xuất:

- Khu vực thí điểm đã được người dùng chọn: Bình Thạnh, TP.HCM. Trước khi thu thập dữ liệu, lưu ranh giới nghiên cứu thành polygon có phiên bản để thống nhất phạm vi địa lý; tên khu vực không thay thế ranh giới dữ liệu.
- Trong Bình Thạnh, chọn một số đoạn đường ban đầu theo khả năng tìm được quan trắc ngập, mưa và triều tương ứng; chưa mặc định toàn khu vực có cùng độ sâu hoặc cùng liên thông thủy lực.
- Ước lượng hiện tại và dự báo trước 30, 60, 120 phút. Chỉ mở rộng tới 3–6 giờ sau khi đánh giá riêng từng hạn dự báo.
- Bước thời gian mục tiêu 15 phút, nhưng phải hạ về độ phân giải thực của nguồn nếu dữ liệu thưa hơn. Nội suy không tạo thêm quan trắc độc lập.
- Đánh giá tại `t0`, giữ nguyên snapshot trong một lần tìm đường, phù hợp phạm vi hiện tại của báo cáo.
- Đầu ra gồm độ sâu, khoảng bất định khi đã hiệu chỉnh được, tình trạng dữ liệu và nguồn gốc dự báo.

“Tốt nhất” được định nghĩa bằng kết quả trên các đợt ngập chưa dùng để huấn luyện: giảm sai số độ sâu và bỏ sót ngập, đồng thời kiểm soát cảnh báo sai. Không chọn mô hình chỉ vì phức tạp hơn.

## 2. Điều kiện để dự báo có ý nghĩa

Lịch sử triều và mưa là đầu vào quan trọng nhưng chưa đủ để xác định độ sâu ngập từng đoạn đường. Cần thông tin địa hình, liên thông với sông/kênh, khả năng thoát nước và dữ liệu ngập thực tế để hiệu chỉnh.

| Nhóm dữ liệu | Trường cần có | Vai trò / xử lý khi thiếu |
|---|---|---|
| Mực nước lịch sử | Trạm, tọa độ, thời điểm, mực nước, đơn vị, mốc cao độ | Học quy luật và độ trễ; không trừ với cao độ đường khi chưa biết phép chuyển mốc |
| Mực nước hiện tại/dự báo | Thời điểm phát hành, thời điểm hiệu lực, giá trị, trạm | Cập nhật trạng thái và dự báo tương lai; nếu chỉ có lịch sử thì phải xây và kiểm chứng mô hình dự báo mực nước riêng |
| Mưa lịch sử/hiện tại | Trạm hoặc ô lưới, lượng mưa trong khoảng đo hoặc cường độ, thời gian đầu/cuối khoảng | Xây đặc trưng mưa tích lũy; thiếu mưa không đồng nghĩa không mưa |
| Mưa dự báo | Thời điểm phát hành, khoảng thời gian dự báo, vị trí, lượng mưa | Cần cho dự báo tương lai; nếu thiếu, chỉ chạy giả định persistence/kịch bản và gắn nhãn rõ |
| Đường và cao độ | Edge ID, hình học, cao độ dọc tuyến, sai số, mốc cao độ | Lấy từ M2; kiểm tra điểm thấp bất thường và chia nhỏ đoạn dài khi cần |
| Liên thông và thoát nước | Vùng lưu vực, liên thông kênh, đê/cống/bơm nếu có; tham số thoát nước theo vùng | Dùng tham số hiệu chỉnh khi thiếu; khoảng cách đến kênh không đủ chứng minh liên thông |
| Độ sâu ngập thực tế | Vị trí, thời điểm, độ sâu hoặc khoảng độ sâu, độ tin cậy, sự kiện | Nhãn huấn luyện và kiểm chứng độc lập; có cả quan trắc khô được xác nhận |

Nếu chỉ có báo cáo “có ngập/không ngập”, trước tiên đánh giá bài toán phát hiện ngập; không tuyên bố sai số độ sâu theo cm. Nhãn “ngập khoảng 20–30 cm” cần giữ dạng khoảng, không xem 25 cm là phép đo chính xác. Không có báo cáo ngập không có nghĩa là đường khô.

Nếu chưa có nhãn độ sâu, vẫn triển khai pipeline và baseline vật lý đơn giản, nhưng đầu ra phải ghi `UNCALIBRATED`. Dữ liệu giả chỉ dùng kiểm thử phần mềm, không dùng chứng minh độ chính xác thực tế.

## 3. Kiến trúc không phụ thuộc website

```text
Web triều / Web mưa / hồ sơ ngập
               ↓ adapter riêng cho từng nguồn
Lưu bản gốc + metadata → kiểm tra và chuẩn hóa → kho chuỗi thời gian
                                                     ↓
M2: thuộc tính đường → ánh xạ không gian → đặc trưng theo thời điểm phát hành
                                                     ↓
                           dự báo triều/mưa đầu vào → mô hình H_water
                                                     ↓
                        kiểm tra đầu ra → snapshot M6 → M7/M8

Nhãn độ sâu độc lập → backtest M10 → chọn mô hình / hiệu chỉnh / quản lý phiên bản
```

Tách hai luồng: offline để thu thập lịch sử, huấn luyện và đánh giá; online để cập nhật dữ liệu và tạo snapshot. Không truy cập web trong mỗi lần router xét một cạnh.

Adapter dự kiến:

```python
fetch_observations(start, end, area) -> list[Observation]
fetch_forecasts(issued_before, valid_start, valid_end, area) -> list[Forecast]
get_metadata() -> SourceMetadata
```

Adapter công bố khả năng của nguồn: chỉ quan trắc, có dự báo, có lịch sử phiên bản dự báo hay không. Khi chưa chọn web, dùng fixture nhỏ theo cùng schema để phát triển và kiểm thử. Khi chọn được web, thay adapter mà không sửa mô hình.

Checklist chọn nguồn ở giai đoạn dữ liệu:

- Có phủ vùng thí điểm và thời gian cần thiết không; độ phân giải và độ trễ thực tế là bao nhiêu?
- Đơn vị, mốc cao độ, tọa độ, múi giờ và ý nghĩa từng trường có tài liệu không?
- Có lịch sử liên tục, dữ liệu các đợt ngập, và bản dự báo đã phát hành trong quá khứ không?
- Ưu tiên API/file tải có cấu trúc; nếu chỉ có HTML/PDF thì bổ sung parser, bản gốc và bước kiểm tra trích xuất.
- Kiểm tra điều kiện truy cập/tái sử dụng, giới hạn tần suất, khả năng tải lại và tính ổn định.

## 4. Chuẩn hóa và quản lý dữ liệu

### Quyết định nguồn dự báo mưa: Open-Meteo

- Dùng Weather Forecast API với tọa độ thuộc vùng nghiên cứu Bình Thạnh; lưu cả tọa độ yêu cầu và tọa độ ô lưới trả về. Nhiều điểm truy vấn có thể cùng dùng một ô lưới, không mặc định có thông tin mưa riêng từng đường.
- Lấy `hourly=precipitation,rain,showers,precipitation_probability`, `precipitation_unit=mm`, `timezone=GMT`; chuẩn hóa lưu UTC và hiển thị giờ Việt Nam.
- `precipitation` là tổng giáng thủy trong giờ kết thúc tại timestamp, dùng làm đầu vào lượng nước. `rain` và `showers` là các thành phần để kiểm tra; không cộng chúng thêm vào `precipitation`. Xác suất mưa là đặc trưng bổ sung, không thay lượng mưa.
- Theo tài liệu hiện tại, dữ liệu 15 phút ngoài các vùng hỗ trợ trực tiếp được nội suy từ dữ liệu giờ; ở Bình Thạnh, bắt đầu với mưa theo giờ. Nếu mô phỏng ở bước 15 phút, phải ghi rõ giả định phân bổ mưa và bảo toàn tổng lượng, không tuyên bố có dự báo độc lập mỗi 15 phút. [Weather Forecast API](https://open-meteo.com/en/docs).
- Lưu JSON gốc mỗi lần tải cùng `retrieved_at`, tham số yêu cầu và thông tin mô hình nếu có. Không ghi đè dự báo cũ; không tự coi thời điểm tải là thời điểm mô hình phát hành. Khi thiếu `issued_at`, để null và dùng thời điểm tải làm mốc dữ liệu đã sẵn có cho hệ thống.
- Backtest theo thời điểm phát hành: ưu tiên snapshot tự lưu hoặc bản chạy riêng trong Single Runs API sau khi kiểm tra phạm vi lưu trữ. Historical Forecast API là chuỗi ghép các giờ đầu của nhiều lần chạy, không tự động đại diện dự báo từng horizon tại mọi thời điểm quá khứ. [Historical Forecast API](https://open-meteo.com/en/docs/historical-forecast-api).
- Dự báo mưa là đầu vào; vẫn phải tìm nguồn nhãn ngập và dữ liệu triều. Không xem đầu ra mô hình thời tiết là mưa đo tại trạm.

### Nguồn mực nước gồm triều: Open-Meteo Marine API

- API `/v1/marine`, biến `sea_level_height_msl`, đơn vị mét, mốc global mean sea level. Biến này gồm triều cùng các thành phần khác của mực nước biển; không dùng `wave_height` thay cho mực nước.
- Tài liệu mô tả mô hình triều có độ phân giải khoảng 8 km và cảnh báo dữ liệu có thể hoàn toàn không đáng tin sâu trong đất liền. Vì vậy, chưa coi giá trị truy vấn tại Bình Thạnh là mực nước sông/kênh tại đoạn đường. [Marine API](https://open-meteo.com/en/docs/marine-weather-api).
- Bước khảo sát: kiểm tra dữ liệu hợp lệ và tọa độ ô lưới trả về, phạm vi lịch sử của đúng biến/mô hình; chọn điểm biên biển phù hợp nếu cần. Không suy ra mọi biến đều có lịch sử từ năm 1940 chỉ vì có một sản phẩm lịch sử khác.
- Nếu dùng làm đầu vào cho Bình Thạnh, thử hiệu chỉnh mối liên hệ với mực nước địa phương (độ trễ, biên độ, độ lệch) từ chuỗi quan trắc đồng thời và kiểm chứng trên giai đoạn giữ lại. Phép đổi mốc cao độ cần căn cứ riêng; hệ số hồi quy không tự chứng minh đã quy đổi đúng mốc.
- Chưa có kiểm chứng thì dùng như đặc trưng/kịch bản có trạng thái `UNCALIBRATED`; không lấy trực tiếp `sea_level_height_msl - z_road` để tuyên bố độ sâu ngập địa phương. Vẫn cần nhãn ngập để đánh giá H_water.

### Schema chung

Các bảng tối thiểu:

- `observations`: `source_id`, `station_or_cell_id`, `variable`, `event_time`, `interval_start`, `interval_end`, `available_at`, `retrieved_at`, `value`, `unit`, `vertical_datum`, `quality_flag`.
- `forecasts`: cùng thông tin nguồn/vị trí, thêm `issued_at`, `available_at`, `valid_time`, `lead_minutes`, `revision_id`.
- `edge_features`: `edge_id`, `geometry`, `zone_id`, `elevation_m`, `vertical_datum`, `elevation_uncertainty`, ánh xạ trạm/ô mưa và mức tin cậy.
- `flood_labels`: `event_id`, vị trí/edge, `observed_at`, `depth_m` hoặc `depth_lower_m/depth_upper_m`, `label_type`, `quality_flag`, nguồn.
- `predictions`: thời điểm phát hành/hiệu lực, edge, độ sâu, khoảng bất định, trạng thái, phiên bản dữ liệu/mô hình.

Quy tắc xử lý:

1. Lưu thời gian chuẩn UTC; hiển thị Asia/Ho_Chi_Minh. Tách thời gian đo, phát hành và thời gian dữ liệu thực sự sẵn có.
2. Chuẩn hóa triều/cao độ về mét và cùng mốc; mưa tích lũy là mm, cường độ là mm/h. Không cộng trực tiếp lượng mưa với mực nước triều.
3. Kiểm tra trùng lặp, đơn vị, chuỗi thời gian đảo ngược, giá trị bất thường và dữ liệu sửa đổi. Không tự loại đỉnh thật chỉ vì hiếm gặp.
4. Khi resample mưa phải bảo toàn lượng mưa; với mực nước chỉ nội suy khoảng trống ngắn theo quy tắc đã cấu hình. Đánh dấu mọi giá trị nội suy.
5. Tạo missing mask và tuổi dữ liệu. Không nội suy qua khoảng mất dài; không dùng quan trắc tương lai để lấp dữ liệu đầu vào trong backtest vận hành.
6. Ánh xạ mưa theo không gian; ánh xạ triều theo vùng liên thông và độ trễ đã hiệu chỉnh, không mặc định trạm gần nhất luôn đúng.
7. Lưu dữ liệu gốc, checksum, cấu hình chuyển đổi và phiên bản tập dữ liệu để tái lập kết quả.

## 5. Lộ trình mô hình

### B0 — Các baseline bắt buộc

- Persistence: giữ độ sâu quan trắc gần nhất trong thời hạn hợp lệ, chỉ đánh giá nơi thực sự có quan trắc đó.
- Công thức hiện tại trong báo cáo:

```text
H_base(e,t) = I_basin(e) × max(0, H_tide_local(e,t) - z(e)) + P_rain(e,t)
P_rain(e,t) = max(0, r(e,t) - C_drain(e)) × Δt / 1000
```

`r`, `C_drain` dùng mm/h, `Δt` dùng giờ, kết quả `P_rain` dùng mét. `H_tide_local` là mực nước đã chuyển về mốc và vị trí phù hợp, không tự động đồng nhất với số đo tại trạm.

Đây là baseline đơn giản: chưa mô tả đầy đủ nước tích lại từ trước, lan truyền dòng chảy hoặc tương tác mưa–triều. Không dùng đầu ra công thức này làm “ground truth” để huấn luyện rồi tuyên bố dự báo đúng.

### B1 — Baseline có trạng thái tích nước

Thử một trạng thái nước đọng theo vùng, với bước thời gian `Δt`:

```text
S_next = max(0, S_prev + (a_zone × r - d_zone(H_tide_local, S_prev)) × Δt / 1000)
H_base = I_basin × max(0, H_tide_local - z) + S_next
```

`S` tính bằng mét; `a_zone` là hệ số quy đổi hiệu dụng không thứ nguyên; `d_zone` là tốc độ tiêu thoát hiệu dụng mm/h. Các tham số và hàm `d_zone` phải được ràng buộc và hiệu chỉnh bằng dữ liệu, có trạng thái khởi tạo/warm-up. Đây vẫn là mô hình gần đúng, có nguy cơ đếm trùng thành phần ngập mưa–triều, nên chỉ giữ nếu cải thiện trên tập kiểm chứng. Không thay thế mô hình thủy lực đầy đủ.

### M1 — Học độ sâu trực tiếp và học phần sai số

Khi có đủ nhãn độc lập, so sánh hai ứng viên cây tăng cường:

```text
Ứng viên A: H_pred = max(0, f(features))
Ứng viên B: H_pred = max(0, H_base + g(features))
            target của g = H_observed - H_base
```

Đặc trưng đề xuất:

- Mực nước hiện tại, các độ trễ, xu hướng tăng/giảm và mực nước dự báo tại hạn cần tính.
- Mưa tích lũy 15/30/60/180 phút, mưa 6/24 giờ, thời gian từ trận mưa gần nhất và mưa dự báo tương ứng.
- Cao độ, đặc trưng vùng trũng, liên thông, vùng thoát nước và tham số vùng.
- Tương tác mưa–triều, mùa/thời gian theo chu kỳ, chất lượng và tuổi dữ liệu.
- Độ sâu gần nhất nếu có thể lấy được tại thời điểm chạy thực tế; huấn luyện cả trường hợp thiếu trường này.

Các cửa sổ trên là cấu hình thử nghiệm, phải phù hợp độ phân giải nguồn. Có thể huấn luyện riêng từng hạn dự báo để đơn giản hóa đánh giá. Bắt đầu với một thư viện cây tăng cường; chỉ bổ sung thư viện khác hoặc mạng chuỗi thời gian nếu backtest chỉ ra lợi ích đáng kể.

### M2 — Bất định và nâng cấp có điều kiện

- Khi đủ dữ liệu, dự báo các phân vị P10/P50/P90; đánh giá độ phủ thực tế của khoảng P10–P90, độ rộng khoảng và sai số từng hạn. Không gọi đây là khoảng 80% đã được đảm bảo trước khi kiểm chứng.
- Nếu dữ liệu ít, chỉ trả khoảng kịch bản/độ nhạy và ghi `interval_type=scenario`; không gán xác suất cho khoảng này.
- Chỉ xem xét mô hình thủy văn–thủy lực như SWMM khi có dữ liệu lưu vực, mạng cống/kênh, cao độ và điều kiện biên đủ tốt. EPA mô tả SWMM có khả năng mô phỏng dòng chảy mưa và hệ thống thoát nước, bao gồm nước dềnh và đọng nước; đó là hướng nâng cấp, không phải điều kiện cho MVP. [Tài liệu EPA](https://www.epa.gov/water-research/storm-water-management-model-swmm).

Không xác định trước ứng viên thắng. Mô hình đơn giản vẫn được chọn nếu ổn định hơn trên các đợt ngập độc lập.

## 6. Backtest và tiêu chí chọn mô hình

Chia dữ liệu theo thời gian và theo sự kiện: train ở quá khứ, validation ở giai đoạn sau, test ở giai đoạn cuối. Giữ toàn bộ một trận mưa/đợt triều trong cùng nhóm; các cạnh trong cùng một sự kiện không được rải ngẫu nhiên vào train và test. Nếu cần đánh giá chuyển vùng, giữ thêm một vùng ngoài tập huấn luyện. Tách calibration khỏi test khi hiệu chỉnh khoảng dự báo.

Kiểm chứng cuốn chiếu phù hợp với chuỗi thời gian vì tránh huấn luyện bằng tương lai rồi đánh giá quá khứ; cần bổ sung logic nhóm sự kiện cho bài toán này. [Tài liệu TimeSeriesSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html).

Tại mỗi thời điểm phát hành `T`, đặc trưng chỉ được dùng dữ liệu có `available_at <= T`. Chừa khoảng cách giữa các fold đủ tránh chồng lấn nhãn theo hạn dự báo; mọi bước điền thiếu, chuẩn hóa và chọn tham số chỉ fit trên train. Không dùng mưa thực đo sau `T` thay mưa dự báo trong kết quả vận hành. Nếu thiếu kho dự báo lịch sử, báo cáo riêng thí nghiệm dùng thời tiết thực tế tương lai như giới hạn tham khảo, không coi là độ chính xác triển khai.

| Nhóm | Chỉ số cần báo cáo |
|---|---|
| Sai số độ sâu | MAE, RMSE, bias theo cm; riêng mẫu ngập, mẫu khô và từng hạn |
| Sự kiện | Sai số đỉnh ngập và thời điểm đạt đỉnh; kết quả từng sự kiện |
| Ngưỡng phục vụ router | Recall, precision, tỷ lệ bỏ sót và báo động sai tại các ngưỡng đang cấu hình trong M7 |
| Bất định | Độ phủ và độ rộng khoảng; pinball loss nếu dùng phân vị |
| Vận hành | Tỷ lệ có dự báo hợp lệ, tuổi dữ liệu, thời gian tạo snapshot, tỷ lệ fallback |
| Tích hợp | Số cạnh ngập thực tế bị bỏ sót trên tuyến và tỷ lệ loại cạnh không cần thiết, dựa trên nhãn độc lập |

Các mức 0,20/0,25/0,30/0,50 m trong báo cáo là giả định thiết kế của dự án; module dự báo không biến chúng thành bảo đảm an toàn cho phương tiện.

Mục tiêu nghiệm thu ban đầu để thảo luận: giảm ít nhất 10% MAE trên mẫu ngập so với baseline mạnh nhất đủ điều kiện, với mức bỏ sót không tăng ở mức báo động sai tương đương. Chốt mục tiêu và quy tắc chọn trên validation trước khi mở test; công bố số sự kiện/mẫu và bất định của phép so sánh. Nếu số sự kiện quá ít, kết luận “chưa đủ bằng chứng”, không chọn theo vài phần trăm chênh lệch.

Không đặt cam kết MAE tuyệt đối như 2–5 cm trước khi biết sai số cao độ và nhãn. Không để số lượng lớn mẫu khô che giấu hiệu năng kém trên ngập.

## 7. Hợp đồng đầu ra và tích hợp

```python
predict_depth(edge_ids, issued_at, valid_times) -> FloodPredictionBatch
```

Mỗi kết quả gồm:

```text
edge_id, issued_at, valid_time, lead_minutes
h_water_m                    # point estimate không âm; null nếu không đủ cơ sở
lower_m, upper_m              # nullable
interval_type                # calibrated_quantile / scenario / unavailable
status                       # OK / DEGRADED_DATA / UNCALIBRATED / NO_DATA
reason_codes, input_age_seconds, model_version, data_version, snapshot_id
```

- `H_water` độc lập loại xe. M7 áp dụng ngưỡng và chính sách sử dụng bất định sau đó.
- Baseline chưa hiệu chỉnh có thể xuất số với `UNCALIBRATED`; thiếu dữ liệu trọng yếu hoặc không biết mốc cao độ thì trả `NO_DATA` ở nhánh cần dữ liệu đó, không thay bằng 0.
- Dữ liệu trễ: fallback theo từng nguồn/hạn dự báo, giới hạn tuổi rõ ràng; nếu không đủ điều kiện thì từ chối dự báo. Router phải có chính sách xử lý cạnh chưa biết, không mặc định khô.
- M6 lưu snapshot nguyên tử có thời điểm hiệu lực; một truy vấn chỉ dùng một snapshot. TTL hết hạn là hết hiệu lực thông tin, không phải bằng chứng nước đã rút.
- Báo cáo cộng đồng gần thời điểm dự báo có thể hiệu chỉnh trạng thái. Nếu vẫn áp dụng `max(model, report)` theo thiết kế hiện tại, ghi đó là độ sâu dùng theo chính sách thận trọng và đánh giá riêng với độ sâu mô hình; không gọi giá trị max là trung vị thống kê.
- Không dùng cùng báo cáo làm đầu vào và nhãn kiểm chứng tại cùng thời điểm. Không áp dụng suy giảm mù quáng khi mưa/triều còn tăng.

## 8. Cấu trúc mã nguồn dự kiến

```text
src/capability_layer/hydromet/
    base.py                  # interface adapter và capability metadata
    tide_adapter.py          # hiện thực sau khi chọn nguồn
    rain_adapter.py
src/core_logic/flood/
    schemas.py
    preprocessing.py
    spatial_mapping.py
    features.py
    baseline.py
    tide_forecast.py          # chỉ cần nếu không có dự báo đầu vào phù hợp
    train.py
    predict.py
    service.py
src/validation_safety/flood_quality.py
configs/flood.yaml
tests/test_suite/test_flood_pipeline.py
tests/benchmark/flood_backtest.py
tests/evaluation_results/flood/
data/flood/{raw,processed,labels}/
models/flood/
```

Stack dự kiến: Python, pandas/numpy cho dữ liệu, một thư viện cây tăng cường cho mô hình, công cụ hình học phù hợp dữ liệu M2, pytest cho kiểm thử. Lưu dữ liệu dạng Parquet và metadata dạng JSON ở MVP; chỉ thêm cơ sở dữ liệu/dịch vụ nếu khối lượng hoặc tích hợp yêu cầu. Chốt và khóa phiên bản phụ thuộc khi triển khai, không cài thư viện trong bước lập kế hoạch.

Cấu hình chứa vùng, horizon, bước thời gian, ánh xạ nguồn, phép chuyển mốc cao độ, ngưỡng dữ liệu cũ và tham số mô hình. Khóa truy cập để ngoài mã nguồn; không đưa dữ liệu thô lớn/model artifacts vào Git mặc định.

## 9. Các bước thực hiện và điều kiện hoàn thành

Ước lượng dưới đây là ngày công, có thể thay đổi sau khảo sát; thời gian xin hoặc thu thập dữ liệu mới tính riêng.

| Bước | Công việc | Sản phẩm / điều kiện hoàn thành | Ước lượng |
|---|---|---|---|
| 1 | Cố định ranh giới nghiên cứu Bình Thạnh, chọn các đoạn đường ban đầu, định nghĩa target, horizon, schema và fixture | Một ví dụ input/output chạy được qua interface; thống nhất thế nào là nhãn hợp lệ | 1–2 ngày |
| 2 | Kiểm tra Weather/Marine API của Open-Meteo; khảo sát quan trắc mực nước địa phương, mưa và dữ liệu ngập | Bảng đánh giá nguồn, dữ liệu mẫu, kiểm tra mốc cao độ/đơn vị và độ phù hợp không gian; quyết định có đủ cơ sở dự báo độ sâu hay chỉ demo | 2–4 ngày |
| 3 | Viết adapter, lưu raw, chuẩn hóa và ánh xạ không gian | Dataset phiên bản đầu, báo cáo thiếu/trễ/sai đơn vị, chạy tải lại không tạo bản ghi trùng | 2–3 ngày |
| 4 | Cài B0/B1 và pipeline đặc trưng | Baseline tái lập được, báo cáo backtest đầu tiên; khóa thiết kế tập test | 2–3 ngày |
| 5 | Huấn luyện M1, hiệu chỉnh bất định nếu dữ liệu đủ | So sánh theo cùng sự kiện/hạn dự báo; chọn mô hình trên validation hoặc giữ baseline | 3–5 ngày |
| 6 | Tích hợp M5→M6→M7, xử lý fallback | Snapshot, đầu ra trạng thái rõ ràng, demo các tình huống khô/triều/mưa/mưa+triều/mất dữ liệu | 2–3 ngày |
| 7 | Chạy test cuối và đóng gói | Báo cáo lỗi, model/config/data version, hướng dẫn tái lập và giới hạn được đo | 1–2 ngày |

Tổng khung công việc: khoảng 13–22 ngày công sau khi có thể tiếp cận dữ liệu phù hợp. Nếu không có nhãn độ sâu, dừng nhánh huấn luyện hồi quy có giám sát và bàn giao baseline `UNCALIBRATED`, pipeline cùng kế hoạch thu nhãn; không bịa kết quả kiểm chứng.

Các kiểm thử bắt buộc khi triển khai:

- Quy đổi mm↔m, khoảng tích lũy mưa và mốc cao độ; từ chối cấu hình mốc không xác định.
- Tình huống nước tích từ bước trước, triều lên/xuống, chỉ mưa, chỉ triều, cả hai.
- Dữ liệu thiếu/trễ/trùng, parser thay đổi và feed lỗi; không chuyển missing thành khô.
- Kiểm tra không đọc dữ liệu sẵn có sau thời điểm phát hành trong backtest.
- Đầu ra không âm, khoảng dự báo có thứ tự, snapshot nhất quán và trạng thái hết hiệu lực.
- Kiểm thử xuyên suốt từ fixture đến chi phí cạnh; benchmark chất lượng trên dữ liệu thực độc lập với kiểm thử phần mềm.

## 10. Thứ tự ưu tiên

Bước tiếp theo cho Bình Thạnh: tìm một sự kiện ngập lịch sử có vị trí và thời gian đủ rõ; kiểm tra có thể ghép quan trắc triều, mưa và độ sâu ngập cho sự kiện đó hay không. Lưu nguồn và mức tin cậy cho từng giá trị. Một sự kiện chỉ dùng kiểm tra tính khả thi của pipeline dữ liệu, chưa đủ chứng minh chất lượng mô hình. Chọn trạm triều theo độ phù hợp thủy lực và metadata của nguồn, không chốt chỉ dựa trên khoảng cách.

Ưu tiên 1: định nghĩa đúng H_water, mốc cao độ và thu được nhãn ngập đáng tin cậy.

Ưu tiên 2: pipeline dữ liệu có thể tái lập, baseline và backtest không rò rỉ tương lai.

Ưu tiên 3: học phần sai số hoặc học độ sâu trực tiếp, so sánh để chọn bằng chứng tốt hơn.

Ưu tiên 4: khoảng bất định, tích hợp router, theo dõi chất lượng và tái huấn luyện khi có thêm sự kiện hoặc dữ liệu địa hình/thoát nước thay đổi.

Tài liệu dự án làm cơ sở: `docs/reports/Contents/multi-source-override-section.tex` và `docs/reports/Contents/3. initial_ct_formulation.tex`. Kế hoạch này đề xuất các bước triển khai; các thay đổi mô hình chỉ được đưa vào báo cáo chính sau khi nhóm chọn và kiểm chứng.
