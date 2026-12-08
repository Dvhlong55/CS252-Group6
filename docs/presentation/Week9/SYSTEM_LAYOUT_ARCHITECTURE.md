# KIẾN TRÚC & BỐ CỤC TOÀN DIỆN HỆ THỐNG SMARTROUTE (WEEK 09)
## TỔNG HỢP BỐ CỤC BỘ SLIDE THUYẾT TRÌNH & BỐ CỤC GIAO DIỆN WEB DEMO

**Dự án:** SmartRoute — Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time  
**Nhóm:** Nhóm 06 — Lớp APCS / CS252 (HCMUS)  
**Tác giả:** Đỗ Viết Hoàng Long (25125024) — Team Leader  

---

# PHẦN I: BỐ CỤC BỘ SLIDE THUYẾT TRÌNH (8 SLIDES CHUẨN BEAMER 16:9)

> Toàn bộ slide được thiết kế theo phong cách Card-based hiện đại (tỉ lệ 16:9), tuân thủ tuyệt đối quy tắc: **Không viết văn suông, mọi dữ liệu đưa vào Card có viền và màu sắc nhận diện**.

```
+--------------------------------------------------------------------------------------------------------+
|                                  TIÊU ĐỀ SLIDE (Header Banner & Course Badge)                          |
+--------------------------------------------------------------------------------------------------------+
|  CỘT TRÁI (49% Width):                               |  CỘT PHẢI (49% Width):                          |
|  [ Card 1: Vấn đề / Khái niệm / Quan sát ]           |  [ Card 2: Mô hình Toán / Tối ưu hóa ]          |
|  - Tiêu đề Card màu Primary Dark                     |  - Công thức trọng tâm                          |
|  - Bullet points ngắn gọn                            |  - Điều kiện biên / Ràng buộc an toàn           |
|                                                      |                                                 |
|  [ Card 3: Minh chứng / Dữ liệu mẫu ]                |  [ Card 4: Cơ chế Phân rã / Giải thuật ]        |
+--------------------------------------------------------------------------------------------------------+
```

---

### SLIDE 1: Abstraction of Problem Definition into Formal Specification (Phần 1)
* **Tiêu đề Slide:** `Abstraction of Problem Definition into Formal Specification`
* **Phụ đề:** `Human-Language Framing, Sample I/O & Constrained Optimization Objective`
* **Bố cục 2 Cột (2-Column Card Layout):**
  * **CỘT TRÁI (49%):**
    * **Card 1 — Phát biểu bài toán bằng ngôn ngữ tự nhiên (Human-Language Framing):**
      * Định dạng: Đoạn văn chuẩn 3–4 dòng theo công thức giảng viên yêu cầu:
        *"Our project allows the commuter to enter or speak their origin, destination, departure time, and vehicle model (or report flood incidents hands-free), and our system will ingest real-time tidal harmonics, NASA DEM road elevations, crowd reports, and signal delays, solve a risk-constrained optimal path, and display the optimal turn-by-turn route, ETA decomposition, and flood hazard warnings to the user."*
    * **Card 2 — Ví dụ minh họa thực tế (Concrete Sample Input $\to$ Sample Output):**
      * *Sample Input:* Xuất phát: Ngã tư Hàng Xanh, Đích: Landmark 81, Giờ đi: `17:30`, Xe: Honda Vision ($H_{\text{safe}} = 20\,\text{cm}$). Trạng thái: Triều Phú An $1.72\,\text{m}$, Mưa $45\,\text{mm/h}$, Nguyễn Hữu Cảnh ngập $35\,\text{cm}$.
      * *Sample Output:* Tuyến an toàn $P^*$ (Điện Biên Phủ $\to$ Nguyễn Văn Thương $\to$ Landmark 81), $\text{ETA} = 14.8\,\text{phút}$ ($T_{\text{transit}} = 10.2' + T_{\text{signal}} = 4.6'$), Mực nước cực đại trên tuyến $6.2\,\text{cm} < 20\,\text{cm}$ (né hoàn toàn điểm ngập $35\,\text{cm}$).
  * **CỘT PHẢI (49%):**
    * **Card 3 — Mô hình tối ưu hóa có ràng buộc (Constrained Optimization Formulation):**
      * *Mục tiêu tìm kiếm đường dẫn ($A^*$ Objective):*
        $$\min_{P \in \mathcal{P}_{A \to B}} \sum_{e \in P} \Big[ \alpha\, T_{\text{travel}}(e, t) + (1 - \alpha)\,\text{RiskPenalty}(e, t) \Big]$$
      * *Phân rã thời gian di chuyển vật lý:* $T_{\text{travel}}(e, t) = T_{\text{transit}}(e, t) + T_{\text{signal}}(v, t)$
      * *Ràng buộc an toàn cứng (Hard-Constraint Gate):* $\forall e \in P, \; H_{\text{water}}(e, t) < H_{\text{safe}}$. Nếu vượt quá: $W(e, t) = \infty$.

