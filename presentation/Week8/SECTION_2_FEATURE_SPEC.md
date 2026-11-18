# Mục 2: Feature Specification — LLM Hazard Parser (M4) & In-Memory Delta Overlay (M6)

> **Dự án:** SmartRoute — Hệ thống Định tuyến Né ngập & Cảnh báo Nguy hiểm (Quận Bình Thạnh, TP.HCM)  
> **Học phần:** CS252 — Computational Thinking | **Nhóm:** 06 (APCS)  
> **Người phụ trách:** Lê Quang Nguyên Phúc (MSSV: `25125070`)  
> **Nhánh phát triển:** `feat/llm-hazard-parser` $\to$ Tích hợp `src/main.py` / `demo`  
> **Tài liệu phục vụ:** Hồ sơ Pre-Presentation Tuần 08

---

## 1. Tổng Quan Kiến Trúc Tính Năng (Module M4 & M6)

Trong bối cảnh triều cường kết hợp mưa lớn cục bộ tại Quận Bình Thạnh (ví dụ: đường Nguyễn Hữu Cảnh, Nguyễn Gia Trí / D2, Ung Văn Khiêm), dữ liệu giao thông đến từ cộng đồng thường mang đặc trưng **phi cấu trúc, giàu phương ngữ tiếng Việt** (ví dụ: *"ngập gần nửa bánh xe"*, *"lút bô"*) và chứa nhiều **nhiễu/tin rác** (than phiền thời tiết không rõ địa chỉ). Đồng thời, nếu mỗi tin báo mới lại tải và dựng lại toàn bộ đồ thị đường phố OpenStreetMap (OSMnx), thời gian phản hồi sẽ bị treo 15–30 giây.

Tính năng của Module **M4** và **M6** giải quyết bài toán này qua 2 lớp tách biệt nhưng liên thông chặt chẽ:

1. **Module M4 — LLM Hazard Parser (`src/smartroute/hazard_parser/llm_extractor.py`, `street_resolver.py`):**
   - Bóc tách câu tin báo tiếng Việt thô thành JSON chuẩn cấu trúc `{street, depth_cm, hazard_type, lat, lon}` thông qua hàm API trung gian gọn nhẹ `parse_hazard_input(text: str) -> dict`.
   - Áp dụng **kiến trúc Dual-Mode (LLM + Deterministic Regex Fallback Offline)** để vừa tận dụng khả năng hiểu ngữ cảnh của LLM, vừa đảm bảo thời gian phản hồi **$< 0.2\text{ giây}$** ngay cả khi mất mạng hoặc API quá tải.
   - Tự động loại bỏ tin rác / tin không có địa chỉ cụ thể trước khi đẩy sang bộ lọc đồng thuận **P7** của Trung Duy.

2. **Module M6 — In-Memory Ephemeral Delta Overlay (`src/smartroute/hazard_parser/delta_overlay.py`):**
   - Lớp phủ bảng băm trong bộ nhớ RAM (`O(1)` lookup $\le 5\,\mu\text{s}$), bất biến đối với đồ thị nền tĩnh OSMnx.
   - Mô phỏng sự tiêu thoát nước theo thời gian thực bằng hàm suy giảm mũ $H(t) = H_{\text{peak}} \cdot e^{-\lambda \Delta t}$ kết hợp khóa an toàn thủy văn (**Safety Hold**) theo trạm Phú An.

```
[Textbox UI (Hoàng Long): text]
               |
               v
+----------------------------------------------------+
| M4: parse_hazard_input(text)                       |
|  1. Cloud LLM (Gemini/OpenAI, timeout 2.0s)        |
|  2. Fallback: Deterministic Regex (< 0.001s)       |
|  3. BinhThanhStreetResolver (10 trục đường + mốc)  |
|  4. Spam Filter (thiếu địa chỉ/sự cố -> NONE)      |
+----------------------------------------------------+
               |
       {street, depth_cm, hazard_type, lat, lon}
               |  (Chỉ chuyển tiếp khi is_valid = True)
               v
+----------------------------------------------------+
| P7: CrowdConsensusFilter (Trung Duy)               |
|  - Cụm r <= 50m, cửa sổ t <= 300s, Quorum >= 2     |
+----------------------------------------------------+
               |  (verified = True, P >= 0.75)
               v
+----------------------------------------------------+
| M6: InMemoryDeltaOverlay                           |
|  - Hash Map: (u, v, key) -> HazardState            |
|  - Decay H(t) = H_peak * exp(-lambda * dt)         |
|  - Safety Hold (Phú An >= 1.60m => lambda = 0)     |
+----------------------------------------------------+
               |  overlay.get(edge, t) -> O(1)
               v
[M8: A* Dynamic Router (Thái Bảo) & Cảnh báo (Đức Toàn)]
```

