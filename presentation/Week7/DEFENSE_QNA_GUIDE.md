# BÁO CÁO THẢO LUẬN NHÓM & BIÊN BẢN TRANH BIỆN KỸ THUẬT
## (TECHNICAL DEBATE & SUB-GROUP DISCUSSION REPORT)
* **Học phần:** CS252 - Computational Thinking (Tuần 7)
* **Đề tài:** SmartRoute - Dynamic Risk-Aware Navigation in Urban Flooding
* **Nhóm thực hiện:** Group 06 (Lớp 25A01)
* **Chủ đề tranh biện trọng tâm:** **Gom Thời Gian $T$ Làm Một (Unified $T$) Hay Bóc Tách Rời ($T_{transit} + T_{signal}$) & 6 Pattern Nhận Diện Đô Thị Thực Tế**

---

## 🎯 1. BỐI CẢNH & CƠ CẤU CHIA NHÓM TRANH BIỆN (SUB-GROUPS)

Để thỏa mãn tiêu chí chấm điểm khắt khe của môn **Computational Thinking** (đặc biệt là trụ cột **Decomposition - Phân rã bài toán**, **Pattern Recognition - Nhận diện quy luật**, và **Critical Debate - Tranh biện giải pháp kỹ thuật**), Nhóm 6 được chia thành **3 Phân nhóm (Sub-groups) chuyên trách** đại diện cho các góc nhìn kỹ thuật đối lập:

```text
               ┌────────────────────────────────────────────────────────┐
               │        HỆ THỐNG ĐỊNH TUYẾN THÔNG MINH SMARTROUTE        │
               └───────────────────────────┬────────────────────────────┘
                                           │
         ┌─────────────────────────────────┼────────────────────────────────┐
         │ (Góc nhìn An toàn & Vật lý)     │ (Góc nhìn Tối ưu & Thuật toán) │ (Góc nhìn Kiểm định & Thực nghiệm)
         ▼                                 ▼                                ▼
┌──────────────────────┐        ┌──────────────────────┐        ┌──────────────────────┐
│  SUB-GROUP 1: RED    │        │  SUB-GROUP 2: BLUE   │        │  SUB-GROUP 3: GREEN  │
│  Physics & Safety    │◄──────►│  Algorithms & Routing│◄──────►│  QA & Benchmarking   │
│  (Thủy lực & Rủi ro) │ Debate │  (Thuật toán $A^*$)  │ Debate │  (Đo đạc & Kiểm thử) │
└──────────────────────┘        └──────────────────────┘        └──────────────────────┘
  • Đặng Thanh Toàn               • Đỗ Viết Hoàng Long (Leader)   • Phạm Trung Duy
  • Nguyễn Thái Bảo               • Phạm Tiến Dũng                • Trần Đức Toàn
  • Lê Quang Nguyên Phúc
```

### Phân vai và lập trường của từng Sub-group:
1. **Sub-group 1 (Red Team - Physics & Safety):** 
   * *Tôn chỉ:* **Tính đúng đắn vật lý và An toàn tuyệt đối (Physical Fidelity & Safety-First).**
   * *Nhiệm vụ:* Mô hình hóa lực cản rẽ nước $\Phi_{water}$, mực nước ngập $H(e, t)$, và bảo vệ động cơ xe không bị thủy kích.
2. **Sub-group 2 (Blue Team - Algorithms & Routing):** 
   * *Tôn chỉ:* **Hiệu năng thuật toán và Thời gian di chuyển tối thiểu (Throughput & Minimal Travel Time).**
   * *Nhiệm vụ:* Thiết kế đồ thị thời gian $G=(V, E, W(t))$, thuật toán Time-Dependent $A^*$, tối ưu bộ nhớ RAM và thời gian phản hồi dưới 50ms.
3. **Sub-group 3 (Green Team - QA & Benchmarking):** 
   * *Tôn chỉ:* **Tính minh bạch, Không double-counting và Kiểm định thực nghiệm (Explainability & Empirical Rigor).**
   * *Nhiệm vụ:* Thiết kế Attribution Matrix, chạy kiểm thử Monte Carlo $N=1.000$, đảm bảo ETA hiển thị trên ứng dụng không bao giờ bị tính sai lệch.

---

## 🔥 2. TRANH BIỆN TRỌNG TÂM: GOM THỜI GIAN $T$ LÀM MỘT HAY BÓC TÁCH RỜI?