---

### SLIDE 2: Abstraction of Problem Definition into Formal Specification (Phần 2)
* **Tiêu đề Slide:** `Abstraction of Problem Definition into Formal Specification`
* **Phụ đề:** `Comprehensive Input/Output Catalog & Formal Mathematical Data Types`
* **Bố cục 2 Cột (2 Bảng Ma Trận Dữ Liệu):**
  * **CỘT TRÁI (49%) — Formal Input Catalog:**
    * Bảng 3 cột: `Thực thể đầu vào` | `Miền toán học` | `Kiểu dữ liệu lập trình`:
      1. Tọa độ $(A, B)$ | $\mathbb{R}^2 \times \mathbb{R}^2$ | `tuple[float, float]` (WGS84)
      2. Mốc thời gian $t_0$ | $\mathbb{T} = [0, 86400) \times \text{Date}$ | `datetime / ISO-8601`
      3. Độ chịu ngập xe $H_{\text{safe}}$ | $\mathbb{R}^+ \subset [0.10, 1.20]\,\text{m}$ | `float` (auto-infer từ Tier)
      4. Mạng lưới đồ thị $G$ | $G = (V, E, W(t))$ | `MultiDiGraph` ($|V|=9654, |E|=21928$)
      5. Cao độ mặt đường $z(e)$ | $\mathbb{R} \subset [-1.5, 30.0]\,\text{m}$ | `float` (NASA FABDEM GeoTIFF)
      6. Mực nước trạm triều $H_{\text{tide}}$ | $\mathbb{R} \subset [0.0, 2.5]\,\text{m}$ | `float` (Harmonics Phú An)
      7. Vũ lượng mưa $R(t)$ | $\mathbb{R}^+ \subset [0, 150]\,\text{mm/h}$ | `float` (Open-Meteo / GEE)
      8. Báo cáo cộng đồng $\{r_i\}$ | $\mathcal{R} \subset \mathbb{R}^2 \times \mathbb{T} \times \mathcal{H} \times \mathbb{R}^+$ | `list[HazardReport]`
      9. Trọng số ưu tiên $\alpha$ | $[0.0, 1.0]$ | `float` (Profile người lái)
  * **CỘT PHẢI (49%) — Formal Output Catalog & Guaranteed Contract:**
    * Bảng 3 cột: `Thực thể đầu ra` | `Miền toán học` | `Kiểu dữ liệu lập trình`:
      1. Lộ trình tối ưu $P^*$ | $P^* \in \mathcal{P}_{A \to B}(G)$ | `list[int]` (Dãy ID Node OSM)
      2. Đường cong hình học | $\mathcal{C} \subset \mathbb{R}^2 \times \dots \times \mathbb{R}^2$ | `GeoJSON LineString` (6 số thập phân)
      3. Thời gian lăn bánh $T_{\text{transit}}$ | $\mathbb{R}^+\,(\text{giây})$ | `float` (Vận tốc cơ sở $\times \gamma(H_w)$)
      4. Chờ đèn đỏ $T_{\text{signal}}$ | $\mathbb{R}^+\,(\text{giây})$ | `float` (Webster hàng đợi chu kỳ)
      5. Tổng thời gian ETA | $\mathbb{R}^+\,(\text{phút})$ | `float` ($T_{\text{transit}} + T_{\text{signal}}$)
      6. Mực nước lớn nhất | $\mathbb{R}^+ \subset [0, H_{\text{safe}})\,\text{cm}$ | `float` ($\max_{e \in P^*} H_{\text{water}}$)
      7. Tuyến so sánh $\{P_1, P_2, P_3\}$ | $\mathcal{P}^3$ | `list[RouteObject]`
      8. Cảnh báo giọng nói | $\mathcal{A} \subset \mathbb{R}^2 \times \text{Text}$ | `list[TTSAlert]` ($150\,\text{m}$ perimeter)
      9. Giờ khởi hành vàng | $\mathbb{T} \times \mathbb{R}^+$ | `dict` ($t^*$ golden window vs ETA)

