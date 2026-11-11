# CHUYÊN ĐỀ KỸ THUẬT: BÓC TÁCH MÔ HÌNH HÓA THỜI GIAN LĂN BÁNH ($T_{\text{transit}}$), PHÂN RÃ CÁC THÀNH PHẦN THỜI GIAN VÀ CƠ CHẾ ĐỘ NHẠY THAM SỐ $\alpha$

---

## 1. Vấn Đề Cốt Lõi: Tại Sao $T_{\text{transit}}$ Không Phải Là Hàm Tuyến Tính Đơn Giản?

Trong hầu hết các hệ thống định tuyến cơ bản hoặc mô hình sách giáo khoa, thời gian lăn bánh trên một cạnh đường $e = (u, v)$ thường bị đơn giản hóa thành phép chia tĩnh:
$$T_{\text{transit}}(e) = \frac{\text{Length}(e)}{V_{\text{nominal}}}$$

Tuy nhiên, trong bối cảnh giao thông đô thị đặc thù tại TP.HCM (hỗn hợp xe máy chiếm ưu thế, triều cường, ngập cục bộ và nút giao dày đặc), **vận tốc tức thời của người điều khiển không bao giờ là hàm trơn (smooth function) hay một hằng số cố định**.

### 1.1. Các yếu tố gây biến thiên phi tuyến vi mô
1. **Sự gián đoạn cơ học khi lội nước (Hydrodynamic Drag / Fluid Resistance):**
   Khi mặt đường ngập trong ngưỡng chưa chết máy ($0.05\,\text{m} \le H_{\text{water}} < H_{\text{safe}}$), người lái không duy trì tốc độ định mức mà chủ động giảm ga, rà phanh để tránh tạo sóng nước tạt vào cổ hút gió, bugi hoặc làm té ướt các xe xung quanh. Vận tốc rớt thẳng từ $30 - 40\,\text{km/h}$ xuống $5 - 12\,\text{km/h}$.
