# Mục 3 — Kiến trúc đồ thị và định tuyến né ngập

M2 lưu mạng đường tĩnh; M8 tính tuyến theo phương tiện và trạng thái nguy hiểm của từng yêu cầu. Đồ thị là `networkx.MultiDiGraph` có hướng, cho phép nhiều cạnh giữa hai nút: **G=(V,E,W(e,t))**; cạnh được định danh `(u,v,key)`, lưu chiều dài, tốc độ, geometry và quyền đi của ô tô. Thay đổi ngập nằm trong overlay, không cần dựng lại mạng đường. [graph_builder.py:preprocess](../../../src/smartroute/routing/graph_builder.py), [api.py:plan_route](../../../src/smartroute/routing/api.py).

```mermaid
flowchart TD
    O["OSM + polygon GADM đã lưu"] --> B["boundary.load_boundary / graph_builder.build_graph\nmask Bình Thạnh + buffer; lọc đường, simplify, SCC"]
    B --> C["save_graph → .graphml.gz + metadata SHA-256"]
    C --> G["load_graph → G=(V,E,W(e,t))"]
    I["Điểm đi/đến, xe, giờ xuất phát"] --> S["api._snap: bbox + nearest node + snap limit"]
    G --> S
    H["Delta overlay / clearance / Webster adapters"] --> W["costs.ReferenceCost\nhard safety gate + chi phí giây"]
    S --> W
    W --> A["search.astar: g+h"]
    A --> V["verify.verify_route: đi lại cạnh + kiểm ngập lúc đến"]
    V -->|"OK / DEGRADED_DATA"| J["server.handle_route_api: JSON"]
    V -->|"NO_SAFE_ROUTE: giữ nguyên"| J
    G -->|"graph lỗi"| F["fallback_route: OSRM matrix → OSRM live có deadline"]
    V -->|"INVALID_INPUT / polyline không dùng được"| F
    F -->|"tuyến dự phòng / ROUTING_UNAVAILABLE"| J
    J --> U["UI executeRouting — cần xử lý status trước khi vẽ"]
```

**Nguồn và nạp offline.** Polygon Bình Thạnh cũ lấy từ GADM; acquisition mask đã lưu có buffer **400 m** và giới hạn phía sông. Builder dùng mask đó, cắt nút ngoài vùng trước simplify và giữ thành phần liên thông mạnh lớn nhất; `preprocess` bổ sung geometry, hạn chế `motorcar`/bề rộng và tốc độ theo xe. Track **G-A** lọc mạng drive; **G-B** có thêm đường phù hợp xe máy. Runtime mặc định là `binh_thanh.graphml.gz` (**9.654 nút, 21.928 cạnh**); file `_drive` trong phân công là G-A (**3.160 nút, 6.979 cạnh**), được đo riêng. Loader kiểm SHA-256 của file nén, schema, số nút/cạnh, bbox và thuộc tính tốc độ/chiều dài trước trả graph; không tải mạng khi chạy demo. [boundary.py:load_boundary](../../../src/smartroute/routing/boundary.py), [graph_builder.py:build_graph, preprocess, save_graph, load_graph](../../../src/smartroute/routing/graph_builder.py), [api.py:default_graph](../../../src/smartroute/routing/api.py), [metadata G-A](../../../data/graphs/binh_thanh_drive.meta.json), [proof:run_offline](../../../scripts/week8_routing_proof.py).

**Snap và mô hình chi phí.** `_snap` nhận `(lat,lon)` hoặc node ID; kiểm số hữu hạn, tọa độ hợp lệ, khoảng cách tới bbox không vượt **1.000 m**, rồi tìm nút đường gần nhất và từ chối nếu xa hơn **300 m**. Bảng tốc độ cơ sở theo loại đường được chặn bởi `maxspeed`; ví dụ primary **40 km/h**, residential **25 km/h**. Với V3, `drive = length/(speed×CF)` và cộng trễ Webster không âm; `flood_cost` áp dụng lên tổng `drive+signal`. Cạnh có `depth > min(H_safe, 0,50 m)` hoặc `CLOSED` bị cấm bằng `∞`; từ **0,05 m** đến clearance, hệ số lội là `1 + 2×(depth−0,05)/(H_safe−0,05)`. Đây là ngưỡng thiết kế, không phải chứng nhận xe thực tế. [api.py:_snap, plan_route](../../../src/smartroute/routing/api.py), [costs.py:speed_mps, flood_cost, ReferenceCost.__call__](../../../src/smartroute/routing/costs.py), [routing_config.yaml](../../../src/smartroute/routing/routing_config.yaml), [types.py:Vehicle](../../../src/smartroute/routing/types.py).