---

### SLIDE 3: Pillar 2 · Real-World Pattern Recognition $\to$ Solution Linkages (Phần 1)
* **Tiêu đề Slide:** `Pillar 2 · Real-World Pattern Recognition to Solution Linkages`
* **Phụ đề:** `Part 1: Hydrodynamic & Traffic Dynamics to System Decomposition Link`
* **Bố cục 2 Cột Đối Xứng:**
  * **CỘT TRÁI — Pattern 1: Chu kỳ bán nhật triều sông Sài Gòn:**
    * *Quan sát thực tế:* Triều dâng rút 2 lần/ngày (chu kỳ $12.42\,\text{h}$), đỉnh đạt $1.65 - 1.75\,\text{m}$.
    * *Giải pháp tương ứng:* Hồi quy điều hòa Fourier 4 thành phần thiên văn ($M_2, S_2, K_1, O_1$).
    * *Hiện thực hệ thống:* Tích hợp vào **Module M5 (Hydrology Snapshot)**, kết hợp cao độ vệ tinh NASA FABDEM V1-2 và vũ lượng mưa.
  * **CỘT PHẢI — Pattern 2: Đứng chờ đèn đỏ ($V=0$) khác Lội nước di chuyển ($V>0$):**
    * *Quan sát thực tế:* Trạng thái vật lý xe dừng chờ đèn đỏ tại giao lộ hoàn toàn độc lập với lực cản thủy động học khi xe lăn bánh trong nước ngập.
    * *Giải pháp tương ứng:* Mô hình hàng đợi Webster tại nút giao + Đường cong giảm tốc phi tuyến $\gamma(H_w)$ trên cung đường.
    * **CHỈ RÕ LIÊN KẾT PHÂN RÃ (DIRECT DECOMPOSITION LINKAGE):** Pattern này trực tiếp quyết định việc **Phân rã $T_{\text{travel}}$ thành 2 bài toán con tách biệt**:
      1. Cản nước trên cung đường: hàm liên tục theo độ sâu $\gamma(H_w)$.
      2. Chờ đèn tín hiệu: trạng thái hàng đợi rời rạc độc lập với chiều dài đoạn đường.

---

### SLIDE 4: Pillar 2 · Real-World Pattern Recognition $\to$ Solution Linkages (Phần 2)
* **Tiêu đề Slide:** `Pillar 2 · Real-World Pattern Recognition to Solution Linkages`
* **Phụ đề:** `Part 2: Crowdsourcing, Departure-Time Optimization & Multi-Modal Transfers`
* **Bố cục 2 Cột Đối Xứng:**
  * **CỘT TRÁI — Pattern 3: Cụm không-thời gian của tin báo ngập cộng đồng:**
    * *Quan sát thực tế:* Tin báo từ người dân xuất hiện dồn dập tại các điểm nghẽn và nhanh chóng hết hạn khi triều rút.
    * *Giải pháp tương ứng:* Bộ lọc đồng thuận $P7$ (bán kính $R \le 150\,\text{m}$, cửa sổ $\Delta t \le 45\,\text{phút}$, yêu cầu $\ge 2$ xác nhận độc lập).
    * **CHỈ RÕ LIÊN KẾT PHÂN RÃ (DIRECT DECOMPOSITION LINKAGE):** Quyết định việc **Phân rã hệ thống thành 2 cấu trúc dữ liệu tách biệt**:
      1. Đồ thị nền OpenStreetMap tĩnh ($9654$ đỉnh, $21928$ cạnh) lưu bất biến trên RAM.
      2. Lớp phủ động (Ephemeral Delta Overlay $\Delta G(t)$) là bảng băm tự tiêu biến theo thời gian TTL, không bao giờ phải rebuild lại toàn bộ đồ thị.
  * **CỘT PHẢI — Pattern 4 & 5 (Tăng chiều sâu Thinking Difficulty):**
    * *Pattern 4 (Độ nhạy giờ khởi hành):* Xuất phát sớm/muộn 20–30 phút có thể né trọn đỉnh triều $\to$ Giải pháp: Thuật toán quét cửa sổ thời gian $[t_0, t_0 + \Delta T]$ tìm $t^*$ tối ưu.
    * *Pattern 5 (Điểm nghẽn bán đảo Thanh Đa):* Thanh Đa chỉ có độc đạo cầu Kinh Thanh Đa, khi ngập sẽ có $9\%$ chuyến báo `NO_SAFE_ROUTE` $\to$ Giải pháp: Chuyển tiếp đa phương thức sang Hub trung chuyển an toàn ($V_{\text{hub}}$: Bến xe Miền Đông, Hàng Xanh, Metro Line 1).

