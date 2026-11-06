# Phân tích các hạn chế và sai số của mô hình dự báo H_telemetry (M5)

Tài liệu này tổng hợp và phân tích toàn diện các điểm hạn chế, nguồn gốc sai số khiến giá trị độ sâu ngập tính toán $H_{\text{telemetry}}$ (hoặc $H_{\text{water}}$) trong module M5 hiện tại có xu hướng **thấp hơn nhiều so với thực tế ngập ngoài đường** tại quận Bình Thạnh, TP.HCM. Đồng thời, tài liệu đề xuất giải pháp kiến trúc và lộ trình kỹ thuật để nâng cấp mô hình.

---

## 1. Tổng quan công thức hiện tại của M5 (Baseline B0)

Theo tài liệu thiết kế [`m5_telemetry_design.md`](m5_telemetry_design.md) và mã nguồn thực thi tại [`water_depth.py`](../../src/flood_predictor/water_depth.py), độ sâu ngập trên từng phân đoạn cạnh đường $p$ thuộc ô lưới $z$ tại thời điểm $t_0$ được tính theo công thức:

$$H_{\text{tide}}(p, t_0) = I_{\text{basin}}(e) \times \max\bigl(0,\, H_{\text{PhuAn}}(t_0) + \text{offset} - z_{\text{road}}(e)\bigr)$$

$$H_{\text{rain}}(p, t_0) = \frac{\max\bigl(0,\, P_z(t_0 - \Delta t, t_0] - C_{\text{drain}}(p) \times \Delta t\bigr)}{1000}$$

$$H_{\text{telemetry}}(e, t_0) = \max_p \bigl(H_{\text{tide}}(p, t_0) + H_{\text{rain}}(p, t_0)\bigr)$$

Trong đó:
* $H_{\text{PhuAn}}(t_0)$ [m]: Mực nước triều nội suy từ trạm Phú An.
* $\text{offset}$ [m]: Độ lệch mốc cao độ giữa trạm Phú An và Geoid EGM2008 (mặc định $+0{,}89\text{ m}$ theo kịch bản VIGAC2014 trong `configs/areas/binh_thanh_m2.json`).
* $z_{\text{road}}(e)$ [m]: Cao độ mặt đường lấy từ mô hình số độ cao bề mặt FABDEM V1-2.
* $I_{\text{basin}}(e) \in \{0, 1\}$: Mặt nạ liên thông thủy lực ven sông/kênh.
* $P_z$ [mm]: Tổng lượng giáng thủy trong cửa sổ $\Delta t$ (mặc định $\Delta t = 1\text{ h}$).
* $C_{\text{drain}}$ [mm/h]: Khả năng tiêu thoát nước danh định (mặc định $0\text{ mm/h}$ ở trạng thái `UNCALIBRATED`).

---

## 2. Các hạn chế cốt lõi về mô hình vật lý & thủy văn

### 2.1. Bỏ qua hoàn toàn hệ số tập trung dòng chảy lưu vực (Runoff Accumulation)
* **Vấn đề cốt lõi:** Phép chia cho 1000 trong $H_{\text{rain}} = \frac{P - C_{\text{drain}} \cdot \Delta t}{1000}$ là phép quy đổi từ cột nước mưa thẳng đứng (1D) sang mét. Một trận mưa cực đoan $50\text{ mm}$ rơi xuống diện tích $1\text{ m}^2$ nếu không thấm sẽ tạo thành lớp nước dày đúng $50\text{ mm} = 0{,}05\text{ m} = \mathbf{5\text{ cm}}$.
* **Thực tế thủy văn đô thị:** Mặt đường không phải là một mặt phẳng cô lập mà là **vùng trũng thu gom nước (catchment depression / runoff channel)**. Toàn bộ nước mưa rơi xuống mái nhà, sân bê tông, vỉa hè và các hẻm xung quanh (hệ số dòng chảy mặt $C_{\text{runoff}} \approx 0{,}8\text{--}0{,}9$) đều chảy dồn vào lòng đường. Tỷ lệ diện tích lưu vực thu nước so với diện tích lòng đường trũng:
  $$\alpha = \frac{A_{\text{catchment}}}{A_{\text{road}}} \approx 10\text{--}50$$
* **Hậu quả:** Trận mưa $50\text{ mm}$ ngoài đời thực có thể gây ngập sâu từ $25\text{--}50\text{ cm}$, nhưng mô hình B0 chỉ tính ra $5\text{ cm}$ (thấp hơn 5 đến 10 lần) do thiếu hệ số dồn dòng $\alpha$.

