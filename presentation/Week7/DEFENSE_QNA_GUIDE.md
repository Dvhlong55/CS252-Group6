# BÁO CÁO THẢO LUẬN NHÓM & BIÊN BẢN TRANH BIỆN KỸ THUẬT
## (TECHNICAL DEBATE & SUB-GROUP DISCUSSION REPORT)
* **Học phần:** CS252 - Computational Thinking (Tuần 7)
* **Đề tài:** SmartRoute - Dynamic Risk-Aware Navigation in Urban Flooding
* **Nhóm thực hiện:** Group 06 (Lớp 25A01)
* **Chủ đề tranh biện trọng tâm:** **Gom Thời Gian $T$ Làm Một (Unified $T$) Hay Bóc Tách Rời ($T_{transit} + d_{signal}$) & Cơ Chế Đánh Đổi $\alpha$**

---

## 🎯 1. BỐI CẢNH & CƠ CẤU CHIA NHÓM TRANH BIỆN (SUB-GROUPS)

Để thỏa mãn tiêu chí chấm điểm khắt khe của môn **Computational Thinking** (đặc biệt là trụ cột **Decomposition - Phân rã bài toán** và **Critical Debate - Tranh biện giải pháp kỹ thuật**), Nhóm 6 được chia thành **3 Phân nhóm (Sub-groups) chuyên trách** đại diện cho các góc nhìn kỹ thuật đối lập:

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

Đây là cuộc tranh luận căng thẳng và mang tính quyết định nhất trong toàn bộ kiến trúc hệ thống của đồ án.

### 2.1. Đặt vấn đề: Cách làm truyền thống của Google Maps / OSRM
Trong hầu hết các ứng dụng bản đồ hiện nay (Google Maps, Here, OSRM), thời gian qua một cung đường $e$ thường được tính **GOM LÀM MỘT (Unified / Monolithic Approach)**:
$$T_{\text{travel}}(e) = \frac{\text{Length}(e)}{V_{\text{avg}}(e)}$$
Trong đó $V_{\text{avg}}$ là vận tốc trung bình đã gộp sẵn cả thời gian xe chạy lẫn thời gian dừng đèn đỏ và ùn ứ ngã tư.

---

### 2.2. Lập luận của Phe GOM $T$ LÀM MỘT (Sub-group 2 - Blue Team)
* **Luận điểm 1 (Tối ưu hóa hiệu năng):** Nếu gộp toàn bộ thời gian thành một biến $T_{\text{travel}}$, mỗi cạnh trên đồ thị OSM chỉ cần lưu đúng **1 trọng số duy nhất**. Thuật toán $A^*$ duyệt qua hàng chục ngàn node chỉ mất $O(1)$ phép tính cho mỗi bước mở rộng (expand), giữ thời gian phản hồi cực nhanh dưới 40ms.
* **Luận điểm 2 (Giảm độ phức tạp dữ liệu):** Dữ liệu OpenStreetMap tại Việt Nam có rất nhiều ngã tư chưa gắn tag chu kỳ đèn đỏ (`traffic_signals`). Việc gom lại theo vận tốc trung bình giúp hệ thống dễ nạp dữ liệu hơn, không tốn thêm bộ nhớ RAM để lưu trữ trạng thái chu kỳ đèn xanh/đèn đỏ tại từng giao lộ.
* **Đề xuất của Blue Team:** Dùng chung một công thức:
  $$\text{Cost} = \frac{\text{Length}}{V_{\text{avg}} \cdot C_{\text{traffic}}} \cdot \Phi_{\text{water}}$$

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
* Thời gian đứng chờ đèn đỏ ở ngã tư: $d_{\text{signal}} = 60\,\text{giây}$.
* $\implies$ Tổng thời gian khi đường khô: $T_{\text{dry}} = 96\text{s} + 60\text{s} = 156\,\text{giây}$.

