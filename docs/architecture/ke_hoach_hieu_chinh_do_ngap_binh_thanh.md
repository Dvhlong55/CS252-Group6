# Kế hoạch hiệu chỉnh độ sâu ngập ở Bình Thạnh

**Mục tiêu:** dự báo mặt đường ngập bao nhiêu **cm**, tại đúng đoạn đường và thời điểm người dùng đi qua. Giữ B0 hiện tại làm mốc. Thử lần lượt việc sửa đầu vào mưa, đầu vào triều và cách tính nước đọng. Chọn phiên bản có sai số độ sâu thấp nhất trên những trận chưa dùng để chỉnh hệ số.

## 1. Dựng phép đo trước khi sửa công thức

- [x] Chạy lại 12 lượt mô phỏng của 9 ngày lịch sử từ thư mục gốc và lưu kết quả B0 làm mốc ([binh_thanh_b0_baseline.json](../../tests/evaluation_results/binh_thanh_b0_baseline.json)).

  ```powershell
  .\.venv\Scripts\python.exe -X utf8 tests/benchmark/replay_binh_thanh_storms.py
  ```

- [x] Bổ sung cho mỗi ghi nhận các trường: mã trận, đoạn đường hoặc tọa độ, thời gian địa phương, độ sâu thấp nhất và cao nhất (cm), nguồn và độ chính xác vị trí. Với nguồn ghi “đường đã khô”, dùng 0 cm tại giờ được ghi nhận. Với nguồn chỉ nói “ngập sâu”, chỉ chấm được việc phát hiện ngập ([binh_thanh_storm_inputs.json](../../tests/evaluation_results/binh_thanh_storm_inputs.json)).
- [x] Mở rộng bài chạy để xuất độ sâu từng đoạn mỗi 15 phút. Ghép đoạn và cửa sổ thời gian theo mô tả của nguồn **trước khi** xem kết quả. Hai chiều của cùng mặt đường chỉ tính một quan sát. Nếu nguồn chỉ rõ tên đường, hãy báo dải độ sâu dọc tuyến. Giá trị cực đại hữu ích để phát hiện một lần bỏ sót hoàn toàn, nhưng thiếu vị trí cụ thể để tính sai số tại điểm ([replay_binh_thanh_storms.py](../../tests/benchmark/replay_binh_thanh_storms.py), [binh_thanh_b0_15min.json](../../tests/evaluation_results/binh_thanh_b0_15min.json), [binh_thanh_b1_v4_15min.json](../../tests/evaluation_results/binh_thanh_b1_v4_15min.json)).

| Ca nên kiểm tra đầu tiên | Dấu hiệu cần tái hiện |
|---|---|
| Ung Văn Khiêm, 10/9/2026 | Báo ghi nhận khoảng 25 cm. B0 cho 0 cm trên cả 43 đoạn có hướng từ 17–20 giờ. Dùng ca này để tìm nguyên nhân bỏ sót mưa giờ tan tầm. |
| Trước The Manor, Nguyễn Hữu Cảnh, 20/5/2020 | Đoạn khoảng 300 m từng ngập 20–30 cm rồi khô khoảng 14 giờ. Chấm cả lúc ngập lẫn lúc khô. Gắn nhãn hạ tầng trước nâng cấp năm 2021 khi so với dữ liệu đường hiện nay. |
| Bình Quới, 30/9/2026 | Lúc 19 giờ, thay triều mô hình khoảng 1,30 m bằng đỉnh Phú An công bố 1,56 m làm độ sâu lớn nhất đổi từ 4,9 lên 31,0 cm. Đây là phép thử độ nhạy. Quan trắc tại đường hôm đó chỉ xác nhận có ngập. |

[Dữ liệu, cửa sổ thời gian và nguồn từng trận](../../tests/evaluation_results/binh_thanh_storm_inputs.json) · [Bài mô phỏng hiện có](../../tests/benchmark/replay_binh_thanh_storms.py)