### 2.2. Mô hình phi trạng thái (Zero-Memory) và cửa sổ mưa $\Delta t = 1\text{h}$ quá ngắn
* **Thiết kế hiện tại:** `water_depth.py` quy định rõ: *"No ponding state is carried between calls"*. Mô hình không lưu trữ biến trạng thái nước tích tụ $S(t)$ giữa các lần tính toán.
* **Hậu quả:**
  * Ngập lụt đô thị mang tính chất tích lũy theo thời gian. Nếu trời đã mưa to liên tục 2–3 giờ trước đó làm ngập đường $20\text{ cm}$, nhưng ở giờ tiếp theo cường độ mưa giảm còn $5\text{ mm/h}$, mô hình sẽ "quên" hoàn toàn lượng nước cũ và tính ra $H_{\text{rain}} \le 0{,}005\text{ m}$ ($0{,}5\text{ cm}$, xem như đường khô).
  * Mô hình không phản ánh được quá trình rút nước (recession curve), vốn cần từ 1–3 giờ sau khi dứt mưa để tiêu thoát qua mạng lưới cống.

### 2.3. Bỏ qua tương tác phi tuyến của "Ngập kép" (Compound Flooding: Mưa + Triều)
* **Thực tế tại TP.HCM:** Đa số các điểm ngập nặng nhất tại Bình Thạnh (Nguyễn Hữu Cảnh, Ung Văn Khiêm, ngã tư Hàng Xanh) xuất hiện khi **đỉnh triều cường trùng với thời điểm mưa lớn**.
* **Hiệu ứng thủy lực bị bỏ sót:**
  1. Khi mực nước sông/kênh dâng cao hơn miệng cống xả, **cửa cống bị ngập chìm (submerged outfalls)**, làm mất hoàn toàn cột áp thủy lực tự chảy bằng trọng lực. Lúc này khả năng thoát nước mưa giảm về $0$ ($C_{\text{drain}} \to 0$).
  2. Các hệ thống cống cũ không có van ngăn triều một chiều (flap gates) sẽ bị triều ngoài sông **trào ngược qua hố ga lên tim đường**.
* **Hạn chế mô hình:** Công thức M5 chỉ là phép cộng độc lập tuyến tính $H_{\text{telemetry}} = H_{\text{tide}} + H_{\text{rain}}$, xem việc tiêu thoát nước mưa hoàn toàn độc lập với mức nước triều ngoài kênh.

### 2.4. Mặt nạ liên thông triều nhị phân thô sơ ($I_{\text{basin}} \in \{0, 1\}$)
* Hiện tại $I_{\text{basin}}$ gán nhị phân: đường nằm trong lưu vực thì chịu triều bằng đúng mức chênh lệch tại trạm Phú An, đường ngoài lưu vực thì $H_{\text{tide}} = 0$.
* Bỏ qua hoàn toàn:
  * Hiện tượng nước dềnh (backwater effect) trong các kênh hẹp và uốn khúc (kênh Nhiêu Lộc - Thị Nghè, rạch Xuyên Tâm, rạch Văn Thánh).
  * Độ trễ pha sóng triều (phase lag) từ trạm Phú An vào sâu trong nội quận (có thể trễ từ 30 đến 90 phút).
  * Mạng cống ngầm liên thông: Một số đoạn đường nằm cách xa mép kênh nhưng cống ngầm lại thông thẳng ra rạch, khiến nước triều vẫn dâng lên ngập đường dù mô hình đánh giá không nằm sát sông.

---

## 3. Các điểm nghẽn từ nguồn dữ liệu đầu vào (Data Bottlenecks)

### 3.1. Dữ liệu mưa Open-Meteo (ERA5 / ECMWF IFS 9km) làm phẳng đỉnh mưa đối lưu
* **Bằng chứng từ dữ liệu dự án:** Kiểm tra tệp dữ liệu lưu trữ ngày 01/10/2025 (`data/flood/history/20261102T071051_09be1d24/raw/rain_2025-10-01_2025-10-02.json`):
  * Đỉnh mưa giờ cao nhất chỉ ghi nhận **$3{,}8\text{ mm/h}$**.
  * Tổng lượng mưa cả ngày chỉ đạt **$12{,}0\text{ mm}$**.