---

### SLIDE 5: Pillar 1 · Core Problem Decomposition
* **Tiêu đề Slide:** `Pillar 1 · Core Problem Decomposition`
* **Phụ đề:** `Decomposing Urban Flood Navigation into 3 Independent Modular Sub-Problems`
* **Bố cục 3 Cột (3-Card Horizontal Layout):**
  * **Card 1 (Sub-problem 1) — Static Graph Search:**
    * Mạng lưới tĩnh $G=(V, E)$ mô hình hóa hình học đường, chiều dài $L_e$, tốc độ tối đa $V_{\text{base}}$.
    * Nhúng cao độ NASA FABDEM $z(e)$ lên 21,928 cạnh; tính toán offline sẵn, không tiêu tốn tài nguyên thời gian thực.
  * **Card 2 (Sub-problem 2) — Hydrodynamics & Signals:**
    * Thời gian chờ đèn đỏ $T_{\text{signal}}$ (Webster) tại các ngã 3, ngã 4 ($V=0$).
    * Lực cản thủy động học $T_{\text{transit}}$ với hệ số triệt tiêu vận tốc $\gamma(H_w)$.
    * Cổng kiểm soát ngập: $H_{\text{water}}(e, t) \ge H_{\text{safe}} \implies W(e, t) = \infty$.
  * **Card 3 (Sub-problem 3) — Live Delta Overlay:**
    * Bộ trích xuất ngôn ngữ tự nhiên LLM / Regex bóc tách tin báo giọng nói & văn bản.
    * Bộ lọc đồng thuận $P7$ chống spam, tin báo ảo.
    * Bảng đè trọng số tạm thời trong RAM với chu kỳ sống 45 phút.

---

### SLIDE 6: Pillar 4 · Algorithm Design & Dynamic A* Optimization
* **Tiêu đề Slide:** `Pillar 4 · Algorithm Design & Dynamic A* Optimization`
* **Phụ đề:** `Consistent Heuristic, Admissibility Proof & Fallback Resiliency`
* **Bố cục 2 Cột:**
  * **CỘT TRÁI — Thuật toán $A^*$ Động & Chứng minh Heuristic:**
    * Hàm đánh giá: $f(u) = g(u) + h(u, B)$
    * Chi phí tích lũy: $g(u) = \sum_{e \in P_{A \to u}} W(e, t_i, H_{\text{safe}})$
    * Heuristic chấp nhận được: $h(u, B) = \alpha \cdot \frac{d_{\text{Euclidean}}(u, B)}{V_{\text{max}}}$
    * *Bảo đảm tối ưu (Optimality Guarantee):* Vì $V(e) \le V_{\text{max}}$ và $\gamma(H_w) \le 1$, bất đẳng thức $h(u, B) \le g^*(u, B)$ luôn được thỏa mãn chặt chẽ (admissible & consistent).
  * **CỘT PHẢI — Chuỗi 3 tầng Fallback & Đối chứng SciPy Dijkstra:**
    * *Tầng 1:* Microservice thời gian thực (giải $A^*$ trên 21,928 cạnh trong $< 45\,\text{ms}$).
    * *Tầng 2:* Graph Engine nhúng trực tiếp trong trình duyệt JavaScript chạy offline khi mất kết nối mạng.
    * *Tầng 3:* **Chứng minh tương đương qua 56,448 truy vấn với SciPy Sparse Dijkstra:** Tỉ lệ lệch tuyến tuyệt đối bằng $0.0000\%$ ($56,448 / 56,448$ khớp đường đi).
    * Bộ test thực nghiệm: 686 unit tests, 39 routing tests, 3 kịch bản ngập lụt $\to$ **100% PASS**.

---

