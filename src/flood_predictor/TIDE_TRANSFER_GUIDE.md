# Hiệu chỉnh HOBO3 sang Phú An và kịch bản EGM2008

Đã hiệu chỉnh bằng cực trị **thực đo** trong bản tin của Đài KTTV khu vực Nam Bộ,
lưu tại cổng Phòng chống lụt bão TP.HCM. Không dùng các hàng dự báo trong bản tin.
Ví dụ nguồn: [bản tin 25/11/2022](https://phongchonglutbaotphcm.gov.vn/phocadownload/2022/11-2022/Ban%20tin%20ngay%2025-11-2022.pdf).

## Công thức đang áp dụng

`H_PhuAn(t) = 0.31516920405212157 + 1.2899450931487515 * T_HOBO3(t)` (m).

Đây là hồi quy affine giữa hai trạm, không phải phép biến đổi mốc trắc địa.
`T_HOBO3` phải là model **validation_model.json**, fit 40 ngày đầu của chuỗi
DataSuds; không thay bằng model fit toàn bộ chuỗi rồi giữ nguyên hệ số này.
Không thêm độ trễ: cực trị thưa chưa đủ kiểm chứng pha hay đường cong giữa các cực trị.
Latitude dùng cho hiệu chỉnh thiên văn vẫn là latitude của HOBO3.

Đã tải 37/51 bản tin thử truy cập (25/10–14/12/2022); 14 đường dẫn trả 404.
Một bản tin 21/11 bị loại do thời gian `17,3` không rõ định dạng; không tự sửa số đo.
36 bản tin còn lại cho 136 cực trị hợp lệ; 134 nằm trong phạm vi HOBO3.
109 cực trị đến 03/12/2022 08:00 UTC dùng hiệu chỉnh, 25 cực trị về sau dùng kiểm tra.

| Kiểm tra | RMSE |
|---|---:|
| Khớp 109 cực trị | 0.17648 m |
| Kiểm tra 25 cực trị về sau | 0.25891 m |
| Chỉ hiệu chỉnh offset, cùng tập kiểm tra | 0.29775 m |

Bias trên tập kiểm tra là -0.11647 m (dự báo thấp hơn thực đo trung bình).
Đây không phải sai số được bảo đảm cho từng giờ hoặc năm 2026. Chuỗi HOBO đã
được nhà cung cấp chuẩn hóa trên cả đợt đo trước khi chia tập; kiểm tra chưa hoàn
toàn độc lập từ dữ liệu thô. Chưa có kiểm chứng truyền mực nước vào từng đường Bình Thạnh.

## EGM2008 vẫn là giả định

Giữ offset `+0.89 m` của cấu hình M2 hiện có **chỉ trong chế độ kịch bản**:

`H_assumed_EGM2008(t) = 1.2051692040521216 + 1.2899450931487515 * T_HOBO3(t)`.

[Nghiên cứu VIGAC2014](https://jgac.vn/index.php/journal/article/view/197) nêu
H0=0.890 m của quasigeoid Hòn Dấu. Thông tin đó chưa xác nhận mốc bản tin Phú An
hay độ lệch cục bộ tới EGM2008. Bản tin chỉ ghi rõ mốc hải đồ cho Vũng Tàu.
Do đó **chưa tìm được hệ số chuyển EGM2008 đã kiểm chứng tại Phú An**.
Không đổi nhãn model thành EGM2008; `absolute_datum_verified=false` vẫn giữ nguyên.
Snapshot kịch bản có `routing_ready=false`; chế độ yêu cầu mốc xác minh vẫn từ chối model.

## Tệp và chạy lại

Tệp cục bộ trong `data/flood/phu_an_2022/`:

- `downloads.json`, các PDF: nguồn tải và lỗi 404.
- `observed.csv`: số đo đã tách, có URL, SHA256 và thời điểm phát hành từng bản tin.
- `parse_errors.json`: bản tin không đọc được chắc chắn.
- `calibrated/calibration.json`: hệ số, phạm vi, sai số và nguồn.
- `calibrated/model.json`: model đã nhân biên độ và đổi thành phần trung bình; tương đương chính xác công thức affine không độ trễ.
- `calibrated/comparison.csv`: kiểm tra từng cực trị.
- `calibrated/tide_2026_hourly.csv`: 8.760 giờ theo mốc trạm chưa xác định.
- `calibrated/tide_2026_assumed_egm2008.csv`: thêm cột cao độ giả định, offset và nhãn `UNVERIFIED_SCENARIO`.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.calibrate_tide_transfer --base-model data/flood/datasuds/NKQDNB/HOBO3/validation_model.json --observations data/flood/phu_an_2022/observed.csv --validation-end 2022-12-14T04:45:00+00:00 --output data/flood/phu_an_2022/calibrated --export-year 2026 --scenario-offset-m 0.89
```

Để tách lại số đo từ PDF đã lưu, thay `--observations ...` bằng
`--bulletin-manifest data/flood/phu_an_2022/downloads.json`. Chạy từ gốc repo.
`available_at` là lúc tạo model hiện tại, không giả làm dự báo đã phát hành năm 2022.

Áp dụng model vào phép tính toàn vùng sau khi hoàn tất xác thực GEE:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --road-source m2 --at 2022-11-24T18:00:00+07:00 --gee-project teak-citadel-513715-b0 --tide-source harmonic --tide-model data/flood/phu_an_2022/calibrated/model.json --allow-assumed-tide-datum
```

Luồng này cộng offset cấu hình **một lần**, sau khi UTide đã trả mực nước Phú An.
Không đưa cột `assumed_egm2008_level_m` trở lại làm đầu vào Phú An để tránh cộng hai lần.
Mưa thiếu vẫn trả NO_DATA; không thay bằng 0. Model HOBO3 tương đối chưa hiệu chỉnh
vẫn bị chặn trong phép tính ngập, kể cả khi bật chế độ kịch bản.