### 2.1. Đặt vấn đề: Cách làm truyền thống của Google Maps / OSRM
Trong hầu hết các ứng dụng bản đồ hiện nay (Google Maps, Here, OSRM), thời gian qua một cung đường $e$ thường được tính **GOM LÀM MỘT (Unified / Monolithic Approach)**:
$$T_{\text{travel}}(e) = \frac{\text{Length}(e)}{V_{\text{avg}}(e)}$$
Trong đó $V_{\text{avg}}$ là vận tốc trung bình đã gộp sẵn cả thời gian xe chạy lẫn thời gian dừng đèn đỏ và ùn ứ ngã tư.

---

### 2.2. Lập luận của Phe GOM $T$ LÀM MỘT (Sub-group 2 - Blue Team)
* **Luận điểm 1 (Tối ưu hóa hiệu năng):** Nếu gộp toàn bộ thời gian thành một biến $T_{\text{travel}}$, mỗi cạnh trên đồ thị OSM chỉ cần lưu đúng **1 trọng số duy nhất**. Thuật toán $A^*$ duyệt qua hàng chục ngàn node chỉ mất $O(1)$ phép tính cho mỗi bước mở rộng (expand), giữ thời gian phản hồi cực nhanh dưới 40ms.
* **Luận điểm 2 (Giảm độ phức tạp dữ liệu):** Dữ liệu OpenStreetMap tại Việt Nam có rất nhiều ngã tư chưa gắn tag chu kỳ đèn đỏ (`traffic_signals`). Việc gom lại theo vận tốc trung bình giúp hệ thống dễ nạp dữ liệu hơn, không tốn thêm bộ nhớ RAM để lưu trữ trạng thái chu kỳ đèn xanh/đèn đỏ tại từng giao lộ.

---

### 2.3. Đòn phản biện & Chứng minh số học của Phe BÓC TÁCH $T$ RỜI (Sub-group 1 - Red Team & Sub-group 3 - Green Team)
Sub-group 1 và 3 kịch liệt phản đối và chỉ ra rằng: **Gom $T$ làm một sẽ tạo ra Lỗi méo mó vật lý chết người (Hydrodynamic Distortion Bug)!**

#### 🔬 Chứng minh bằng phương trình vật lý:
* Lực cản thủy lực $\Phi_{water}$ là **sức cản ma sát động học (Dynamic Drag)** phát sinh khi vỏ xe và bánh xe rẽ sóng nước:
  $$F_{\text{drag}} = \frac{1}{2} \rho C_d A \cdot V^2$$
* Điều này đồng nghĩa: **Lực cản nước chỉ tồn tại khi xe đang thực sự lăn bánh ($V > 0$)**.
* Khi xe đến ngã tư và **dừng chờ đèn đỏ ($V = 0$)**, xe đứng yên trong nước tĩnh, **lực cản thủy động học hoàn toàn bằng 0**!
* Nếu **GOM $T$ LÀM MỘT**, hệ thống sẽ nhân hệ số $\Phi_{water}$ vào **TOÀN BỘ** thời gian, tức là **bắt thời gian đứng yên chờ đèn đỏ cũng phải chịu lực cản của nước!**

#### 📊 Số liệu kiểm chứng thực tế (Kịch bản đường 800m):
Xét một đoạn đường nội đô dài $800\,\text{m}$, vận tốc cơ sở $30\,\text{km/h}$ ($8.33\,\text{m/s}$), có 1 nút giao đèn đỏ:
* Thời gian xe thực lăn bánh trên đường: $T_{\text{transit}} = \frac{800}{8.33} \approx 96\,\text{giây}$.
* Thời gian đứng chờ đèn đỏ ở ngã tư: $T_{\text{signal}} = 60\,\text{giây}$ *(ký hiệu chuẩn Webster delay $d_{\text{signal}}$)*.
* $\implies$ Tổng thời gian khi đường khô: $T_{\text{dry}} = 96\text{s} + 60\text{s} = 156\,\text{giây}$.

Giả sử đoạn đường bị ngập $25\,\text{cm}$ đối với xe SUV, hệ số cản nước tính được là $\Phi_{\text{water}} = 2.11$ (làm giảm hơn một nửa tốc độ lăn bánh):

