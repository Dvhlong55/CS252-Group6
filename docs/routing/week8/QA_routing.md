# Q&A routing — Bảo luyện trả lời demo

Số liệu từ lệnh W3 `$PY -u scripts/week8_routing_proof.py --live`, có lịch sử trong [STATE.md](STATE.md); kết quả kiểm tra cuối xem [routing_proof.md](routing_proof.md). **Ngập 32 cm là dữ liệu mô phỏng, không phải quan trắc thực địa.**

**1. Vì sao dùng A* thay Dijkstra thuần?**

A* dùng cùng chi phí với Dijkstra nhưng ưu tiên `g+h`, trong đó V3 lấy `h=great_circle/v_max` làm cận dưới thời gian còn lại. Chiều dài cạnh không ngắn hơn đường chim bay, tốc độ không vượt `v_max` và các khoản phạt không âm nên heuristic nhất quán; hai thuật toán có cùng optimum trên snapshot này, dù có thể chọn đường khác khi đồng hạng. Đối chiếu W3 trên **160 tổ hợp** cho cùng optimum, A* mở rộng tổng **429.299 nút** so với **730.204** của Dijkstra, giảm **41,21%**. Đây là kết quả trên workload đã đo, không khẳng định A* luôn nhanh hơn ở mọi đồ thị. Nguồn: [search.py:_search](../../../src/smartroute/routing/search.py), [graph_builder.py:preprocess](../../../src/smartroute/routing/graph_builder.py), [proof:run_offline](../../../scripts/week8_routing_proof.py).

**2. Vì sao không dùng Reinforcement Learning?**