2. **Sự phụ thuộc vào thời điểm chạm cạnh ($t_{\text{arrival}}$):**
   Vận tốc trên cạnh kế tiếp phụ thuộc hoàn toàn vào thời điểm phương tiện thực sự tới đầu cạnh đó:
   $$t_{\text{arrival}}(e) = t_0 + \sum_{e' \in \text{Path đến } e} W_{\text{eff}}(e', t')$$
   Nếu một cạnh trước đó bị trễ 90s do đèn đỏ, thời điểm đến cạnh sau bị dời lại, rơi trúng vào thời điểm đỉnh triều hoặc đỉnh mưa, làm thay đổi toàn bộ trạng thái vật lý của cạnh. Do đó, đồ thị bắt buộc phải là **Time-Dependent Directed Graph** $G = (V, E, W(t))$.
3. **Phân cấp hạ tầng OpenStreetMap (OSM Functional Classes):**
   Vận tốc cơ sở $V_{\text{base}}(e)$ phải phân bổ theo cấu trúc hạ tầng thực tế:
   - Primary / Boulevard (Đại lộ): $40 - 50\,\text{km/h}$.
   - Secondary / Tertiary (Đường nhánh đô thị): $30 - 35\,\text{km/h}$.
   - Residential / Service (Hẻm dân sinh, đường hẹp): $15 - 20\,\text{km/h}$.

---

## 2. Bóc Tách Chi Tiết Công Thức $T_{\text{transit}}(e, t)$

Thời gian lăn bánh thực tế của phương tiện khi đi qua cạnh $e$ tại thời điểm $t = t_{\text{arrival}}$ được tính toán:

$$T_{\text{transit}}(e, t) = \frac{\text{Length}(e)}{V_{\text{real}}(e, t)}$$

Trong đó, hàm vận tốc hiệu dụng $V_{\text{real}}(e, t)$ bị chiết giảm thông qua các thừa số nhân:

$$V_{\text{real}}(e, t) = \frac{V_{\text{base}}(e) \cdot C_{\text{traffic}}(t)}{\Phi_{\text{water}}(e, t)}$$

### 2.1. Thành phần vận tốc nền $V_{\text{base}}(e)$
Trích xuất từ OSM tag `highway`:
- `highway = primary`: $V_{\text{base}} = 45\,\text{km/h} \approx 12.5\,\text{m/s}$
- `highway = secondary`: $V_{\text{base}} = 35\,\text{km/h} \approx 9.72\,\text{m/s}$
- `highway = tertiary`: $V_{\text{base}} = 30\,\text{km/h} \approx 8.33\,\text{m/s}$
- `highway = residential`: $V_{\text{base}} = 20\,\text{km/h} \approx 5.56\,\text{m/s}$

### 2.2. Hệ số suy giảm khung giờ vĩ mô $C_{\text{traffic}}(t) \in (0, 1]$
Mô tả lưu lượng nền theo chu kỳ sinh hoạt:
$$C_{\text{traffic}}(t) = 1.0 - \beta \cdot \exp\left( - \frac{(t - t_{\text{peak}})^2}{2\sigma^2} \right)$$
- Giờ cao điểm sáng (07:30 - 08:30) & chiều (17:00 - 18:30): $C_{\text{traffic}} \approx 0.4 - 0.6$.
- Giờ thấp điểm: $C_{\text{traffic}} \approx 0.9 - 1.0$.

### 2.3. Hệ số cản trở thủy động lực học $\Phi_{\text{water}}(e, t)$ (Hydrodynamic Factor)
Xác định mức độ suy giảm vận tốc do mực nước $H_{\text{water}}(e, t)$:
$$\Phi_{\text{water}}(e, t) = \begin{cases} 
1.0, & \text{nếu } H_{\text{water}} < 0.05\,\text{m} \quad (\text{Mặt đường khô ráo hoặc ướt nhẹ}) \\
1.0 + 2.0 \cdot \left( \dfrac{H_{\text{water}} - 0.05}{H_{\text{safe}} - 0.05} \right), & \text{nếu } 0.05\,\text{m} \le H_{\text{water}} < H_{\text{safe}} \quad (\text{Vùng lội nước an toàn}) \\
+\infty, & \text{nếu } H_{\text{water}} \ge H_{\text{safe}} \quad (\text{Vùng nguy hiểm - Hard Gate})
\end{cases}$$

*Ví dụ minh họa tính toán:*
- Một đoạn đường `tertiary` dài $800\,\text{m}$, $V_{\text{base}} = 30\,\text{km/h} = 8.33\,\text{m/s}$.
- Thời gian chạy bình thường: $T_{\text{base}} = \frac{800}{8.33} = 96\,\text{s}$.
- Khi bị ngập triều $H_{\text{water}} = 0.30\,\text{m}$ đối với xe SUV ($H_{\text{safe}} = 0.50\,\text{m}$):
  $$\Phi_{\text{water}} = 1.0 + 2.0 \cdot \left( \frac{0.30 - 0.05}{0.50 - 0.05} \right) = 1.0 + 2.0 \cdot \frac{0.25}{0.45} \approx 2.11$$
- Vận tốc lăn bánh giảm còn: $V_{\text{real}} = \frac{30}{2.11} \approx 14.2\,\text{km/h}$.
- Thời gian lăn bánh thực tế tăng lên: $T_{\text{transit}} = 96 \times 2.11 \approx 202.7\,\text{s}$ (đội thêm hơn $1.7$ phút lăn bánh).

---

## 3. Ranh Giới Dứt Khoát Giữa $T_{\text{transit}}$ Và Các Thành Phần Thời Gian Khác

Để phục vụ module giải trình minh bạch chi phí (Explainable Attribution Matrix) và tránh tính trùng lặp chi phí (Double-Counting), hệ thống phân tách tổng thời gian thực tế $T_{\text{travel}}$ và chi phí tổng quát $W_{\text{eff}}$:

$$T_{\text{travel}}(e, t) = T_{\text{transit}}(e, t) + d_{\text{signal}}(v, t)$$

$$\text{Cost}(e, t) = \alpha \cdot T_{\text{travel}}(e, t) + (1 - \alpha) \cdot \text{RiskPenalty}(e, t)$$

| Ký hiệu | Tên gọi | Bản chất cơ học / toán học | Không bị nhầm lẫn với |
| :--- | :--- | :--- | :--- |
| **$T_{\text{transit}}(e, t)$** | Thời gian lăn bánh thuần túy (Rolling Transit Time) | Thời gian xe thực sự chuyển động qua chiều dài cạnh (đã bao gồm độ trễ do nước ngập nông $\Phi_{\text{water}}$ làm giảm vận tốc). | Không bao gồm thời gian dừng bánh $0\,\text{km/h}$ tại cột đèn giao thông. |
| **$d_{\text{signal}}(v, t)$** | Độ trễ dừng nút giao (Signal Waiting Delay) | Thời gian xe đứng yên hoàn toàn ($V = 0$) do chu kỳ đèn đỏ tại nút giao $v$, tính theo công thức độ trễ kỳ vọng Webster kết hợp hệ số quá tải. | Không gộp vào vận tốc trôi trung bình của cạnh như Google Maps. |
| **$\text{RiskPenalty}(e, t)$** | Phạt rủi ro ngập nước (Psychological / Safety Penalty) | Chi phí ảo (đơn vị tương đương giây) phản ánh áp lực tâm lý xót xe, sợ chết máy khi đi vào đoạn ngập sát ngưỡng an toàn. | Không phải thời gian vật lý xe chạy trên đường, chỉ dùng để định hướng tìm đường cho $A^*$. |
| **Hard Safety Gate** | Cắt tỉa cạnh (Pruning Gate) | Gán $W(e, t) = +\infty$ khi $H_{\text{water}} \ge H_{\text{safe}}$. | Không cho phép tham số $\alpha$ can thiệp khi đã vượt ngưỡng cơ học. |

### Chi tiết thành phần $d_{\text{signal}}(v, t)$ (Mô hình Webster kỳ vọng)
Được xác định tại các nút giao có gắn đèn tín hiệu trên OpenStreetMap:
$$d_{\text{signal}}(v, t) = \frac{R_v^2}{2(R_v + G_v)} \cdot C_{\text{traffic}}(t)$$
- $R_v$: Thời lượng đèn đỏ hiệu dụng (bao gồm pha vàng).
- $G_v$: Thời lượng đèn xanh.
- Nếu xe rẽ vào một cạnh không qua giao lộ có đèn, $d_{\text{signal}} = 0$.

---

## 4. Bóc Tách Chi Tiết Tham Số Tâm Lý $\alpha$ Và Kế Hoạch Mô Phỏng Monte Carlo

### 4.1. Định nghĩa và vai trò của $\alpha$
$\alpha \in [0, 1]$ là **Hệ số đánh đổi thời gian - rủi ro (User Risk-Aversion Factor)**:
- Khi $\alpha \to 1$ (*Time-first / Khẩn cấp*): Người dùng sẵn sàng chấp nhận rủi ro lội qua vùng nước nông ($H < H_{\text{safe}}$) để rút ngắn tối đa thời gian đến đích.
- Khi $\alpha \to 0$ (*Vehicle-first / Xót xe*): Người dùng muốn giữ xe tuyệt đối an toàn, hệ thống phạt nặng đoạn ngập nước và ép thuật toán tìm đường vòng khô ráo.

Hàm phạt rủi ro được chuẩn hóa:
$$\text{RiskPenalty}(e, t) = \begin{cases} 
0, & \text{nếu } H_{\text{water}} < 0.05\,\text{m} \\
T_{\text{base}}(e) \cdot K_{\text{risk}} \cdot \left( \dfrac{H_{\text{water}} - 0.05}{H_{\text{safe}} - 0.05} \right), & \text{nếu } 0.05\,\text{m} \le H_{\text{water}} < H_{\text{safe}}
\end{cases}$$
*(Trong đó $K_{\text{risk}} \ge 3.0$ là trọng số khuếch đại tâm lý sợ hư hỏng phương tiện).*

### 4.2. Quy trình kiểm chứng độ nhạy bằng mô phỏng Monte Carlo ($N = 1.000$)

Để đáp ứng tiêu chí đồ án (chứng minh nghiệm tối ưu $P^*$ thay đổi theo tham số mà không dùng số liệu bịa đặt), nhóm thiết lập quy trình kiểm thử mô phỏng theo 4 bước:

```
[1.000 Mẫu Ngẫu Nhiên]
       │
       ├── 500 Mẫu Vision (H_safe = 0.20m) ──┐
       │                                     ├──> [Cắm vào hàm Cost] ──> [Chạy A* Tìm Đường] ──> [Ghi Nhận Lộ Trình P*]
       └── 500 Mẫu Fortuner (H_safe = 0.50m) ─┘
                         ▲
                         │
                 α ~ Uniform(0, 1)
```

#### Quy trình thực thi:
1. **Khởi tạo kịch bản thực địa (Empirical Bottleneck Scenario):**
   - Thiết lập đồ thị con (Bounding Box) tại điểm ngập thường trực (ví dụ: đường Trần Xuân Soạn hoặc Ung Văn Khiêm).
   - Tồn tại 2 phương án di chuyển giữa cặp $(O, D)$:
     - **Tuyến $P_{\text{wet}}$ (Ngắn nhưng ngập):** $L = 1.2\,\text{km}$, nước ngập $H = 0.15\,\text{m}$.
     - **Tuyến $P_{\text{dry}}$ (Đường vòng khô ráo):** $L = 2.8\,\text{km}$, không ngập nước nhưng qua 3 cụm đèn đỏ.
2. **Sinh mẫu ngẫu nhiên (Stochastic Generation):**
   - Phân bổ 500 mẫu đại diện cho phương tiện gầm thấp (Vision, $H_{\text{safe}} = 0.20\,\text{m}$).
   - Phân bổ 500 mẫu đại diện cho phương tiện gầm cao (SUV, $H_{\text{safe}} = 0.50\,\text{m}$).
   - Với mỗi lượt chạy $i \in [1, 1000]$, bốc ngẫu nhiên một hệ số tâm lý:
     $$\alpha_i \sim \text{Uniform}(0, 1)$$
3. **Thực thi và lưu trữ quyết định:**
   - Đưa $(\alpha_i, H_{\text{safe}})$ vào bộ giải $A^*$.
   - Ghi nhận xem thuật toán trả về lộ trình nào: $P^* \in \{P_{\text{wet}}, P_{\text{dry}}\}$.
4. **Xác định điểm chuyển pha ($\alpha^*$ - Phase-Transition Point):**
   - Sắp xếp kết quả theo chiều tăng dần của $\alpha$.
   - Điểm chuyển pha $\alpha^*$ được định nghĩa là ngưỡng toán học:
     $$\alpha^* = \inf \{ \alpha \in [0, 1] \mid P^*(\alpha) = P_{\text{wet}} \}$$
   - Với mọi $\alpha < \alpha^*$: Thuật toán kiên quyết chọn $P_{\text{dry}}$ (bảo vệ xe).
   - Với mọi $\alpha \ge \alpha^*$: Thuật toán chuyển sang chọn $P_{\text{wet}}$ (tiết kiệm thời gian).

---

## 5. Mã Nguồn Minh Họa Triển Khai Kiểm Thử (`sensitivity_sim.py`)

```python
import numpy as np
import pandas as pd
import networkx as nx

def create_urban_subgraph():
    """Tạo đồ thị con mô phỏng kịch bản ngập cục bộ tại TP.HCM."""
    G = nx.DiGraph()
    # Tuyến 1: Đường ngắn lội ngập nhẹ (H = 15cm)
    G.add_edge("A", "B", length=600, base_speed=30, h_water=0.15, signal_delay=15)
    G.add_edge("B", "D", length=600, base_speed=30, h_water=0.15, signal_delay=15)
    
    # Tuyến 2: Đường vòng khô ráo qua các nút giao lớn
    G.add_edge("A", "C", length=1400, base_speed=40, h_water=0.00, signal_delay=45)
    G.add_edge("C", "D", length=1400, base_speed=40, h_water=0.00, signal_delay=45)
    return G

def calculate_edge_weight(u, v, data, alpha, h_safe):
    h_water = data.get("h_water", 0.0)
    
    # 1. HARD SAFETY GATE: Vượt quá gầm xe -> Cắt tỉa hoàn toàn
    if h_water >= h_safe:
        return float("inf")
    
    # 2. BÓC TÁCH T_TRANSIT & HYDRODYNAMIC DRAG
    base_time = (data["length"] / (data["base_speed"] / 3.6))  # giây
    if h_water >= 0.05:
        drag_factor = 1.0 + 2.0 * ((h_water - 0.05) / (h_safe - 0.05))
        t_transit = base_time * drag_factor
        risk_penalty = base_time * 4.0 * ((h_water - 0.05) / (h_safe - 0.05))
    else:
        t_transit = base_time
        risk_penalty = 0.0
        
    t_travel = t_transit + data.get("signal_delay", 0.0)
    
    # 3. COST COMPOSITION DỰA TRÊN ALPHA
    effective_cost = alpha * t_travel + (1.0 - alpha) * risk_penalty
    return effective_cost

def execute_monte_carlo(n_samples=1000):
    G = create_urban_subgraph()
    results = []
    
    for i in range(n_samples):
        # 500 mẫu xe gầm thấp (Vision), 500 mẫu xe gầm cao (Fortuner)
        vehicle_type = "Vision (Low)" if i < 500 else "Fortuner (High)"
        h_safe = 0.20 if i < 500 else 0.50
        
        # Bốc ngẫu nhiên hệ số alpha
        alpha = np.random.uniform(0.0, 1.0)
        
        weight_func = lambda u, v, d: calculate_edge_weight(u, v, d, alpha=alpha, h_safe=h_safe)
        
        try:
            path = nx.shortest_path(G, source="A", target="D", weight=weight_func)
            chose_flooded = "B" in path
            results.append({
                "iteration": i,
                "vehicle": vehicle_type,
                "alpha": alpha,
                "route_type": "WET_SHORT" if chose_flooded else "DRY_DETOUR"
            })
        except nx.NetworkXNoPath:
            results.append({
                "iteration": i,
                "vehicle": vehicle_type,
                "alpha": alpha,
                "route_type": "NO_SAFE_PATH"
            })
            
    df = pd.DataFrame(results)
    return df

if __name__ == "__main__":
    df_res = execute_monte_carlo(1000)
    
    # Tìm ngưỡng chuyển pha alpha* cho xe gầm thấp (Vision)
    vision_df = df_res[df_res["vehicle"] == "Vision (Low)"].sort_values("alpha")
    wet_vision = vision_df[vision_df["route_type"] == "WET_SHORT"]
    
    if not wet_vision.empty:
        alpha_star_vision = wet_vision["alpha"].min()
        print(f"Điểm chuyển pha thực nghiệm cho xe Vision: alpha* = {alpha_star_vision:.4f}")
    
    # Thống kê quyết định theo từng loại phương tiện
    print("\nThống kê quyết định tuyến đường:")
    print(df_res.groupby(["vehicle", "route_type"]).size())
```

---

## 6. Lời Khuyên Trình Bày Slide & Phản Biện (Defense Strategy)

1. **Khẳng định tính thực tế của $T_{\text{transit}}$:**
   Khi bảo vệ đồ án, nhấn mạnh rằng SmartRoute **không giả định vận tốc chạy xe là bất biến**. Vận tốc bị suy giảm phi tuyến theo lực cản của nước ($\Phi_{\text{water}}$) và phân cấp làn đường OSM, tách biệt hoàn toàn với thời gian dừng đèn đỏ $d_{\text{signal}}$.
2. **Giải thích về con số $\alpha$:**
   Không tuyên bố $\alpha^* = 0.65$ là một hằng số toàn cục. Cần trình bày rằng $\alpha^*$ là một **ngưỡng chuyển dịch nghiệm (Phase-Transition Point)** phụ thuộc vào mức độ ngập của từng kịch bản cụ thể, và con số này được tìm ra thông qua kiểm thử mô phỏng Monte Carlo $N = 1.000$ mẫu.
3. **Tính toàn vẹn kiến trúc (Computational Thinking):**
   - **Decomposition:** Tách $W_{\text{eff}}$ thành $T_{\text{transit}}$, $d_{\text{signal}}$, và $\text{RiskPenalty}$.
   - **Abstraction:** Đưa luật vật lý vào Hard Gate ($+\infty$) và tâm lý lái xe vào tham số $\alpha \in [0, 1]$.
   - **Evaluation:** Dùng mô phỏng ngẫu nhiên Monte Carlo để đánh giá độ nhạy thay vì đo đạc cảm tính.