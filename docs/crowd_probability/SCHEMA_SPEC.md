# Formal Schema & Data Types Specification — SmartRoute v2.0

> **Phục vụ Slide:** *"Abstraction of Problem Definition into Formal Specification"* (`task/Week9/claim.md`)  
> **Người tổng hợp:** Phạm Trung Duy (`25125010`) — Module M1/M4 & `DeltaOverlay`  

---

## 1. Bảng Tổng Hợp Inputs / Outputs & Data Types

| Giai đoạn / Thành phần | Tên Cấu trúc | Kiểu dữ liệu & Trường chính (Exact Data Types) | Nguồn Code |
| :--- | :--- | :--- | :--- |
| **1. User Query Input** | `UserQuery` (JSON) | `origin: str`, `destination: str`, `departure_time: float \| str`, `vehicle: Vehicle (Enum)`, `alpha: float` ($\in [0, 1]$) | UI / Query Parser |
| **2. Vehicle Clearance** | `Vehicle` / `VehicleProfile` | `tier: Enum{"SCOOTER_AUTO", "SEDAN", "MOTORBIKE_MANUAL", "SUV"}`, `h_safe_m: float` ($0.20\text{–}0.50\text{ m}$), `car_like: bool` | `types.py`, `clearance.py` |
| **3. Hazard / RSS Input** | `HazardReport` / `ParsedHazardReport` | `street_name: str`, `hazard_type: HazardType (Enum)`, `depth_m: float`, `severity: SeverityLevel (Enum)`, `latitude: float \| None`, `longitude: float \| None`, `timestamp: float`, `confidence: float`, `source_type: str` (`"citizen" \| "rss_news" \| "official"`), `source_id: str \| None`, `is_official_bulletin: bool`, `verified: bool`, `edge_ids: list[EdgeId]` | `filter.py`, `models.py` |
| **4. Consensus Gate (P7/P4)** | `CrowdConsensusFilter.evaluate()` | **Out:** `tuple[is_verified: bool, consensus_probability: float, aggregated_depth_m: float]` | `filter.py`, `consensus_adapter.py` |
| **5. Delta Overlay** | `InMemoryDeltaOverlay` | `EdgeId = tuple[int, int, int]` $\rightarrow$ `HazardState(depth_m: float, flags: frozenset[str], t_report: float, pothole_diameter_m: float \| None, severity: str \| None)` | `delta_overlay.py`, `types.py` |
| **6. Multi-Modal Hub ($V_{\text{hub}}$)** | `TransferHub` | `hub_id: str`, `node_id: int`, `coords: tuple[float, float]`, `transfer_mode: str`, `transfer_penalty_s: float` | `task_week9.md`, `AdvancedSystem.md` |
| **7. Route Output** | `RouteResult` | `status: RouteStatus (Enum)`, `nodes: list[int]`, `edges: list[EdgeId]`, `geometry: list[tuple[float, float]]`, `distance_m: float`, `duration_s: float`, `breakdown: CostBreakdown(drive_s: float, signal_s: float, hazard_s: float)` | `types.py` |

---

## 2. Ghi chú Trừu tượng hóa (Abstraction Notes cho Slide)

- **Không yêu cầu người dùng nhập thông số kỹ thuật:** Người dùng chỉ chọn dòng xe/loại xe (`Vehicle`), hệ thống tự ánh xạ sang ngưỡng $H_{\text{safe}}$ nội bộ.
- **Chuẩn đơn vị toàn hệ thống:** Độ dài/độ sâu dùng **mét (`m`)**, thời gian dùng **giây (`s`)** (epoch seconds cho timestamp), tọa độ dùng **WGS84 `(lat: float, lon: float)`**.
- **Edge Identifier (`EdgeId`):** Tuple `(u: int, v: int, key: int)` tương ứng đồ thị đa cạnh có hướng OpenStreetMap.