Bindings đang đo là `signal=toan,clearance=duy`; overlay ngập được handler truyền trực tiếp. Adapter `W_eff` cho hazard khác có hợp đồng chi phí không âm/cận dưới, nhưng chưa được nạp trong lần proof này; không khẳng định đã cộng penalty ổ gà vào tuyến demo. V3 chụp overlay/congestion tại thời điểm xuất phát, còn verifier kiểm lại overlay thật ở thời điểm đến từng cạnh; V3-TD chỉ nhận `ForecastOverlay` bất biến và dùng FIFO upper envelope. [adapters.py:load_integrations](../../../src/smartroute/routing/adapters.py), [server.py:SmartRouteHandler.handle_route_api](../../../server.py), [api.py:plan_route](../../../src/smartroute/routing/api.py), [temporal.py:FIFOEnvelopeCost](../../../src/smartroute/routing/temporal.py), [routing_proof.json:integrations](routing_proof.json).

**A* và kiểm chứng độc lập.** V3 dùng heuristic `h(n)=great_circle(n,target)/v_max` theo giây; V1 tối ưu khoảng cách nên dùng mét. `preprocess` bảo đảm chiều dài cạnh không nhỏ hơn khoảng cách thẳng hai đầu, còn chi phí có cận dưới `length/v_max`; bất đẳng thức tam giác làm heuristic nhất quán và không đánh giá quá cao. Dijkstra dùng cùng search với heuristic bằng không, nên cùng optimum trên snapshot không âm; không suy rộng bảo đảm này sang hàm động tùy ý vi phạm FIFO. Verifier kiểm cạnh tồn tại, thứ tự nút, thời gian đến, tổng chi phí và hard gate; dựng polyline từ geometry theo hướng đi, từ chối nếu kiểm tra thất bại. [search.py:_search, astar, dijkstra](../../../src/smartroute/routing/search.py), [graph_builder.py:preprocess](../../../src/smartroute/routing/graph_builder.py), [verify.py:verify_route](../../../src/smartroute/routing/verify.py).

**Dự phòng và giới hạn bằng chứng.** Graph/node lỗi hoặc kết quả không dùng được đi qua matrix OSRM, rồi live với budget khoảng **2 s**, cuối cùng trả `ROUTING_UNAVAILABLE`/tuyến rỗng; `NO_SAFE_ROUTE` được giữ nguyên. OSRM không có độ sâu ngập: `flood_zone_avoided` chỉ phản ánh vùng demo và UI phải hiện cảnh báo, không suy ra an toàn thực địa. W3 đo runtime **160/160 OK**, gap lớn nhất **179,698 m**, mọi cặp cạnh nối cùng nút; G-A có **12 từ chối an toàn** lúc xe gầm thấp đi FTU2 khi ngập. Geometry bám mạng OSM nhưng các cạnh đã dùng thiếu `surface`, nên chưa chứng minh toàn bộ là đường nhựa; **32 cm là ngập mô phỏng**. Xem latency/import/load tách riêng trong bảng proof; các lỗi UI còn lại có trong ghi chú Long. [fallback.py:astar_usable, fallback_route, fetch_osrm_live, passes_zone](../../../src/smartroute/routing/fallback.py), [proof:run_offline](../../../scripts/week8_routing_proof.py), [routing_proof.md](routing_proof.md), [build_ui.py:executeRouting](../../../build_ui.py), [NOTE_FOR_LONG.md](NOTE_FOR_LONG.md).