---

## 2. Đặc Tả Chi Tiết LLM Hazard Parser (Module M4)

### 2.1. Hợp đồng API Trung Gian (`parse_hazard_input`)

Để giao diện Web (Hoàng Long) và pipeline `src/main.py` gọi xử lý đồng nhất từ cả `smartroute.hazard_parser` và `input_understanding.hazard_parser`, hệ thống cung cấp hàm:

```python
def parse_hazard_input(
    text: str,
    *,
    use_llm: bool = False,
    parser: LLMHazardParser | None = None,
) -> dict[str, Any]:
```

#### Cấu trúc JSON trả về

**Trường hợp 1 — Tin báo hợp lệ (`is_valid = True`):**
```json
{
  "street": "Nguyễn Gia Trí",
  "depth_cm": 30,
  "hazard_type": "FLOOD",
  "lat": 10.8035,
  "lon": 106.7152,
  "street_name": "Nguyễn Gia Trí",
  "depth_m": 0.30,
  "latitude": 10.8035,
  "longitude": 106.7152,
  "coordinates": [10.8035, 106.7152],
  "severity": "HIGH",
  "confidence": 0.95,
  "edge_ids": [[6001, 6002, 0], [6002, 6003, 0]],
  "is_valid": true,
  "ignored": false
}
```
> *Ghi chú tương thích:* Các trường cốt lõi `{street, depth_cm, hazard_type, lat, lon}` phục vụ trực tiếp hiển thị UI của Hoàng Long; các trường mở rộng `depth_m`, `coordinates`, `confidence`, `timestamp` khớp hoàn toàn với `HazardReport.from_source()` trong bộ lọc P7 của Trung Duy.

**Trường hợp 2 — Tin báo rác / không có địa chỉ hoặc không mô tả sự cố (`is_valid = False`):**
```json
{
  "street": null,
  "depth_cm": 0,
  "hazard_type": "NONE",
  "lat": null,
  "lon": null,
  "street_name": null,
  "depth_m": 0.0,
  "severity": "NONE",
  "confidence": 0.0,
  "edge_ids": [],
  "is_valid": false,
  "ignored": true
}
```

### 2.2. Thiết Kế Prompt Template (JSON Schema Cưỡng Bức)

Khi chạy ở chế độ Cloud LLM (`use_llm=True` với Gemini 1.5 Flash `responseMimeType: "application/json"` hoặc OpenAI `gpt-4o-mini` với `response_format: {"type": "json_object"}`, `temperature = 0.1`, timeout `2.0s`), hệ thống sử dụng nguyên văn `SYSTEM_PROMPT` sau:

```text
Bạn là trợ lý AI chuyên bóc tách thông tin sự cố giao thông đô thị tại Quận Bình Thạnh, TP.HCM.
Nhiệm vụ: Phân tích đoạn tin báo tiếng Việt và xuất ra DUY NHẤT một chuỗi JSON hợp lệ:
{
  "street_name": "Tên đường chính xác hoặc rỗng nếu là tin rác",
  "hazard_type": "FLOOD" | "POTHOLE" | "CONSTRUCTION" | "ACCIDENT" | "NONE",
  "depth_m": 0.35,
  "severity": "LOW" | "MEDIUM" | "HIGH" | "CRITICAL",
  "location_desc": "Mô tả chi tiết vị trí hoặc mốc địa danh",
  "confidence": 0.95
}
Quy đổi ngầm định nếu nhắc đến tiếng lóng:
- 'xâm xấp', 'ngập mắt cá': 0.10m
- 'nửa bánh xe', 'gần nửa bánh xe', 'nửa bánh': 0.30m
- 'lút bô', 'ngập ống xả': 0.35m
- 'tới đầu gối', 'ngập lút bánh': 0.45m - 0.50m
Quy tắc chống tin rác / thiếu địa chỉ:
- Nếu câu nhập chỉ than phiền thời tiết chung chung (VD: 'Trời mưa to quá'), không nêu rõ tên đường/địa danh cụ thể tại Bình Thạnh, hoặc không mô tả sự cố giao thông nào -> trả về:
  {"street_name": "", "hazard_type": "NONE", "depth_m": 0.0, "severity": "LOW", "location_desc": "", "confidence": 0.0}.
Chỉ trả về JSON thuần túy, không có markdown codeblock hay lời giải thích.
```