Deliverable này chưa có bộ dữ liệu huấn luyện RL về ngập Bình Thạnh đã được kiểm chứng, và `plan_route` không có bước training hay policy học máy. Với demo, nhóm cần giải thích được từng chi phí và cấm chính xác mọi cạnh vượt clearance; đưa RL vào sẽ cần thêm bằng chứng mà đường đi tất định hiện đã kiểm tra trực tiếp được. Slide ghi nguyên tắc **“AI boundary: 0% pathfinding”**: AI/LLM cấu trúc tin báo, còn A*/Dijkstra và hard gate quyết định tuyến. Điều đó không phủ nhận RL cho nghiên cứu sau này, nhưng không trao cho mô hình quyền vượt ràng buộc an toàn. Nguồn: [api.py:plan_route](../../../src/smartroute/routing/api.py), [costs.py:flood_cost](../../../src/smartroute/routing/costs.py), [slide local, trang 4](<../../../presentation/Week7/Reference/SmartRoute-Dynamic-Risk-Aware-Navigation (1).pdf#page=4>).

**3. Nếu tất cả đường xung quanh đều ngập thì sao?**

`flood_cost` gán `∞` khi nước vượt `min(H_safe, 0,50 m)`, và `_search` bỏ qua cạnh vô hạn thay vì cố chọn “đường ít nguy hiểm nhất”. Khi không còn đường hợp lệ, search trả `NO_SAFE_ROUTE`; `astar_usable` giữ kết quả này và handler trả tuyến rỗng, không gọi OSRM để che việc hết đường an toàn. W3 đã làm ngập toàn bộ cạnh ra khỏi điểm xuất phát ở **0,60 m** mô phỏng và nhận `NO_SAFE_ROUTE` cho cả **4 nhóm xe** trên cả hai graph. Backend đã kiểm chứng hành vi đó; UI hiện còn cần Long chặn embedded-route/đường thẳng khi nhận trạng thái này. Nguồn: [costs.py:flood_cost](../../../src/smartroute/routing/costs.py), [search.py:_search](../../../src/smartroute/routing/search.py), [fallback.py:astar_usable](../../../src/smartroute/routing/fallback.py), [server.py:SmartRouteHandler.handle_route_api](../../../server.py), [NOTE_FOR_LONG.md](NOTE_FOR_LONG.md).

**4. Graph offline hỏng ngay lúc demo thì sao?**

Lỗi node/input, lỗi nạp graph, exception hoặc polyline không dùng được làm handler chuyển sang matrix OSRM, rồi mới thử OSRM live. Khi giả lập graph chết, W3 có đủ **160/160 tổ hợp** trả `osrm_precomputed`, không có `unavailable` hay đường thẳng giả. Live có deadline khoảng **2 giây** và chỉ cho một worker còn chạy; DNS/socket kéo dài không giữ request/UI chờ vô hạn. Nếu cả dự phòng cũng thất bại, backend trả `ROUTING_UNAVAILABLE` với `coords=[]` để UI báo chưa tìm được tuyến. Nguồn: [fallback.py:fallback_route, fetch_osrm_live](../../../src/smartroute/routing/fallback.py), [server.py:SmartRouteHandler.handle_route_api](../../../server.py), [routing_proof.json:fallback](routing_proof.json).

**5. OSRM có biết đường nào ngập không?**

OSRM dùng mạng đường, không nhận overlay độ sâu của SmartRoute; matrix chỉ mã hóa một số biến thể vùng ngập demo. Với live, hệ thống ưu tiên alternative ngoài vòng tròn và truyền `flood_zone_avoided`, nhưng phép kiểm dựa trên các đỉnh polyline, không chứng minh toàn tuyến tránh mọi vùng ngập. Nếu cờ là false thì không được nhận là đã né ngập; ngay cả khi true, handler vẫn đánh dấu live lúc flood là `DEGRADED_DATA`. Matrix cũ cũng còn **6 tổ hợp** xe gầm thấp cắt vùng, được API cảnh báo; tuyệt đối không dùng coverage PASS làm bằng chứng an toàn giao thông thực tế. Nguồn: [fallback.py:_fetch_osrm_live, passes_zone](../../../src/smartroute/routing/fallback.py), [server.py:SmartRouteHandler.handle_route_api](../../../server.py), [routing_proof.json:fallback.low_clearance_crossings](routing_proof.json).

**6. Vì sao nói A* dưới một giây, còn server vẫn phải mở sớm?**

Đợt W3 sau sửa loader đo runtime nạp graph **0,838 s**, nạp cộng tuyến đầu **0,875 s**, và A* max **113,807 ms** trên workload **160 tổ hợp**. Import process mới mất riêng **1,442 s**, nên không được gọi tổng cold startup là dưới một giây; phép đo cũng không xóa cache filesystem. `default_graph` giữ graph trong bộ nhớ, server warm-up trước nhận request và đặt `k_alternatives=0`, giúp lượt tương tác tránh chi phí khởi tạo. Cần mở server trước ít nhất **1 phút** theo dự phòng vận hành; kết quả mới nhất và phạm vi phép đo nằm trong bảng proof. Nguồn: [api.py:default_graph, plan_route](../../../src/smartroute/routing/api.py), [server.py:khởi tạo routing](../../../server.py), [STATE.md:W3](STATE.md), [routing_proof.md](routing_proof.md).

**7. Người dùng chọn điểm nằm ngoài đường thì xử lý thế nào?**

`api._snap` kiểm tra tọa độ hợp lệ và gắn điểm vào nút OSM gần nhất, không tự vẽ đoạn thẳng xuyên nhà để nối vào tuyến. Điểm cách bbox quá **1.000 m**, cách nút đường quá **300 m**, hoặc node ID không tồn tại sẽ bị `plan_route` trả `INVALID_INPUT`. Đây là nearest-node snap chứ chưa phải chiếu điểm lên chính giữa cạnh, nên đường thực tế từ cửa nhà tới nút snap không được chứng nhận trong route. G-A thưa nút hơn có thể snap FTU2 vào vị trí bị cô lập khi flood; cần giữ kết quả từ chối an toàn thay vì nới ngưỡng nước. Nguồn: [api.py:_snap, plan_route](../../../src/smartroute/routing/api.py), [routing_proof.json:graphs](routing_proof.json).

**8. V3 snapshot khác V3-TD thế nào?**

V3 chốt overlay/congestion lúc xuất phát để tìm optimum trên snapshot, rồi verifier kiểm lại nguy hiểm theo thời điểm đến từng cạnh. V3-TD dùng dự báo bậc thang bất biến `ForecastOverlay` và FIFO upper envelope để thời điểm đến không giảm khi xuất phát muộn hơn, đồng thời giữ cạnh đã cấm trong suốt yêu cầu. Demo handler hiện dùng V3; giờ UI chỉ chọn dry/flood, còn `depart_at` là thời gian gọi server, vì vậy không được trình bày là đã tích hợp toàn bộ forecast TD theo giờ người dùng chọn. Nguồn: [api.py:plan_route](../../../src/smartroute/routing/api.py), [verify.py:verify_route](../../../src/smartroute/routing/verify.py), [temporal.py:ForecastOverlay, FIFOEnvelopeCost](../../../src/smartroute/routing/temporal.py), [server.py:SmartRouteHandler.handle_route_api](../../../server.py).