Giả sử đoạn đường bị ngập $25\,\text{cm}$ đối với xe SUV, hệ số cản nước tính được là $\Phi_{\text{water}} = 2.11$ (làm giảm hơn một nửa tốc độ lăn bánh):

1. **Nếu GOM $T$ LÀM MỘT (Cách làm sai lầm của Google Maps khi ngập):**
   $$T_{\text{unified}} = T_{\text{dry}} \times \Phi_{\text{water}} = 156\,\text{s} \times 2.11 = \mathbf{329.2\,\text{giây}}$$
   *(Xe bị phạt thêm tới $173.2\,\text{giây}$, trong đó 60 giây đứng yên chờ đèn đỏ bị thổi phồng thành $60 \times 2.11 = 126.6\,\text{giây}$!)*

2. **Nếu BÓC TÁCH RỜI MINH BẠCH (Cách làm của SmartRoute):**
   $$T_{\text{decoupled}} = \Big( T_{\text{transit}} \times \Phi_{\text{water}} \Big) + d_{\text{signal}} = (96 \times 2.11) + 60 = 202.6 + 60 = \mathbf{262.6\,\text{giây}}$$

$$\textbf{Sai số méo mó do Gom T gây ra} = \frac{329.2 - 262.6}{262.6} \approx \mathbf{+25.4\%}$$

> **Kết luận của Phe Phản biện:** Việc gom $T$ làm một làm **thổi phồng thời gian di chuyển ảo thêm hơn $25\%$**. Hệ quả là thuật toán $A^*$ sẽ đánh giá sai hoàn toàn chi phí, coi một đoạn đường lội nước an toàn thành một đoạn đường tắc nghẽn nghiêm trọng, từ đó đưa ra lộ trình đi vòng xa gấp đôi một cách phi lý!

---

### 2.4. ĐỒNG THUẬN KỸ THUẬT (FINAL CONSENSUS)
Sau quá trình tranh luận gay gắt, toàn bộ 3 Sub-groups đã thống nhất kiến trúc chuẩn:

1. **Về mặt Toán học & Mô hình:** Bắt buộc **BÓC TÁCH HOÀN TOÀN** thành 2 thành phần độc lập:
   $$T_{\text{travel}}(e, t) = T_{\text{transit}}(e, t) + d_{\text{signal}}(v, t)$$
   * $T_{\text{transit}}(e, t) = \frac{\text{Length}(e)}{V_{\text{real}}(e, t)}$ với $V_{\text{real}} = \frac{V_{\text{base}} \cdot C_{\text{traffic}}}{\Phi_{\text{water}}}$ (chịu lực cản nước).
   * $d_{\text{signal}}(v, t) = \frac{R_v^2}{2(R_v + G_v)} \cdot C_{\text{traffic}}(t)$ (mô hình Webster, đứng yên $V=0$).
2. **Về mặt Kỹ thuật giải quyết nút thắt cho Blue Team (Hiệu năng):**
   * Không tính toán lại chu kỳ đèn đỏ dynamically trong hot-loop của $A^*$.
   * Thay vào đó, **tiền xử lý (Pre-process)** độ trễ $d_{\text{signal}}$ tại các nút giao có gắn đèn trên OpenStreetMap, lưu trữ vào cấu trúc **Bảng băm (Hash Table) trong RAM**.
   * Khi $A^*$ duyệt qua đỉnh $v$, việc tra cứu $d_{\text{signal}}$ chỉ tốn thời gian **$O(1)$**, giữ trọn vẹn tốc độ duyệt đỉnh dưới 45ms.

---

## ⚡ 3. HAI CUỘC TRANH BIỆN PHỤ TRỢ QUAN TRỌNG KHÁC