Kết quả JSON từ LLM được kiểm tra tính hợp lệ kiểu dữ liệu qua Pydantic model `LLMExtractionResult` trước khi ánh xạ tọa độ.

### 2.3. Bộ Regex Fallback Offline (`< 0.2s`) & Bảng Quy Đổi Phương Ngữ

Khi mạng chậm, mất Internet, API hết hạn mức hoặc chạy chế độ mặc định phản hồi tức thì (`use_llm=False`), phương thức `_extract_rule_based()` vận hành hoàn toàn offline với độ trễ đo được $< 0.001\text{ giây}$:

1. **Chuẩn hóa văn bản (`remove_accents`):** Chuyển Unicode NFD về ASCII thường không dấu (VD: `"Đường D2"` $\to$ `"duong d2"`, `"Nguyễn Gia Trí"` $\to$ `"nguyen gia tri"`).
2. **Nhận diện 4 loại sự cố + Bộ lọc tin rác:**
   - `POTHOLE`: `"o ga"`, `"o voi"`, `"sut lun"`, `"ho sau"`, `"mat duong hu"` $\to$ `depth_cm = 0`.
   - `CONSTRUCTION`: `"lo cot"`, `"rao chan"`, `"thi cong"`, `"dao duong"`, `"chan duong"`.
   - `ACCIDENT`: `"tai nan"`, `"va cham"`, `"lat xe"`, `"nga xe"`.
   - `FLOOD`: `"ngap"`, `"trieu cuong"`, `"nuoc dang"`, `"lut"`, `"lut bo"`, `"nuoc tran"`, `"chet may"`, `"nua banh"`.
   - **Quy tắc từ chối tin rác:** Nếu `resolved is None` (không có tên đường/địa danh Bình Thạnh) **hoặc** `h_type == "NONE"` (không có từ khóa sự cố) $\to$ trả về `hazard_type = "NONE"`, `is_valid = False`.
3. **Bảng quy đổi độ sâu mực nước tiếng Việt:**

| Nhóm biểu thức đầu vào | Từ khóa nhận diện trong văn bản | Giá trị quy đổi | Ghi chú kỹ thuật |
| :--- | :--- | :---: | :--- |
| Số đo tường minh (`cm` / `m`) | `35cm`, `45 cm`, `0.3m`, `xăng ti` | Đổi trực tiếp sang mét/cm | Ưu tiên cao nhất (`depth_m < 2.0m`) |
| Mức rất nông | `"mắt cá"`, `"xâm xấp"`, `"vũng nước"` | **`0.10 m` (`10 cm`)** | Dưới ngưỡng tất cả loại xe |
| Ngập nửa bánh | `"nửa bánh"`, `"gần nửa bánh"`, `"nửa bánh xe"` | **`0.30 m` (`30 cm`)** | Chặn `SCOOTER_AUTO` (20cm) & `SEDAN` (25cm) |
| Ngập ống xả | `"lút bô"`, `"ngập ống xả"`, `"lút ống pô"` | **`0.35 m` (`35 cm`)** | Chặn cả `MOTORBIKE_MANUAL` (30cm) |
| Ngập đầu gối | `"tới đầu gối"`, `"ngang gối"` | **`0.45 m` (`45 cm`)** | Chặn mọi xe 2 bánh & Sedan |
| Ngập sâu nghiêm trọng | `"lút bánh"`, `"lút cả bánh"`, `"ngang đùi"`, `"tới yên xe"` | **`0.50 m` (`50 cm`)** | Ngưỡng giới hạn của `SUV` (50cm) |
| Có chữ `"ngập"` nhưng không rõ độ sâu | `"ngập"` không kèm đơn vị/từ lóng | **`0.25 m` (`25 cm`)** | Mặc định an toàn cho xe tay ga |