* **Nguyên nhân khí tượng:**
  * Mô hình ERA5 / ECMWF IFS toàn cầu có độ phân giải thô ($9\text{ km} \times 9\text{ km}$ đến $25\text{ km} \times 25\text{ km}$).
  * Mưa ngập ở TP.HCM là **mưa dông nhiệt đới cục bộ (convective storm cells)** với bán kính mây dông chỉ từ 2–3 km, cường độ thực tế có thể lên tới $60\text{--}100\text{ mm/h}$ trong 30–45 phút.
  * Khi mô hình toàn cầu tính trung bình không gian trên diện tích hàng trăm $\text{km}^2$ và trung bình theo giờ, đỉnh mưa cực đoan bị **làm phẳng (spatial/temporal smoothing)** xuống chỉ còn vài milimét. Với $P = 3{,}8\text{ mm}$, công thức $H_{\text{rain}} \le 3{,}8\text{ mm} = 0{,}38\text{ cm}$ là điều tất yếu.
* **Lệch tọa độ ô lưới (Grid Snapping):** Tọa độ truy vấn Bình Thạnh ($10{,}81, 106{,}71$) bị Open-Meteo snap về tâm ô lưới $(10{,}75, 106{,}75)$, lệch về phía Nhà Bè/Quận 7 cách xa gần 10 km.

### 3.2. Sai số cao độ địa hình DEM (FABDEM) và vi địa hình lòng đường (Micro-topography)
* **Độ phân giải $30\text{ m} \times 30\text{ m}$:** Dữ liệu FABDEM V1-2 làm trơn bề mặt trên ô $30\text{ m}$, bao gồm cả nhà cửa, tán cây và vỉa hè. Sai số độ cao thẳng đứng (vertical RMSE) ở khu vực đô thị rậm rạp thường từ $\pm 0{,}5\text{ m}$ đến $1\text{ m}$.
* **Bỏ sót vi địa hình (Micro-topography):** Điểm ngập thực tế thường là **đoạn võng cục bộ (local sags)**, lòng chảo, hầm chui hoặc ổ gà sâu hơn mặt bằng chung của tuyến đường từ $15\text{--}40\text{ cm}$. DEM $30\text{ m}$ lấy cao độ trung bình bề mặt nên nâng cao độ $z_{\text{road}}$ lên cao hơn đáy vũng trũng thực tế, khiến hiệu số $(H_{\text{PhuAn}} + \text{offset} - z_{\text{road}})$ bị trừ lẹm hoặc trả về $0$.

### 3.3. Độ lệch mốc cao độ giả định chưa được hiệu chuẩn (Datum Offset Inaccuracy)
* Mực nước trạm Phú An được đo theo mốc chuẩn trạm thủy văn / hải đồ địa phương.
* Cao độ FABDEM tham chiếu theo Geoid toàn cầu EGM2008.
* Cấu hình hiện tại đang áp dụng:
  $$\text{offset} = +0{,}89\text{ m} \quad (\text{theo mô hình VIGAC2014, cấu hình uncalibrated})$$
* **Rủi ro:** Đây chỉ là xấp xỉ toán học lý thuyết, chưa được hiệu chỉnh với mốc trắc địa quốc gia Hòn Dấu 1992 hoặc mốc chuẩn đường bộ tại Bình Thạnh. Nếu giá trị offset thực địa là $+1{,}1\text{ m}$ hay $+1{,}2\text{ m}$, việc dùng $+0{,}89\text{ m}$ đã làm mất đi từ **$20\text{--}30\text{ cm}$ độ sâu do triều** trên toàn bộ mạng lưới đường.

### 3.4. Dữ liệu triều Phú An thưa và nội suy tuyến tính (Linear Interpolation)
* Dữ liệu đầu vào từ bản tin KTTV chỉ cung cấp các mốc cực trị (đỉnh triều và chân triều), không phải chuỗi thời gian liên tục theo từng phút.
* Phép nội suy tuyến tính giữa đỉnh và chân triều bỏ qua bản chất sóng triều điều hòa (dạng hàm $\cos/\sin$). Tại các thời điểm sườn sóng (nước đang lên nhanh hoặc xuống nhanh), sai số nội suy có thể lên đến $15\text{--}25\text{ cm}$.

---

## 4. Hạn chế về mặt kiểm thử, hiệu chuẩn & tích hợp hệ thống