### 🥊 Debate 2: "Hard Safety Gate vô cực ($W = +\infty$)" VS "Soft Penalty (chỉ phạt $10.000\text{s}$)"
* **Phe Blue (Thuật toán):** Đòi dùng Soft Penalty để đồ thị không bao giờ bị ngắt kết nối, tránh trường hợp app báo lỗi `No Route Found` khiến tài xế bực bội.
* **Phe Red (Vật lý & An toàn):** Phản bác rằng nước ngập sâu quá gầm xe $H \ge H_{\text{safe}}$ (ví dụ 60cm) là khu vực tử thần gây thủy kích và có thể cuốn trôi xe. Nếu dùng Soft Penalty, khi không còn đường khô nào khác, app sẽ "xui" người dùng lao vào vùng nước sâu.
* **🤝 Đồng thuận:** **Thiết kế 2 tầng (Two-Tier Architecture):**
  * Tầng 1: Nếu $H \ge H_{\text{safe}} \implies W = +\infty$ (Cắt tỉa tuyệt đối, bảo vệ tính mạng người dùng).
  * Tầng 2: Nếu $H < H_{\text{safe}} \implies$ Áp dụng Soft Penalty kết hợp hệ số $\alpha$.

---

### 🥊 Debate 3: "Thời gian hiển thị trên App (ETA) có được cộng $\text{RiskPenalty}$ không?"
* **Phe Red (An toàn):** Muốn cộng cả $\text{RiskPenalty}$ vào ETA hiển thị trên app để số phút nhảy lên thật to, dọa người dùng sợ mà tự giác né vũng nước.
* **Phe Green (Kiểm định):** Phản bác rằng làm vậy là "nói dối người dùng". Nếu app báo đi 1km mất 45 phút trong khi thực tế chạy chỉ mất 10 phút, người dùng sẽ lập tức xóa app vì nghĩ app tính giờ sai.
* **🤝 Đồng thuận:** Ra đời nguyên tắc **Phân rã thuộc tính tường minh (Explainable Attribution Matrix)**:
  * Trong thuật toán tìm đường ($A^*$): Dùng hàm chi phí $\text{Cost} = \alpha\, T_{\text{travel}} + (1 - \alpha)\,\text{RiskPenalty}$.
  * Trên màn hình hiển thị (User UI): **Chỉ hiển thị ETA vật lý thực** $\text{ETA} = T_{\text{transit}} + d_{\text{signal}}$. Rủi ro ngập nước sẽ được cảnh báo bằng Huy hiệu trực quan (Badge cảnh báo: *"Tiết kiệm 1.7 phút nhưng có rủi ro ngập 15cm"*).

---

## 📋 4. KỊCH BẢN THỬ NGHIỆM ĐA TÌNH HUỐNG (3 SCENARIOS $\times$ 3 PRESETS)

Để chứng minh tính đúng đắn của việc bóc tách $T$ và cơ chế $\alpha$, nhóm đã đưa 3 cấu hình người dùng vào 3 kịch bản ngập đô thị:

| Kịch bản kiểm thử | Hành vi Xe máy ($H_{\text{safe}} = 20\text{cm}$) | Hành vi Xe SUV ($H_{\text{safe}} = 50\text{cm}$) | Giá trị kiểm chứng đồ án |
| :--- | :--- | :--- | :--- |
| **Case 1: Ngập sâu vượt ngưỡng**<br>($H = 30\text{cm} - 60\text{cm}$) | **Cả 3 chế độ đều đi vòng.**<br>(Hard Gate $W = +\infty$) | **Cả 3 chế độ đều đi vòng.**<br>(Hard Gate $W = +\infty$) | **An toàn tuyệt đối (0% thủy kích):** Kể cả người dùng chọn *Time-First* ($\alpha = 0.85$), Hard Gate vẫn phủ quyết, không cho phép liều mạng. |
| **Case 2: Ngập nông trong giới hạn**<br>($H = 15\text{cm}$, đường vòng xa hơn 1.6km) | **Cả 3 chế độ đều đi vòng.**<br>(15cm đã chiếm 75% gầm xe máy $\implies$ rủi ro chết máy cực lớn). | **Phân hóa rõ rệt:**<br>• $\alpha = 0.1$: Đi vòng bảo vệ xe.<br>• $\alpha = 0.85$: Lội qua, tiết kiệm 1.7 phút.<br>• $\alpha = 0.5$: Cân nhắc chi phí. | **Cá nhân hóa thông minh:** Chứng minh việc bóc tách $T$ giúp tính chính xác 104 giây tiết kiệm được, phục vụ đúng tâm lý người lái. |
| **Case 3: Đường vòng kẹt xe nặng**<br>($H = 12\text{cm}$, đường vòng kẹt +15 phút) | **Vẫn kiên quyết đi vòng.**<br>(An toàn xe máy > thời gian). | **Cả Balanced và Time-First chọn lội nước.**<br>Chỉ Vehicle-First cực đoan mới chịu kẹt xe 15 phút. | **Tính thích ứng linh hoạt:** Thuật toán tự lật trạng thái khi chi phí chờ đợi ở đường khô vượt quá chi phí rủi ro lội nước. |