### 2.4. Chuẩn Hóa Đường & Tọa Độ Thí Điểm Bình Thạnh (`BinhThanhStreetResolver`)

Bộ phân giải sử dụng chiến lược **Greedy Longest-Match** trên danh sách alias không dấu để map địa danh đời thường về tọa độ tâm đoạn đường, cao độ nền (`elevation_z_m`), và danh sách cạnh OSMnx đại diện:

| Tên đường chuẩn | Từ khóa / Địa danh nhận diện tiêu biểu (Aliases) | Tọa độ (`lat, lon`) | Phường | Cao độ nền |
| :--- | :--- | :---: | :---: | :---: |
| **Nguyễn Hữu Cảnh** | `nhc`, `ham nguyen huu canh`, `landmark` | `10.7952, 106.7218` | P. 22 | `1.15 m` |
| **Ung Văn Khiêm** | `uvk`, `doan ung van khiem`, `nga ba ung van khiem` | `10.8062, 106.7165` | P. 25 | `1.25 m` |
| **Đinh Bộ Lĩnh** | `dbl`, `ben xe mien dong`, `bx mien dong` | `10.8125, 106.7118` | P. 26 | `1.30 m` |
| **Xô Viết Nghệ Tĩnh** | `xvnt`, `hang xanh`, `nga tu hang xanh`, `dai liet si` | `10.8016, 106.7110` | P. 21 | `1.45 m` |
| **Bạch Đằng** | `bd`, `cho ba chieu`, `ba chieu` | `10.8012, 106.6995` | P. 14 | `1.50 m` |
| **Nguyễn Gia Trí** | `duong d2`, `d2`, `khu d2`, `hutech`, `truoc hutech`, `ftu2` | `10.8035, 106.7152` | P. 25 | `1.40 m` |
| **Võ Oanh** | `duong d3`, `d3`, `d3 binh thanh` | `10.8051, 106.7180` | P. 25 | `1.38 m` |
| **Nơ Trang Long** | `ntl`, `cau bang ky`, `benh vien ung buou` | `10.8130, 106.6965` | P. 13 | `1.32 m` |
| **Điện Biên Phủ** | `dbp`, `cau sai gon`, `chan cau sai gon` | `10.7985, 106.7185` | P. 22 | `1.65 m` |
| **Bùi Đình Túy** | `bdt` | `10.8090, 106.7035` | P. 12 | `1.35 m` |

### 2.5. Kết Quả Thực Nghiệm 3 Kịch Bản Demo Tuần 08

| Kịch bản | Câu văn bản thô (Input) | Kết quả `parse_hazard_input()` | Hành vi tiếp theo trong Pipeline |
| :--- | :--- | :--- | :--- |
| **Câu 1 (Ngập sâu)** | `"Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe"` | `street="Nguyễn Gia Trí"`, `depth_cm=30`, `hazard_type="FLOOD"`, `lat=10.8035`, `lon=106.7152`, `is_valid=True` | Đẩy qua P7 $\to$ Ghi Delta Overlay $\to$ Chặn xe tay ga (`20cm < 30cm`), bẻ lái qua Điện Biên Phủ |
| **Câu 2 (Ổ gà)** | `"Ung Văn Khiêm có ổ gà to ở làn xe máy"` | `street="Ung Văn Khiêm"`, `depth_cm=0`, `hazard_type="POTHOLE"`, `lat=10.8062`, `lon=106.7165`, `is_valid=True` | Đẩy qua P7 $\to$ Ghi cờ `POTHOLE` $\to$ Cộng phạt giảm tốc độ & phát cảnh báo âm thanh |
| **Câu 3 (Tin rác)** | `"Trời mưa to quá"` | `street=None`, `depth_cm=0`, `hazard_type="NONE"`, `lat=None`, `lon=None`, `is_valid=False` | **Tự động bỏ qua** ngay tại M4, không làm bẩn hàng đợi P7 hay đồ thị định tuyến |

---