| Hạng mục | Hiện trạng trong dự án | Rủi ro & Hạn chế |
| :--- | :--- | :--- |
| **Nhãn kiểm chứng (Ground Truth)** | Chưa có bộ dữ liệu độ sâu ngập thực tế được đo đạc độc lập ngoài hiện trường. | Toàn bộ snapshot đầu ra đều phải đánh dấu `UNCALIBRATED`; không có cơ sở tính toán chỉ số định lượng MAE, RMSE hay F1-Score trên các ngưỡng xe. |
| **Hiệu chuẩn tham số** | Các tham số $C_{\text{drain}}$, $\text{offset}$, $\Delta t$ đang để giá trị mặc định cứng (`0`, `0.89`, `1h`). | Chưa tối ưu hóa tham số theo từng tiểu vùng địa hình hoặc phân loại đường (đường trục chính, hẻm, bờ kè). |
| **Độ bất định (Uncertainty)** | Chỉ trả về giá trị đơn điểm (point estimate). | Khi $H_{\text{telemetry}} = 0{,}19\text{ m}$ trong khi ngưỡng xe máy là $H_{\text{safe}} = 0{,}20\text{ m}$, việc thiếu khoảng tin cậy (P10–P90) khiến router M8 có nguy cơ đưa xe vào đoạn ngập nguy hiểm nếu sai số thực tế là $\pm 5\text{ cm}$. |
| **Thiên lệch báo cáo (Reporting Bias)** | So sánh kết quả mô hình với ảnh chụp/báo cáo mạng xã hội. | Người dân luôn chụp ảnh ở vị trí ngập sâu nhất của rốn ngập (kèm sóng xe dềnh), trong khi mô hình tính trung bình cho toàn bộ cạnh $e$. |

---

## 5. Lộ trình cải tiến kiến trúc đề xuất

### Bước 1: Nâng cấp mô hình vật lý sang B1 (Mô hình có trạng thái tích nước)
Thay thế công thức B0 bằng mô hình cân bằng nước có nhớ (Water Balance with Storage State) tại mỗi ô/cạnh:
$$S_{t + \Delta t} = \max\left(0,\, S_t + \left(\alpha \cdot P_t - D(H_{\text{tide}}, S_t)\right) \cdot \Delta t\right)$$
$$H_{\text{water}}(e, t) = I_{\text{basin}} \cdot \max(0, H_{\text{tide\_local}} - z_{\text{road}}) + S_{t}$$

* $\alpha \ge 1$: Hệ số tập trung lưu vực (tỷ lệ diện tích dồn nước).
* $D(H_{\text{tide}}, S_t)$: Hàm thoát nước phi tuyến phụ thuộc vào mức triều ngoài sông (triều dâng cao thì $D \to 0$, triều hạ thì $D = C_{\text{drain}}$).
* $S_t$: Trạng thái nước đọng tồn dư từ bước thời gian trước, giúp phản ánh đúng quá trình rút nước sau mưa.

### Bước 2: Thay thế/Bổ sung nguồn dữ liệu mưa độ phân giải cao
1. **Tích hợp Weather API có Nowcasting:** Bổ sung adapter cho **Tomorrow.io** hoặc **OpenWeatherMap One Call 3.0** để lấy cường độ mưa tức thời theo phút (`precipitationIntensity` mm/h) thay vì chỉ lấy tổng giờ thô của Open-Meteo ERA5.
2. **Khai thác dữ liệu trạm quan trắc mặt đất:** Xây dựng adapter thu thập dữ liệu vũ lượng kế tự động thời gian thực từ mạng lưới **Vrain.vn** hoặc hệ thống đo mưa của **Công ty Thoát nước Đô thị TP.HCM (UDI Maps)** làm chuẩn so sánh.

### Bước 3: Chuẩn hóa mốc cao độ và bù trừ vi địa hình
1. **Khảo sát mốc trắc địa:** Xác định chính xác độ chênh lệch giữa mốc trạm thủy văn Phú An và hệ cao độ quốc gia Hòn Dấu 1992 tại địa bàn Bình Thạnh.
2. **Bù trừ vi địa hình (Depression Sinks):** Đối với các tuyến đường hay xảy ra ngập úng lịch sử, áp dụng độ sâu điều chỉnh cục bộ $\Delta z_{\text{sink}} \approx 0{,}15\text{--}0{,}30\text{ m}$ vào cao độ $z(e)$ của FABDEM để mô phỏng chính xác các đoạn võng lòng chảo.

### Bước 4: Tích hợp vòng lặp học có giám sát (M1) khi có nhãn ngập
Khi thu thập được chuỗi sự kiện ngập có giờ và vị trí cụ thể từ báo cáo hiện trường hoặc cảm biến IoT:
* Huấn luyện mô hình hồi quy (Gradient Boosted Trees / LightGBM) để học hàm bù sai số:
  $$H_{\text{pred}} = \max\bigl(0,\, H_{\text{base}} + g(\text{features})\bigr)$$
* Trả về khoảng dự báo bất định phân vị (Quantile Regression P10, P50, P90) để phục vụ đánh giá rủi ro an toàn phương tiện tại M7/M8.