### SLIDE 7: System Demonstration & Post-Presentation Features
* **Tiêu đề Slide:** `System Demonstration & Post-Presentation Features`
* **Phụ đề:** `Bilingual UI, Departure Time Advisor, AI Natural Language Assistant & RSS Ingestion`
* **Bố cục 3 Cột (Tính năng nâng cấp thực tế):**
  * **Cột 1 — AI Assistant & Voice Telemetry:** Ô tìm kiếm ngôn ngữ tự nhiên (tự trích xuất địa điểm, giờ đi, xe kèm Guardrails confidence $98\%$), nút Mic tròn 1 chạm/2 chạm rảnh tay, cảnh báo âm thanh TTS tiếng Việt trong bán kính $150\,\text{m}$.
  * **Cột 2 — Departure Optimization:** Bộ khuyến nghị Giờ Vàng quét 2 giờ tiếp theo, biểu đồ thanh so sánh ETA và độ ngập, cơ chế chuyển tiếp $V_{\text{hub}}$ khi cô lập.
  * **Cột 3 — Live Radar & RSS Ingestion:** Chuyển đổi song ngữ $\text{VI} \rightleftharpoons \text{EN}$ tức thì, danh sách điểm ngập tinh gọn (`🌊`), nút "⚡ Bơm mưa đột ngột" mô phỏng né ngập tức thời tại Point of No Return.

---

### SLIDE 8: Project Summary & Research Contribution
* **Tiêu đề Slide:** `Project Summary & Research Contribution`
* **Phụ đề:** `Computational Thinking Deliverables · Group 06 · APCS/CS252`
* **Bố cục 2 Cột:**
  * **CỘT TRÁI — Danh sách thành viên & Đóng góp:**
    * Đỗ Viết Hoàng Long (Leader): Kiến trúc tổng thể, Giao diện Web, Điều phối dữ liệu đối chứng.
    * Nguyễn Thái Bảo: Định tuyến đồ thị động $A^*$, Graph builder, Temporal routing.
    * Lê Quang Nguyên Phúc: Trích xuất tin báo LLM/Regex, Guardrails, Delta overlay.
    * Phạm Trung Duy: Lọc đồng thuận $P7$, Danh mục chịu ngập 138 xe máy/ô tô.
    * Trần Đức Toàn: Mô hình đèn tín hiệu Webster, Cảnh báo hầm chui nguy hiểm.
    * Phạm Tiến Dũng: Cao độ vệ tinh NASA DEM, Hiệu chuẩn thủy văn triều dâng.
    * Đặng Thanh Toàn: Đo kiểm đối chứng thực địa Google Maps, Bộ metrics đánh giá.
  * **CỘT PHẢI — Minh chứng khoa học & Liên kết:**
    * GitHub Repo: `https://github.com/Dvhlong55/CS252-Group6` (nhánh chính thức: `demo_fix`).
    * Hồ sơ nộp bài: `report/Week8_MVP/Group06.zip`.
    * Tỉ lệ test: $100\%$ vượt qua toàn bộ 686 test case.

---

# PHẦN II: BỐ CỤC GIAO DIỆN HỆ THỐNG WEB / DEMO (`smartroute_demo.html`)

Giao diện được xây dựng theo phong cách **Apple Maps / Google Maps hiện đại** trên nền bản đồ Leaflet toàn màn hình với các panel điều khiển nổi (Floating Glassmorphism Panels):

```
+--------------------------------------------------------------------------------------------------------+
|  [ FLOATING SEARCH PANEL (Top Left) ]                                       [ TOP ACTIONS (Top Right) ]|
|  +-----------------------------------------------------------------------+  +------------------------+ |
|  | [Icon] SmartRoute                    [📊 Giờ Vàng] [📰 RSS] [🌊 5] [👤] |  | [VI ⇄ EN] Ngôn ngữ     | |
|  +-----------------------------------------------------------------------+  +------------------------+ |
|  | [ 💬 Hỏi AI: 'Từ Hàng Xanh qua Landmark 81 lúc 5h...'        ] [✨ AI] |                            |
|  | [✨ AI Guardrails Badge: 98% Confidence | Honda Vision | 17:30      ] |                            |
|  |                                                                       |                            |
|  | [o] Điểm đi: [ Ô gõ tìm kiếm Google Maps (75 đoạn đường)   ] [📍] [x] |                            |
|  | [|]                                                                   |                            |
|  | [•] Điểm đến:[ Ô gõ tìm kiếm Google Maps (75 đoạn đường)   ] [📍] [x] |                            |
|  |                                                                       |                            |
|  | [🕒 Now] [ Ngày: 2026-11-21 ] [ Giờ: 17:30 ]                          |                            |
|  |                                                                       |                            |
|  | [ 🚗 Bắt đầu hành trình (Simulate) ]      [ ⚡ Bơm mưa đột ngột ]     |                            |
|  +-----------------------------------------------------------------------+                            |
|                                                                                                        |
|                                     BẢN ĐỒ TƯƠNG TÁC (LEAFLET MAP)                                     |
|                      - Tuyến an toàn màu Xanh lá (Có Bubble Callout: 14.8 phút)                         |
|                      - Tuyến so sánh khi khô nét đứt Đỏ (Ngập 35cm trên Nguyễn Hữu Cảnh)                |
|                      - 5 Vùng trũng thủy văn tô màu Xanh dương bán trong suốt                           |
|                      - Con trỏ xe điều hướng (Navigation Puck) xoay theo góc đường                      |
|                                                                                                        |
|  [ FLOATING VOICE MIC FAB (Bottom Right) ]                                                             |
|  +---------------------------------------+                                                             |
|  |   (( 🎙️ ))  Chạm 1 lần: Mở Modal       |                                                             |
|  |             Chạm 2 lần: Thu âm tức thì |                                                             |
|  +---------------------------------------+                                                             |
+--------------------------------------------------------------------------------------------------------+
```