## 3. Cấu Trúc & Cơ Chế Bảng Băm `InMemoryDeltaOverlay` (Module M6)

### 3.1. Cấu Trúc Dữ Liệu Đồng Thời $O(1)$

Lớp `InMemoryDeltaOverlay` tách biệt hoàn toàn dữ liệu sự cố tức thời ra khỏi đồ thị nền `MultiDiGraph` bằng 4 bảng băm nội bộ được bảo vệ bởi `threading.RLock()`:

- `_edge_table: dict[tuple[int, int, int], HazardState]` — ánh xạ trực tiếp khóa cạnh `(u, v, key)` của OSMnx tới đối tượng bất biến `HazardState`.
- `_street_table: dict[str, HazardState]` — bảng tra cứu nhanh theo tên đường chuẩn hóa (phục vụ hiển thị UI và cảnh báo).
- `_expiry_table` & `_street_expiry_table` — lưu mốc hết hạn TTL (`expires_at = t_report + ttl_s`, mặc định `7200s` = 2 giờ).
- `PhysicsFloodLoader` — nạp hàng loạt ảnh chụp thủy văn từ Module M5 (`edge_depths.json`, mặc định $\lambda = 0.00028\,\text{s}^{-1}$) làm nền vật lý, giúp loại bỏ lỗi *cold-start* khi chưa có tin báo cộng đồng.

Mỗi đối tượng `HazardState` (`@dataclass(frozen=True)`) tuân thủ giao thức `HazardOverlay` của thuật toán tìm đường $A^*$ (Thái Bảo):
```python
@dataclass(frozen=True)
class HazardState:
    depth_m: float = 0.0
    flags: frozenset[str] = frozenset()   # {'FLOOD', 'POTHOLE', 'CONSTRUCTION', 'ACCIDENT', 'CLOSED'}
    t_report: float = 0.0
    hazard_type: str = "FLOOD"
    severity: str = "LOW"
    street_name: str = ""
    peak_depth_m: float = 0.0
    decay_lambda: float = 0.0003
    safety_hold: bool = False
```

### 3.2. Mô Hình Suy Giảm Hàm Mũ & Khóa An Toàn Thủy Văn (Safety Hold)

Thay vì cập nhật định kỳ toàn bộ đồ thị (tốn $O(|E|)$ mỗi giây), `InMemoryDeltaOverlay.get(edge, t)` tính toán mực nước theo kiểu **Lazy Evaluation** (projection-safe, không sửa đổi bộ nhớ khi truy vấn đọc):

$$H(t) = H_{\text{peak}} \cdot e^{-\lambda_{\text{eff}} \cdot \max(0,\, t - t_{\text{report}})}$$

Trong đó:
- Với truy vấn trước thời điểm báo cáo ($t < t_{\text{report}}$): trả về `None` nhằm đảm bảo tính nhân quả (causal lookup).
- Tham số tiêu thoát mặc định: $\lambda = 0.0003\,\text{s}^{-1}$ ($0.018\,\text{phút}^{-1}$, tương ứng chu kỳ nước rút thực tế 90–120 phút).
- **Quy tắc Safety Hold ($\lambda_{\text{eff}} = 0$):** Hàm `evaluate_environmental_triggers(river_stage_m, rainfall_rate_mm_h)` tự động đóng băng tốc độ suy giảm ở mức $H_{\text{peak}}$ khi:
  - Mực nước triều cường trạm **Phú An $\ge 1.60\,\text{m}$** (Báo động cấp III), **hoặc**
  - Vũ lượng mưa radar **$\ge 15.0\,\text{mm/h}$**.

### 3.3. Mở Khóa Cạnh Phân Tầng & Thu Hồi Bộ Nhớ (TTL Eviction)

1. **Mở khóa linh hoạt theo độ cao gầm xe ($H_{\text{safe}}$):**
   - Khi $H_{\text{peak}} > 0.50\,\text{m}$, cạnh ngập mang cờ `CLOSED`. Trong quá trình nước rút, ngay khi $H(t) \le 0.50\,\text{m}$, hệ thống tự động gỡ cờ `CLOSED` để mở khóa trước cho nhóm `SUV` ($H_{\text{safe}} = 0.50\,\text{m}$), tiếp đó dần mở cho `MOTORBIKE_MANUAL` ($0.30\,\text{m}$), `SEDAN` ($0.25\,\text{m}$), và cuối cùng là `SCOOTER_AUTO` ($0.20\,\text{m}$).
   - Riêng các sự cố cứng phi ngập như rào chắn thi công (`CONSTRUCTION`) giữ nguyên cờ `CLOSED`, không bị suy giảm mở khóa nhầm.
