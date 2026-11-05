# Triều tương đối DataSuds — sông Sài Gòn, 2022

Đã tải nguồn [DataSuds DOI 10.23708/NKQDNB](https://doi.org/10.23708/NKQDNB), phiên bản 1.1, và tạo mô hình UTide cho **HOBO3** và **HOBO2**. HOBO3 được chọn làm chuỗi nghiên cứu chính vì gần vùng Bình Thạnh của dự án hơn theo tọa độ công bố; đây không phải trạm Phú An và chưa có phép truyền triều từ HOBO3 sang toàn vùng.

Nguồn: Rodrigues Do Amaral, Francisco; Nguyen, Trung Tin; Gratiot, Nicolas; Pellarin, Thierry (2023). *High-resolution water level and discharge measurements from the Saigon-Dong Nai estuary system, Vietnam, 2022*, DataSuds. Giấy phép CC BY 4.0 theo mục Terms của kho. Bài mô tả: [Data in Brief 48, 109147](https://pmc.ncbi.nlm.nih.gov/articles/PMC10148087/).

## Dữ liệu thực tế đã kiểm tra

| Trạm | Tọa độ | Khoảng có giá trị, UTC+7 | Tổng dòng / hợp lệ / trống | Bước phổ biến |
|---|---|---|---|---|
| HOBO3 | 10.829748, 106.709833 | 24/10/2022 15:15 – 14/12/2022 11:45 | 4.893 / 4.882 / 11 | 15 phút |
| HOBO2 | 10.869837, 106.699607 | 21/10/2022 12:30 – 14/12/2022 11:45 | 5.188 / 5.179 / 9 | 15 phút |

Múi giờ được xác nhận ngay trong header TAB: `Date Time, GMT+07:00`; đơn vị từ `Water Level, meters`. CSV xuất có cả UTC và giờ địa phương. Một số mốc lệch nhịp 15 phút trong nguồn được giữ nguyên; không làm tròn, nội suy thêm hoặc đổi ô trống thành 0. Chỉ dòng có giá trị được dùng khi fit. Các khoảng thiếu giữa hai giá trị hợp lệ của hai trạm đều dưới 3 giờ.

25.633 dòng là tệp Củ Chi, có bước phổ biến 5 phút và khoảng ngày rộng hơn. Không dùng số dòng hoặc thời gian bao phủ trong mô tả chung thay cho kiểm tra từng tệp.

README gốc, trang 5, nêu ba thao tác hậu xử lý: chỉnh các khoảng cảm biến ra khỏi nước bằng nội suy bậc hai, trừ trung bình từng đợt đặt máy, rồi trừ trung bình toàn kỳ tại từng trạm. TAB không có cờ nhận diện riêng từng mẫu nội suy. Vì vậy `kind=observed` trong CSV đi cùng trường `processing` mô tả dữ liệu quan trắc đã hậu xử lý; không phải toàn bộ đều là số đo thô độc lập.

## Chạy lại

```powershell
# Tải lại từ kho công khai, fit hai trạm, xuất thêm chuỗi giờ năm 2026.
.venv\Scripts\python.exe -m src.flood_predictor.datasuds_tide --download --export-year 2026

# Dùng các tệp đã tải, không cần mạng.
.venv\Scripts\python.exe -m src.flood_predictor.datasuds_tide --export-year 2026
```

Kết quả nằm trong `data/flood/datasuds/NKQDNB/` (được Git bỏ qua):

- `raw/`: metadata DataSuds, README gốc, citation, các TAB và manifest checksum. Lần tải ban đầu còn lưu pre/post của năm trạm sông Sài Gòn để đối chiếu; lệnh trên chỉ cần post của HOBO2/HOBO3.
- `HOBO3/observations.csv`, `HOBO2/observations.csv`: đủ dòng nguồn, giữ giá trị thiếu.
- `fit_samples.csv`: chỉ các giá trị hợp lệ, đã chuyển múi giờ.
- `model.json`: UTide M2/S2/K1/O1 fit toàn chuỗi, kèm tên trạm, mốc tương đối, nguồn và metadata.
- `reconstruction.csv`: mô hình và số quan trắc trong khoảng năm 2022.
- `validation_train.csv`, `validation_model.json`, `holdout_comparison.csv`: fit 40 ngày đầu, so sánh phần cuối chưa dùng để fit.
- `tide_2026_hourly.csv`: 8.760 mốc giờ theo năm địa phương UTC+7, biểu diễn bằng timestamp UTC; **dự đoán thiên văn tương đối chưa được kiểm định cho năm 2026**.
- `manifest.json`: số dòng, thiếu dữ liệu, bước thời gian, checksum và sai số.

Xuất theo phút cho năm khác dùng model đã tạo:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.harmonic_tide export --model data/flood/datasuds/NKQDNB/HOBO3/model.json --start 2027-01-01T00:00:00+07:00 --end 2028-01-01T00:00:00+07:00 --step-minutes 1 --output data/flood/datasuds/NKQDNB/HOBO3/tide_2027_minute.csv
```

## Sai số và cách ghép với mưa

Kiểm tra theo thứ tự thời gian cho RMSE khoảng **0,221 m tại HOBO3** và **0,229 m tại HOBO2**. Các số chính xác và phạm vi kiểm tra nằm trong manifest. Vì bên cung cấp đã chuẩn hóa/nội suy trước khi chia train/test, đây chỉ là kiểm tra trên chuỗi hậu xử lý, chưa phải kiểm định độc lập trên số đo thô, trạm khác hay năm khác. Model cuối fit lại toàn bộ dữ liệu. `available_at` là lúc tạo model hiện tại; không được dùng model này như bản dự báo đã có từ năm 2022.

Sau khi xác thực GEE, có thể ghép với mưa lịch sử tại tọa độ HOBO3:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor --start 2022-11-01 --end 2022-11-07 --latitude 10.829748 --longitude 106.709833 --rain-source gee-gsmap --tide-source harmonic --tide-model data/flood/datasuds/NKQDNB/HOBO3/model.json
```

Cột `tide_level_m` trong lần ghép này là mực triều **mô hình**, không phải cột thực đo; dùng `observations.csv` để lấy chuỗi quan trắc hậu xử lý. Hệ thống không tự đổi mốc tương đối sang Hòn Dấu/EGM2008 hay gán dữ liệu thành Phú An.

**Model HOBO gốc chưa dùng được để tính độ sâu ngập tuyệt đối.** Offset Phú An `+0,89 m` không áp dụng trực tiếp cho chuỗi đã trừ trung bình. CLI toàn vùng vẫn từ chối model HOBO tương đối. Đã bổ sung [hiệu chỉnh HOBO3 → Phú An bằng cực trị thực đo](TIDE_TRANSFER_GUIDE.md); model đã hiệu chỉnh chỉ được dùng trong chế độ kịch bản mốc giả định, chưa xác minh EGM2008.