---

### 1. Bảng Tìm Kiếm Nổi (Floating Search & Routing Panel — Góc Trên Trái)
* **Header Bar:**
  * Logo SmartRoute + Tóm tắt lộ trình rút gọn khi thu nhỏ (`Hàng Xanh ➔ Landmark 81`).
  * Nút thu gọn / mở rộng bảng (`topToggleBtn`).
  * **Cụm 4 nút công cụ:**
    1. `📊` **Departure Advisor:** Mở biểu đồ giờ khởi hành vàng.
    2. `📰` **RSS Scanner:** Mở danh sách bài báo ngập lụt thực tế.
    3. `🌊` **Flood Badge:** Hiển thị số lượng điểm ngập đang hoạt động theo thời gian thực.
    4. `👤` **Vehicle & Settings:** Chọn phương tiện và chuyển đổi ngôn ngữ.
* **Thanh Trợ lý AI (AI Natural Language Query Bar):**
  * Ô nhập text tự nhiên: `"Từ Hàng Xanh qua Landmark 81 lúc 5h chiều bằng Vision"`.
  * Nút `✨ AI`: Gọi parser bóc tách tự động và hiển thị badge màu tím **AI Guardrails (98% confidence)** xác nhận điểm đi/đến, loại xe và giờ đi.
* **Bộ Ô Tìm Kiếm Điểm Đi / Điểm Đến (Google Maps Combobox):**
  * Tích hợp bộ gõ tìm kiếm trực tiếp với 84 địa điểm (gồm 75 phân đoạn đường thực tế chia *Đoạn đầu / Đoạn giữa / Đoạn cuối*).
  * Nút `📍` ghim nhanh tọa độ trực tiếp từ bản đồ Leaflet.
  * Nút `✕` xóa nhanh để gõ địa chỉ mới.
* **Bộ Chọn Ngày & Giờ (Hydrology Connected):**
  * Nút `🕒` (Now): Nhận diện ngày giờ hiện tại.
  * Bộ chọn ngày (`departureDateInput`) và giờ (`departureTimeInput`) kết nối trực tiếp mô hình thủy văn Phú An + NASA DEM.
* **Thanh Nút Hành Động:**
  * Nút xanh chính: `Bắt đầu hành trình` (Kích hoạt mô phỏng con trỏ xe chạy thực tế).
  * Nút cam xuất hiện khi đang lái xe: `⚡ Bơm mưa đột ngột` (Mô phỏng ngập bất ngờ và tự động kích hoạt điểm rẽ thoát hiểm trước ngã rẽ Point of No Return).

---

### 2. Trung Tâm Thông Tin Hợp Nhất (Unified Information Hub Modal — 3 Tabs Hàng Ngang)
Thay thế 3 modal rời rạc và các nút rườm rà trên Header bằng 1 Modal trung tâm duy nhất với thanh điều hướng 3 tab hàng ngang (iOS Segmented Control):