2. **Dọn dẹp bộ nhớ (Garbage Collection & FIFO Snapshot):**
   - Sự cố ngập tự động coi là đã khô (`get()` trả về `None`) và bị thu hồi bởi `purge_stale(now)` khi $H(t) < 0.05\,\text{m}$ (không có Safety Hold) hoặc quá hạn TTL.
   - Phương thức `create_snapshot_overlay(t0)` đóng băng toàn bộ trạng thái ngập tại thời điểm khởi hành $t_0$ ($\lambda = 0$), đảm bảo điều kiện **FIFO** để thuật toán $A^*$ tìm đường tối ưu nhất quán trong suốt một lượt truy vấn.
   - Giới hạn độ tươi dữ liệu (`stale_threshold_s = 900.0s` = 15 phút) cho phép kiểm tra trạng thái lỗi thời qua `overlay.is_stale(now)`.

---

## 4. Đặc Tả Tính Năng Động Cơ Định Tuyến (Module M2/M8 — Nguyễn Thái Bảo)

Hệ thống định tuyến (`src/smartroute/routing/`) bảo đảm trả về tuyến đường đã xác minh, giữ nguyên từ chối an toàn (`NO_SAFE_ROUTE`), hoặc chuyển sang tuyến dự phòng có kiểm soát:

| Mã | Tính Năng | Mô Tả & Tiêu Chí Nghiệm Thu |
| :---: | :--- | :--- |
| **R1** | **Offline Graph & A\*** | Kiểm định checksum file GraphML cục bộ, snap điểm đầu/cuối và tìm tuyến tối ưu. Thời gian nạp đồ thị + tìm tuyến đầu tiên **$< 1\,\text{s}$**, không tải mạng. |
| **R2** | **Vehicle Safety Gate** | Áp dụng ngưỡng gầm xe thiết kế (`SCOOTER_AUTO` $0.20\text{m}$, `SEDAN` $0.25\text{m}$, `MOTORBIKE_MANUAL` $0.30\text{m}$, `SUV` $0.50\text{m}$). Chặn cạnh ngập vượt ngưỡng ($H > \min(H_{\text{safe}}, 0.50\,\text{m})$), cạnh `CLOSED` và đường cấm ô tô. |
| **R3** | **Arrival-Time Check** | Bản V3 đóng băng chi phí tại thời điểm khởi hành $t_0$ để tìm đường, sau đó kiểm tra lại lớp phủ gốc tại thời điểm xe thực tế đi tới từng cạnh. |
| **R4** | **Independent Verification** | Đi lại toàn bộ chuỗi cạnh qua `verify_route`: kiểm tra thứ tự nút, tồn tại cạnh, thời gian và dựng lại hình học liên tục; loại bỏ ứng viên đứt đoạn hoặc mất an toàn. |
| **R5** | **Honest Refusal** | Khi mọi ngả ra đều ngập vượt ngưỡng $\implies$ trả về **`NO_SAFE_ROUTE`** với tọa độ rỗng `[]`, tuyệt đối không dùng OSRM thay thế để đánh lừa người dùng. |
| **R6** | **Bounded Recovery** | Khi đồ thị/nút không dùng được $\implies$ chuyển sang ma trận OSRM dựng sẵn $\implies$ OSRM live (deadline $\approx 2\text{s}$) $\implies$ `ROUTING_UNAVAILABLE`. |
| **R7** | **UI JSON Contract** | Trả về `status`, `engine`, `latency_ms` (và `flood_zone_avoided` khi fallback); giá trị thời gian vô hạn xuất `null` thay vì `Infinity`. |
| **R8** | **Reroute Explanation** | Cờ `is_rerouted` phân biệt tuyến vòng né ngập hợp lệ với tuyến đi bình thường; trạng thái từ chối an toàn không bao giờ gán cờ `is_rerouted`. |