1. **Nếu GOM $T$ LÀM MỘT (Cách làm sai lầm của Google Maps khi ngập):**
   $$T_{\text{unified}} = T_{\text{dry}} \times \Phi_{\text{water}} = 156\,\text{s} \times 2.11 = \mathbf{329.2\,\text{giây}}$$
   *(Xe bị phạt thêm tới $173.2\,\text{giây}$, trong đó 60 giây đứng yên chờ đèn đỏ bị thổi phồng thành $60 \times 2.11 = 126.6\,\text{giây}$!)*

2. **Nếu BÓC TÁCH RỜI MINH BẠCH (Cách làm của SmartRoute):**
   $$T_{\text{decoupled}} = \Big( T_{\text{transit}} \times \Phi_{\text{water}} \Big) + T_{\text{signal}} = (96 \times 2.11) + 60 = 202.6 + 60 = \mathbf{262.6\,\text{giây}}$$

$$\textbf{Sai số méo mó do Gom T gây ra} = \frac{329.2 - 262.6}{262.6} \approx \mathbf{+25.4\%}$$

> **Kết luận của Phe Phản biện:** Việc gom $T$ làm một làm **thổi phồng thời gian di chuyển ảo thêm hơn $25\%$**. Hệ quả là thuật toán $A^*$ sẽ đánh giá sai hoàn toàn chi phí, coi một đoạn đường lội nước an toàn thành một đoạn đường tắc nghẽn nghiêm trọng, từ đó đưa ra lộ trình đi vòng xa gấp đôi một cách phi lý!

---

### 2.4. ĐỒNG THUẬN KỸ THUẬT (FINAL CONSENSUS)
1. **Bắt buộc BÓC TÁCH HOÀN TOÀN:**
   $$T_{\text{travel}}(e, t) = T_{\text{transit}}(e, t) + T_{\text{signal}}(v, t)$$
   * $T_{\text{transit}}(e, t) = \frac{\text{Length}(e)}{V_{\text{real}}(e, t)}$ với $V_{\text{real}} = \frac{V_{\text{base}} \cdot C_{\text{traffic}}}{\Phi_{\text{water}}}$ (chịu lực cản nước).
   * $T_{\text{signal}}(v, t) = \frac{R_v^2}{2(R_v + G_v)} \cdot C_{\text{traffic}}(t)$ (mô hình Webster delay, đứng yên $V=0$).
2. **Giải pháp gỡ nút thắt hiệu năng cho Blue Team:**
   * Tiền xử lý (Pre-process) $T_{\text{signal}}$ tại các nút giao có đèn trên OpenStreetMap, nạp sẵn vào **Bảng băm (Hash Table) trong RAM**.
   * Khi $A^*$ duyệt qua đỉnh $v$, việc tra cứu $T_{\text{signal}}$ chỉ tốn thời gian **$O(1)$**, giữ trọn vẹn tốc độ duyệt đỉnh dưới 45ms.

---

## 🔍 3. HỆ THỐNG HÓA 6 PATTERN ĐÔ THỊ $\rightarrow$ BÀI TOÁN $\rightarrow$ GIẢI PHÁP THUẬT TOÁN (PILLAR 2)

Dưới đây là 6 quy luật đô thị thực tế được nhận diện và chuyển hóa thành thuật toán xử lý:

| # | Pattern (Quy luật thực tế) | Problem (Vấn đề phát sinh nếu bỏ qua) | Algorithmic Solution (Thuật toán giải quyết) | Minh chứng Định lượng |
| :-: | :--- | :--- | :--- | :--- |
| **P1** | **Phân cấp đèn đỏ theo quy mô giao lộ:** Đại lộ lớn chu kỳ đèn 90–120s; đường nhánh hẻm chỉ 20–30s hoặc không đèn. | Coi đèn đỏ mọi nơi như nhau sẽ khiến thuật toán ưu tiên đại lộ vì tưởng nhanh, nhưng thực tế kẹt ở chuỗi đèn đỏ. | **Mô hình Webster động:** $T_{\text{signal}}(v) = \frac{R_v^2}{2(R_v+G_v)} \cdot C_{\text{traffic}}$ trích xuất từ OSM tags `highway` và `traffic_signals`. | Đại lộ trễ 90s vs đường nhánh 30s. |
| **P2** | **Mặt đường trơn trượt khi mưa (dù chưa ngập):** Hệ số ma sát lốp $\mu$ giảm từ $0.8 \to 0.4$, xe giảm tốc $15-20\%$ để phanh an toàn. | Nếu chỉ tính cản khi có vũng nước ngập, app sẽ dự báo ETA quá lạc quan khi vừa bắt đầu mưa to. | **Chiết giảm ma sát mặt đường:** Tách rời hệ số mưa khỏi vũng ngập, giảm $V_{\text{base}} \times 0.85$ ngay khi vũ lượng mưa $R > 10\text{mm/h}$ dù $H = 0$. | Giảm sai số MAPE chớm mưa từ $28\% \to 12\%$. |
| **P3** | **Giờ cao điểm độc lập với đèn tín hiệu:** 7h30–8h30 và 17h00–18h30 lượng xe đổ ra đường tăng vọt gấp 3–4 lần. | Nếu gộp kẹt xe vào vận tốc trung bình, khi xe gặp ngập lụt, ta sẽ nhân sai lực cản nước vào thời gian kẹt xe tĩnh. | **Tách biến vĩ mô $C_{\text{traffic}}(t)$:** Phân bố Gauss 2 đỉnh $\exp\big(-\frac{(t-t_{\text{peak}})^2}{2\sigma^2}\big)$, nhân riêng vào $T_{\text{transit}}$, độc lập với $T_{\text{signal}}$. | Vận tốc giờ cao điểm rơi về $40-60\%$ định mức. |
| **P4** | **Cấp bậc & độ rộng đường (Alley vs Primary):** Đường hẻm (2–4m) cua ngặt, mặt đường xấu; đại lộ (15–20m) thông thoáng. | Thuật toán chạy đường ngắn nhất sẽ đâm đầu vào hẻm ngoằn ngoèo tốc độ rùa bò. | **Phân cấp vận tốc nền theo OSM:** Primary ($45\text{km/h}$), Secondary ($35\text{km/h}$), Residential/Alley ($15-20\text{km/h}$). | Đồ thị G-B (có hẻm) mở ra lối thoát khi đại lộ tê liệt, tiết kiệm 16s ETA trung bình. |
| **P5** | **Nghịch lý Crowdsourcing (Zero Reporting Friction):** Trời mưa to ngập lụt, người đi xe máy mặc áo mưa, giữ lái $\implies$ **không ai mở app bấm báo cáo!** | Dữ liệu crowdsource thủ công (như Waze) bị **"mù hoàn toàn" (Data Blackout)** đúng vào 30–60 phút nguy hiểm nhất của trận bão. | **Passive Automated Ingestion Pipeline:**<br>1. AI/LLM cào tin tự động từ MXH/cổng thông tin (M4).<br>2. Đo đạc thụ động qua cảm biến viễn thám / trạm đo mưa tự động.<br>3. Telemetry tốc độ xe tụt đột ngột để tự động suy luận vũng ngập. | Không phụ thuộc vào sự tự giác của người dùng giữa trời mưa bão. |
| **P6** | **Chỗ trũng địa hình & Đỉnh triều kép (TP.HCM):** Nước chảy về chỗ trũng theo bản đồ cao độ DEM; triều cường bán nhật triều có 2 đỉnh/ngày trùng giờ tan tầm. | Nếu không có cảm biến tại chỗ thì không biết chỗ nào ngập để cảnh báo. | **Mô hình Thủy lực Địa hình (DEM + Tide Transfer):** Giao thoa bản đồ số FABDEM với chu kỳ triều trạm Phú An để dự báo $H(e, t)$ trước 3 giờ. | Dự báo ngập trước 3h đạt độ chính xác phát hiện vùng ngập $>85\%$ mà không cần lắp cảm biến mọi ngõ ngách. |

---

## 📈 4. DỮ LIỆU ĐỊNH LƯỢNG SO SÁNH GIỮA CÁC VERSION (V1 vs V2 vs V3 & I1 vs I4)

### 4.1. So sánh mô hình định tuyến trong bão ngập (Scenario S2 từ `BENCHMARKS.md`):

