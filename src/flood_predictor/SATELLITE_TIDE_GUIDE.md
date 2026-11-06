# Mưa GEE và triều điều hòa UTide

Đã tích hợp nguồn quan trắc mở **DataSuds HOBO3/HOBO2** và tạo model triều tương đối: xem [hướng dẫn và kết quả DataSuds](DATASUDS_GUIDE.md). Nguồn này chưa thay thế mực nước tuyệt đối Phú An trong tính ngập.

CLI thu thập lịch sử và CLI toàn vùng mặc định dùng **GSMaP qua Google Earth Engine** cùng **mô hình UTide của trạm**. Có thể chọn IMERG để đối chiếu. Luồng mới cần hai đầu vào chưa được cung cấp trong repository: Cloud project đã được cấp quyền Earth Engine và chuỗi mực nước thực đo đủ để fit mô hình. Không có sẵn hằng số thực Phú An/Nhà Bè/Vũng Tàu, và chương trình không sinh hằng số giả để lấp chỗ trống.

## 1. Chuẩn bị Earth Engine

Tạo hoặc chọn Cloud project, bật Earth Engine API, đăng ký mục đích sử dụng và hoàn tất xác minh khi được yêu cầu theo [hướng dẫn cấp quyền](https://developers.google.com/earth-engine/guides/access). Với đồ án học thuật đủ điều kiện, chọn hình thức phi thương mại phù hợp. Dịch vụ vẫn có [hạn mức request/tài nguyên](https://developers.google.com/earth-engine/guides/usage) và [quota tính toán theo cấp phi thương mại](https://developers.google.com/earth-engine/guides/noncommercial_tiers); không coi tài khoản miễn phí là không giới hạn.

Chạy các lệnh sau tại thư mục gốc repository trong PowerShell. Bỏ bước tạo `.venv` nếu đã có môi trường này.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\earthengine.exe authenticate
$env:GEE_PROJECT = 'YOUR_PROJECT_ID'
```

Thay `YOUR_PROJECT_ID` bằng **Project ID** thật. Lệnh `authenticate` mở luồng đăng nhập để bạn cấp quyền; không đưa token vào mã nguồn hoặc Git. Biến môi trường trên có hiệu lực trong cửa sổ PowerShell hiện tại. Có thể truyền `--gee-project YOUR_PROJECT_ID` cho mỗi lệnh thay cho biến môi trường. Adapter chỉ gọi `ee.Initialize(project=...)` bằng thông tin xác thực đã có, không tự bật đăng nhập khi chạy tải dữ liệu. Xem [xác thực Python/CLI](https://developers.google.com/earth-engine/guides/auth).

## 2. Chuẩn bị dữ liệu mực nước và fit một lần

Có thể lưu Project ID riêng cho máy trong `configs/earth_engine.local.json` theo dạng `{"project_id": "YOUR_PROJECT_ID"}`. Tệp này được bỏ qua bởi Git. Thứ tự ưu tiên: `--gee-project`, biến môi trường `GEE_PROJECT`, rồi tệp cấu hình cục bộ. Cấu hình Project ID không thay thế bước đăng nhập Earth Engine.

Cần chuỗi **mực nước thực đo tại cùng trạm, cùng mốc cao độ**, không phải vài đỉnh/chân triều trích từ bản tin ngày. CSV cho lệnh `fit` có các cột sau:

| Cột | Yêu cầu |
|---|---|
| `time_utc` | Thời gian ISO có múi giờ, ví dụ dạng `YYYY-MM-DDTHH:MM:SS+00:00`; có thể dùng `+07:00` và chương trình đổi về UTC |
| `water_level_m` | Số thực đơn vị mét theo mốc cao độ được khai báo |
| `station`, `vertical_datum` | Không bắt buộc; nếu có phải phù hợp thông tin truyền vào khi fit |

Nguồn của cả chuỗi được khai báo bằng `--source` và lưu trong model. Các cột khác như `source_url` không được dùng để tự suy ra nguồn hoặc kiểm chứng chuỗi.

Adapter yêu cầu chuỗi trải ít nhất **30 ngày**, không trùng timestamp, không có số không hữu hạn và không có khoảng trống quá **3 giờ**. Các điều kiện này là kiểm tra đầu vào của phần mềm, chưa chứng minh đủ chất lượng dự báo. Lệnh từ chối dữ liệu `kind` khác `observed` và bảng cực trị `event_type`. Không đổi tên cột của CSV cực trị KTTV để lách kiểm tra. Chuỗi dài hơn và kiểm định trên giai đoạn thực đo giữ riêng sẽ giúp đánh giá sai số địa phương. [NOAA giải thích việc phân tích hằng số tại trạm](https://tidesandcurrents.noaa.gov/about_harmonic_constituents.html).

Ví dụ sau yêu cầu nhập vĩ độ và mốc cao độ từ hồ sơ **trạm Phú An thực sự cung cấp chuỗi mẫu**. Thay đường dẫn mẫu và mô tả nguồn bằng dữ liệu của bạn.

```powershell
$stationLatitude = [double](Read-Host 'Vi do tram Phu An theo ho so tram')
$stationDatum = Read-Host 'Ten moc cao do cua chuoi muc nuoc'
.venv\Scripts\python.exe -m src.flood_predictor.harmonic_tide fit --samples data/flood/stations/phu_an_samples.csv --station 'Phu An' --latitude $stationLatitude --vertical-datum $stationDatum --source 'Don vi cung cap, ma tram va phien ban du lieu' --output data/flood/models/phu_an.json
```

Model lưu hệ số do [UTide `solve`](https://github.com/wesleybowman/UTide) ước lượng cho `M2`, `S2`, `K1`, `O1`, mốc cao độ, giai đoạn mẫu, nguồn và thời điểm khả dụng. Mô hình bật hiệu chỉnh nút quỹ đạo, dùng pha Greenwich và không ngoại suy xu thế tuyến tính. Đây là mô hình bốn thành phần ban đầu; không khẳng định bốn thành phần mô tả đầy đủ thủy triều sông Sài Gòn.

Mặc định `available_at` là lúc fit. Chỉ dùng `--available-at` khi có bằng chứng model tương ứng đã tồn tại tại thời điểm đó; không đặt lùi ngày để tạo backtest giả. Thời điểm này không được trước cuối chuỗi fit. Nếu chỉ có bảng biên độ/pha ngoài hệ UTide, hiện cần chuyển đổi và kiểm chứng đúng quy ước pha, epoch, mốc nước và đơn vị trước khi sử dụng; CLI chưa nhập trực tiếp bảng hằng số bất kỳ. Chưa tích hợp tải lưới FES/pyTMD.

## 3. Tải lịch sử mưa và ghép triều

Sau hai bước thiết lập, chạy GSMaP + UTide:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor --start 2025-10-01 --end 2025-10-07 --rain-source gee-gsmap --tide-source harmonic --tide-model data/flood/models/phu_an.json
```

Để đối chiếu với IMERG, chạy một lần riêng:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor --start 2025-10-01 --end 2025-10-07 --rain-source gee-imerg --tide-source harmonic --tide-model data/flood/models/phu_an.json
```

`--start`/`--end` là ngày UTC, bao gồm cả hai đầu; ngày kết thúc phải trước hôm nay UTC. Mỗi lần chạy tạo thư mục riêng trong `data/flood/history/`. `hourly.csv` giữ tổng mưa giờ, mực triều mô hình và trạng thái thiếu; `raw/` giữ phản hồi/model, `manifest.json` giữ nguồn và thời điểm tải. Triều điều hòa nằm ở cột `tide_level_m`, không gắn nhãn thực đo hoặc global MSL. Không cần chọn lại địa điểm triều bằng tọa độ mưa: vị trí triều thuộc model trạm.

Với CSV Phú An thực đo đã có, có thể dùng mưa GEE ngay mà chưa fit triều:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor --start 2026-02-20 --end 2026-02-21 --rain-source gee-gsmap --tide-source phu-an-csv --phu-an-csv data/flood/stations/phu_an_observed.csv
```

Các cực trị CSV chỉ ghép đúng giờ; chuỗi giờ có thể thiếu nhiều giá trị. Đây là lựa chọn dữ liệu khác, không tự coi cực trị là chuỗi quan trắc đều. Nếu không khai báo `--tide-source`, riêng cờ `--phu-an-csv` cũng chọn nguồn CSV; nếu không có cờ này, CLI yêu cầu model điều hòa.

## 4. Tính toàn vùng và xuất một năm triều

Tính vùng Bình Thạnh tại thời điểm lịch sử:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --road-source m2 --at 2026-02-21T07:00:00+07:00 --rain-source gee-gsmap --tide-source harmonic --tide-model data/flood/models/phu_an.json
```

Lệnh vùng chỉ nhận model **Phú An**, vì cấu hình truyền triều đang là `identity`. Không dùng model Vũng Tàu hoặc Nhà Bè như mực nước Bình Thạnh nếu chưa có phép truyền trạm được kiểm chứng. Mốc cao độ model phải được đối chiếu với cao độ M2; xem [quy tắc mốc cao độ và các kịch bản trong AREA_GUIDE](AREA_GUIDE.md).

Nếu dùng triều điều hòa với bảng dự báo, chỉ báo mưa kèm triều cao còn yêu cầu `phu_an_alert_vertical_datum` trong cấu hình vùng trùng `vertical_datum` của model. Nếu chưa xác minh mốc của ngưỡng `phu_an_alert_level_m`, chỉ báo để trống với lý do `UNVERIFIED_ALERT_DATUM`.

Xuất riêng một năm triều tại trạm, hoàn toàn cục bộ sau khi có model:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.harmonic_tide export --model data/flood/models/phu_an.json --start 2027-01-01T00:00:00+07:00 --end 2028-01-01T00:00:00+07:00 --step-minutes 60 --output data/flood/tides/phu_an_2027_hourly.csv
```

`--end` của **export triều** là mốc loại trừ, khác ngày cuối bao gồm của CLI lịch sử. Đổi `--step-minutes 1` để lấy bước một phút; đây vẫn là đường cong cùng model, không tạo thêm quan trắc. Lệnh export dùng được với model trạm khác. Có thể truyền `--as-of` để kiểm tra model và toàn bộ dữ liệu fit đã khả dụng trước mốc dự báo. Không cần request API triều để tái dựng; thời gian tính và bộ nhớ vẫn phụ thuộc số mốc xuất.

## Đơn vị, chất lượng và giới hạn

| Nguồn | Collection / trường | Bước gốc | Phép đổi sang lượng mưa |
|---|---|---|---|
| GSMaP V8 | `JAXA/GPM_L3/GSMaP/v8/operational` / `hourlyPrecipRateGC` | 1 giờ | `rate × 1 giờ` |
| IMERG V07 | `NASA/GPM_L3/IMERG_V07` / `precipitation` | 30 phút | `rate × 0.5 giờ` mỗi mẫu |

Cả hai trường là **mm/h**, không phải tổng mm sẵn có cho mọi bước. Ví dụ IMERG có hai nửa giờ 12 và 8 mm/h thì tổng giờ là **10 mm**. Timestamp ảnh được dùng làm đầu khoảng; CSV đầu ra dùng cuối giờ tích lũy. Cửa sổ cắt một phần khoảng nguồn giả định cường độ đều trong khoảng đó. Thiếu bất kỳ khoảng/giá trị cần dùng thì kết quả thiếu, không biến thành mưa 0.

Hai nguồn có lưới khoảng 0.1°, không phải dữ liệu ở độ phân giải từng đường. Có độ trễ công bố và bản tạm có thể được thay bằng bản cập nhật; không dùng chúng làm mưa tương lai hoặc bằng chứng dữ liệu đã sẵn có tại thời điểm ảnh. Raw JSON giữ trạng thái sản phẩm. Với GSMaP, `gaugeQualityInfo=0` ở sản phẩm tạm cho biết chưa hiệu chỉnh trạm tại pixel; tên band không đảm bảo mọi mẫu gần hiện tại đã được hiệu chỉnh. [GSMaP V8 catalog](https://developers.google.com/earth-engine/datasets/catalog/JAXA_GPM_L3_GSMaP_v8_operational).

Catalog IMERG V07 hiện ghi không có sản phẩm `permanent` sau **30/09/2025** do chuyển đổi sang V8. Kiểm tra metadata và catalog tại thời điểm tải thay vì coi mọi mẫu là sản phẩm Final. [IMERG V07 catalog](https://developers.google.com/earth-engine/datasets/catalog/NASA_GPM_L3_IMERG_V07).

Triều điều hòa tái dựng phần tuần hoàn thiên văn theo dữ liệu đã fit. Mực nước thực còn chịu nước dâng do bão, gió, áp suất, dòng chảy sông và thay đổi địa hình/công trình. Fit được hoặc xuất đủ một năm không đồng nghĩa dự báo chính xác suốt năm. Cần kiểm định với số thực đo giữ riêng và xác minh mốc cao độ trước khi diễn giải độ sâu ngập. Đầu ra B0 tiếp tục có trạng thái `UNCALIBRATED`.

## Chạy lại các nguồn cũ

Không có fallback tự động sang Open-Meteo. Chọn nguồn cũ một cách tường minh nếu cần so sánh:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor --start 2025-10-01 --end 2025-10-07 --rain-source open-meteo --tide-source open-meteo
.venv\Scripts\python.exe -m src.flood_predictor.area --at 2026-02-21T07:00:00+07:00 --rain-source open-meteo --tide-source phu-an-csv --phu-an-csv data/flood/stations/phu_an_observed.csv
```

GSMaP/IMERG chỉ được chấp nhận ở `historical_reconstruction`. Với `forecast`, vẫn cần nguồn mưa dự báo tường minh cùng bản lưu có `available_at <= as_of`; có thể thay phần triều CSV bằng `--tide-source harmonic --tide-model ...`. Xem các lệnh dự báo tại [AREA_GUIDE](AREA_GUIDE.md).