1. **Tab 1: Khuyến nghị Giờ Khởi Hành Vàng (`infoTabAdvisor`):**
   * Hiển thị bảng so sánh 6 mốc thời gian ($+0', +15', +30', +45', +60', +90'$).
   * Vẽ thanh bar chart màu trực quan: Đỏ (Nguy cơ ngập sâu), Xanh dương (Bình thường), Xanh lá (**Giờ Vàng né đỉnh triều**).
   * Nút *"Áp dụng giờ vàng"* tự động điền mốc giờ tối ưu vào bộ định tuyến và đóng modal.
2. **Tab 2: Tổng Quan Điểm Ngập & Gầm Xe (`infoTabFlood`):**
   * Danh sách tinh gọn tên đường và độ sâu ngập (cm), so sánh trực tiếp với độ cao gầm xe người dùng: `Ngập 32cm (+12cm vs Honda Vision 20cm) [NGUY HIỂM]`.
   * Nút *"Xem trên bản đồ"* tự động phóng to bao quát tất cả vùng ngập.
3. **Tab 3: Tin Ngập Báo Chí RSS (`infoTabRss`):**
   * Liệt kê các bài báo chính thống đã bóc tách từ Tuổi Trẻ, VnExpress, Thanh Niên (Ung Văn Khiêm, D2, Quốc lộ 13).
   * Nút *"Nạp tin vào bản đồ"* đưa ngay các điểm ngập báo chí vào Delta Overlay.

---

### 3. Cột Công Cụ Tròn Nổi Bên Phải (Floating Action Rail)
Tổ chức thành 3 nút tròn chuẩn iOS đặt dọc theo mép phải màn hình, nằm đúng tầm ngón cái của người lái xe:

1. **[Nút 1 - Trên cùng] Trung Tâm Thông Tin (`fabInfoHubBtn`):**
   * Nút tròn màu trắng viền xám tinh tế, có gắn **badge số đỏ** hiển thị tổng số điểm ngập đang hoạt động.
   * Chạm vào: Mở ngay Modal Bảng tin tổng hợp 3 tab (Giờ vàng - Điểm ngập - Báo chí).
2. **[Nút 2 - Ở giữa] Trợ Lý AI Tìm Đường (`fabAiBtn`):**
   * Nút tròn màu tím gradient nổi bật với biểu tượng lấp lánh (Sparkles ✨).
   * Chạm vào: Bật/tắt thanh Flyout chat AI nổi để người dùng hỏi lộ trình tự nhiên (không còn che chắn bản đồ thường trực).
3. **[Nút 3 - Dưới cùng] Nút Báo Cáo Rảnh Tay Voice FAB (`fabReportBtn`):**
   * Nút tròn màu đỏ cam nổi bật.
   * Chạm 1 lần: Mở form báo cáo sự cố thủ công.
   * Nhấn giữ (Push-to-Talk > 320ms): Rung haptic nhẹ và tự động thu âm giọng nói tiếng Việt, thả tay để gửi báo cáo tức thì.
   * Tự động phát âm thanh cảnh báo TTS tiếng Việt và rung phản hồi khi xe đi vào bán kính $150\,\text{m}$ gần vùng ngập.

---

# PHẦN III: TỔNG KẾT MẠCH LẬP LUẬN LOGIC XUYÊN SUỐT (PIPELINE 6 BƯỚC)

1. **Observation:** Quan sát đời thực về triều cường bán nhật triều sông Sài Gòn, các điểm trũng ngập tại Bình Thạnh và hiện tượng xe chết máy do vượt mức chịu ngập.
2. **Pattern Recognition:** Rút ra quy luật toán học (chu kỳ triều 12.42h, lực cản nước $\neq$ hàng đợi đèn đỏ, tin báo suy giảm theo không gian/thời gian).
3. **Decomposition:** Chia bài toán lớn thành 3 bài toán con độc lập (Static Topology, Hydrodynamic Drag & Signal Delays, Dynamic Delta Overlay).
4. **Abstraction:** Lọc bỏ chi tiết thừa, chuẩn hóa về đồ thị $G(V, E, W)$, các miền toán học $\mathbb{R}^2, \mathbb{T}$ và kiểu dữ liệu chuẩn (`GeoJSON`, `MultiDiGraph`).
5. **Algorithm Design:** Thiết kế thuật toán $A^*$ động với heuristic Euclid nhất quán và admissible, bảo đảm tìm được nghiệm tối ưu toàn cục trong $<45\,\text{ms}$.
6. **Reasoning & Verification:** Đối chứng tương đương 100% với SciPy Dijkstra qua 56,448 truy vấn và 686 unit test thực nghiệm.