## 2. Tìm nguyên nhân bằng cách thay từng đầu vào

| Lượt thử | Giữ cố định | Thay đổi và quyết định |
|---|---|---|
| **Mưa** | B0, triều, cao độ và thoát nước | So sánh mưa lưới gốc, mưa sau hiệu chỉnh hiện tại và mưa trạm theo giờ nếu có. Nếu cùng đoạn đường chỉ xuất hiện ngập khi dùng mưa trạm, ưu tiên sửa đầu vào mưa. |
| **Triều** | Cùng chuỗi mưa và cùng đoạn đường | Tại Bình Quới, so sánh triều điều hòa với số đọc Phú An cùng giờ, sau khi kiểm tra hệ cao độ. Với dự báo tương lai, thử cập nhật mô hình triều bằng số đọc gần nhất đã có tại thời điểm phát dự báo. |
| **Nước đọng** | Cùng mưa, triều, cao độ và tham số | Chạy B0 và B1 trên cùng bước 15 phút cho tất cả các trận. Nếu B1 theo được cả lúc nước dâng và lúc rút tốt hơn, giữ B1 làm ứng viên. |

**Sửa mưa trước nếu mô hình bỏ sót trận.** Cấu hình hiện tại có thể nhân lượng mưa Open-Meteo tới 8 lần. Với trận tháng 11/2018, tổng sau hiệu chỉnh là 634,3 mm so với 364,5 mm đo được. Tháng 8/2020, kết quả chỉ đạt 7,8 mm so với 199,5 mm. Hãy thử phương án đơn giản nhất trước: giảm hoặc tắt hệ số tăng cường, rồi chấm lại **độ sâu** theo từng trận. Khi có chuỗi mưa trạm hoặc radar theo giờ, kiểm tra cả sai lệch giờ đạt đỉnh. Nếu chỉ biết tổng mưa cả trận, dùng tổng đó để kiểm tra lượng mưa tích lũy. Tự chia đều tổng trận thành từng giờ có thể tạo ra một đỉnh ngập giả.

[Cấu hình Bình Thạnh](../../configs/areas/binh_thanh_m2.json) · [Hàm hiệu chỉnh mưa](../../src/flood_predictor/rain_bias.py) · [Hàm cập nhật triều từ số đọc trạm](../../src/flood_predictor/future_forecast.py)

## 3. Chỉnh công thức ngập với ít tham số nhất

B0 tính phần ngập do triều rồi cộng lượng mưa dư trong cửa sổ một giờ. B1 đã có hàm `simulate_ponding_state` giữ lượng nước đọng từ bước trước. Với bước 15 phút, có thể đọc công thức B1 như sau:

```text
dư_mm = mưa_trong_bước_mm − công_suất_thoát_hiệu_dụng_mm_mỗi_giờ × 0,25
nước_đọng_mới_m = max(0, nước_đọng_cũ_m + hệ_số_gom_nước × dư_mm × k / 1000)
độ_ngập_cm = 100 × (phần_ngập_do_triều_m + nước_đọng_mới_m)
```

Khi nước tích thêm, `k = 1`. Khi nước rút, `k = recession_scale`. Chạy B1 mặc định trước, với bước 15 phút và 3 giờ mưa trước thời điểm tính. Nếu hiện trường còn ngập sau một trận kéo dài, thử dùng thêm lịch sử mưa thực có sẵn để kiểm tra tác động của việc khởi tạo lượng nước đọng bằng 0.