| Chỉ số định lượng (KPI) | **Version 1 (V1 Baseline)**<br>*Đường ngắn nhất tĩnh* | **Version 2 (V2)**<br>*Có kẹt xe (Heuristic)* | **Version 3 (SmartRoute)**<br>*Bóc tách + Ngập lụt động* | Nhận xét cải tiến |
| :--- | :---: | :---: | :---: | :--- |
| **Tỷ lệ chuyến đi an toàn (Safe Rate)** | **33.0%** | **44.0%** | **91.0%** | **Tăng gấp gần 3 lần!** V3 né được hầu như toàn bộ điểm chết. |
| **Số chuyến dính bão/thủy kích (Critical)** | **67 / 100 chuyến** | **56 / 100 chuyến** | **0 chuyến (0%)** | **Xóa bỏ 100% rủi ro thủy kích** nhờ cơ chế Hard Safety Gate. |
| **Sai số dự báo thời gian (MAPE %)** | **52.88%** | **46.02%** | **11.59%** | **Độ chính xác ETA tăng 4.5 lần** nhờ bóc tách $T_{\text{transit}}$ và $T_{\text{signal}}$. |
| **Cơ chế xử lý tắc nghẽn & ngập** | Bỏ qua hoàn toàn | Gộp chung vận tốc trung bình | Bóc tách độc lập $T_{\text{transit}}, T_{\text{signal}}, \Phi, C(t)$ | Phù hợp định luật vật lý thủy động học. |

### 4.2. So sánh hiệu năng thuật toán (Từ I1 đến I4):
* **I1 (Static NetworkX):** 3.0ms (Chỉ chạy tĩnh, không hỗ trợ biến thiên thời gian).
* **I2 (Dynamic Dijkstra):** 19.7ms (Duyệt mở rộng tới 5.011 nodes - Quá nặng cho thiết bị di động).
* **I3 (Time-Dependent $A^*$):** 16.0ms (Mở rộng 3.760 nodes $\implies$ **Giảm 25% số node mở rộng** nhờ hàm Heuristic khoảng cách Admissible).
* **I4 (Compiled $A^*$ Engine với Bảng băm $O(1)$):** **12.8ms p50** (p95 = 28.5ms, vượt xa yêu cầu thời gian thực < 50ms).

---

## 🎤 5. KỊCH BẢN DIỄN TẬP BẢO VỆ TRƯỚC GIẢNG VIÊN (MOCK DEFENSE DIALOGUE)

> **Giảng viên hỏi:** *"Tại sao các em không dùng luôn công thức tính thời gian trung bình của Google Maps cho đơn giản mà lại phải bóc tách $T_{\text{transit}}$ và $T_{\text{signal}}$ ra làm gì cho phức tạp đồ thị?"*

* **Đặng Thanh Toàn (Sub-group 1 - Đại diện góc nhìn Vật lý) trả lời:**
  > *"Thưa thầy cô, ban đầu nhóm em cũng định làm như Google Maps để hệ thống nhẹ nhất. Nhưng qua tranh biện nội bộ, nhóm nhận ra nếu gộp chung, chúng em sẽ mắc **sai số vật lý nghiêm trọng lên tới hơn 25%**.*
  > *Lực cản thủy lực của nước $\Phi_{water}$ chỉ tác dụng khi xe đang thực sự lăn bánh rẽ nước ($V > 0$). Khi xe dừng đèn đỏ ($V = 0$), xe đứng yên hoàn toàn nên lực cản nước bằng 0.*
  > *Nếu gom chung lại, chúng em vô tình bắt thời gian xe đứng chờ đèn đỏ cũng phải chịu lực cản của nước, làm thời gian lội nước bị tính đội lên sai lệch hoàn toàn."*

* **Đỗ Viết Hoàng Long (Sub-group 2 - Đại diện góc nhìn Thuật toán) bổ sung:**
  > *"Và để giải quyết bài toán hiệu năng mà không làm chậm thuật toán $A^*$, nhóm em đã áp dụng giải pháp tiền xử lý (pre-process) thời gian đèn tín hiệu theo mô hình Webster và lưu vào bảng băm (hash table) trong RAM. Nhờ đó, $A^*$ tra cứu độ trễ đèn đỏ chỉ mất độ phức tạp $O(1)$, vừa bảo đảm tính đúng đắn vật lý, vừa giữ thời gian tìm đường dưới 13ms (Iteration I4)."*

* **Phạm Trung Duy (Sub-group 3 - Đại diện góc nhìn Đo đạc) chốt hạ:**
  > *"Chính nhờ việc bóc tách tường minh này, hệ thống mới xây dựng được bảng **Attribution Matrix (Slide 5)**, giúp giảm sai số ETA MAPE từ 52.88% (V1) xuống còn 11.59% (V3), đồng thời đảm bảo 0% chuyến đi dính rủi ro thủy kích."*