---

## 🎤 5. KỊCH BẢN DIỄN TẬP BẢO VỆ TRƯỚC GIẢNG VIÊN (MOCK DEFENSE DIALOGUE)

Khi thầy cô đặt câu hỏi về kiến trúc và cách làm việc nhóm, các thành viên sẽ phối hợp trả lời theo đúng phân vai:

> **Giảng viên hỏi:** *"Tại sao các em không dùng luôn công thức tính thời gian trung bình của Google Maps cho đơn giản mà lại phải bóc tách $T_{\text{transit}}$ và $d_{\text{signal}}$ ra làm gì cho phức tạp đồ thị?"*

* **Đặng Thanh Toàn (Sub-group 1 - Đại diện góc nhìn Vật lý) đứng dậy trả lời:**
  > *"Thưa thầy cô, ban đầu nhóm em cũng dự định làm giống Google Maps để thuật toán chạy nhẹ nhất. Nhưng qua quá trình tranh biện nội bộ, nhóm nhận ra nếu gộp chung, chúng em sẽ mắc **sai số vật lý nghiêm trọng lên tới hơn 25%**.*
  > *Lực cản thủy lực của nước $\Phi_{water}$ chỉ tác dụng khi xe đang thực sự lăn bánh rẽ nước ($V > 0$). Khi xe dừng đèn đỏ ($V = 0$), xe đứng yên hoàn toàn nên lực cản nước bằng 0.*
  > *Nếu gom chung lại, chúng em vô tình bắt thời gian xe đứng chờ đèn đỏ cũng phải chịu lực cản của nước, làm thời gian lội nước bị tính đội lên sai lệch hoàn toàn."*

* **Đỗ Viết Hoàng Long (Sub-group 2 - Đại diện góc nhìn Thuật toán) bổ sung:**
  > *"Và để giải quyết bài toán hiệu năng mà không làm chậm thuật toán $A^*$, nhóm em đã áp dụng giải pháp tiền xử lý (pre-process) thời gian đèn tín hiệu theo mô hình Webster và lưu vào bảng băm (hash table) trong RAM. Nhờ đó, $A^*$ tra cứu độ trễ đèn đỏ chỉ mất độ phức tạp $O(1)$, vừa bảo đảm tính đúng đắn vật lý, vừa giữ thời gian tìm đường dưới 45ms."*

* **Phạm Trung Duy (Sub-group 3 - Đại diện góc nhìn Đo đạc) chốt hạ:**
  > *"Chính nhờ việc bóc tách tường minh này, hệ thống mới xây dựng được **Explainable Attribution Matrix (Slide 5)**, giúp phân định rành mạch giữa thời gian vật lý thực tế hiển thị trên app và chi phí ảo nắn đường đi, đạt sai số MAPE dưới 8% trên toàn mạng lưới."*