| Nếu mô hình… | Thay đổi nên thử |
|---|---|
| Báo khô dù mưa tại chỗ đúng giờ và đường đã ngập | Kiểm tra ngưỡng thoát hiệu dụng. Bắt đầu từ `defaults.drainage_capacity_mm_h` hiện là 27,5 mm/h. Ghi lại công suất thực mà hàm trả về vì mưa lớn và triều có thể làm giá trị này giảm. |
| Bắt đầu ngập đúng lúc nhưng đỉnh thường quá cao hoặc quá thấp | Thử một hệ số nhân chung lên `topographic_runoff_ratio` của các đoạn. Cấu hình đang bật `use_edge_runoff_ratio`, nên chỉ đổi giá trị mặc định 5,0 có thể không tác động tới đoạn đang chấm. |
| Đạt đỉnh gần đúng nhưng rút quá nhanh hoặc quá chậm | Thử `recession_scale` trong B1. Giảm hệ số để nước rút chậm hơn, tăng để nước rút nhanh hơn. Nếu thử nghiệm có lợi, truyền cùng tham số qua cả nhánh dự báo từng đoạn và nhánh tính hàng loạt. |

Mỗi lượt chỉ đổi một nhóm tham số. Nếu sai lệch tập trung ở một đường, kiểm tra cao độ mặt đường, mốc triều và tình trạng cống của đường đó trước khi đổi hệ số toàn Bình Thạnh. [Công thức B0/B1](../../src/flood_predictor/water_depth.py) · [Chọn tham số thực tế cho từng đoạn](../../src/flood_predictor/response_groups.py)

## 4. Quyết định giữ phiên bản nào

1. **Chấm bằng cm.** Với điểm có số đo, dùng sai số tuyệt đối. Với khoảng quan sát `[L, U]`, dùng `max(L − dự_báo, 0, dự_báo − U)`. Ví dụ: dự báo 0 cm khi thực tế 20–30 cm bị tính sai 20 cm. Báo riêng kết quả cho số đo điểm và cho khoảng ước lượng từ báo chí.
2. **Chia theo trận.** Khi dữ liệu còn ít, lần lượt giữ nguyên một trận để kiểm tra và chọn hệ số bằng các trận còn lại. Mọi đoạn đường và mọi bản dự báo của cùng trận phải ở cùng phía. Tính sai số trung bình trong từng trận rồi lấy trung bình các trận để đường có nhiều đoạn không lấn át kết quả.
3. **Kiểm tra cả bỏ sót lẫn báo ngập nhầm.** Đếm số lần mô hình cho dưới 5 cm ở nơi ghi nhận từ 20 cm trở lên, và số lần báo từ 5 cm ở nơi được xác nhận khô. Đây là ngưỡng làm việc đề xuất cho bài đánh giá. Ghi thêm sai số giờ đạt đỉnh hoặc giờ rút khi nguồn có mốc thời gian.
4. **Chọn mô hình đơn giản nhất đạt kết quả tốt.** Ưu tiên sai số độ sâu thấp hơn trên các trận giữ lại, đồng thời xem riêng hai loại lỗi trên. Với ứng dụng thực tế, chạy lại bằng đúng bản mưa và số đọc triều có sẵn lúc phát dự báo. Nếu cải thiện chỉ xuất hiện khi dùng dữ liệu biết sau trận, giữ phương án đó cho hồi cứu và tiếp tục dùng B0 làm mốc dự báo.

Việc đầu tiên nên làm là thêm hai nhãn **“ngập 20–30 cm lúc trưa”** và **“khô khoảng 14 giờ”** ở The Manor vào bài chấm. Cặp quan sát này giúp phát hiện ngay một thay đổi hệ số có thể làm đúng đỉnh ngập nhưng sai thời gian nước rút.

---

**Trạng thái triển khai (đã hoàn tất):** xem tổng hợp số liệu, thí nghiệm tách đầu vào, đánh giá chéo bỏ từng trận (LOEO CV) và cấu hình B1 v4 được chọn tại [Báo cáo hiệu chỉnh Bình Thạnh](../../tests/evaluation_results/binh_thanh_calibration_summary.md) · [Kịch bản chạy thí nghiệm](../../tests/benchmark/calibrate_binh_thanh_depth.py) · [Dữ liệu kết quả thí nghiệm](../../tests/evaluation_results/binh_thanh_calibration_experiments.json).
