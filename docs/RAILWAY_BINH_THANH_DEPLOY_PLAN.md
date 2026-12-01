# Kế hoạch deploy SmartRoute Bình Thạnh lên Railway

Dùng commit `a5c9d63` làm mốc cho nhánh `codex/railway-binh-thanh`. Bản demo dùng đồ thị Bình Thạnh, thuật toán A* và cách tính ETA của commit này. Báo cáo sự cố tiếp tục dùng bộ tra cứu địa chỉ TP.HCM.

## 1. Tạo nhánh và chọn vùng định tuyến

```powershell
git switch -c codex/railway-binh-thanh a5c9d63
```

Đặt `SMARTROUTE_ROUTING_AREA=binh_thanh` ở môi trường demo. Ứng dụng chọn vùng trước khi nạp đồ thị, nên có thể giữ các file bản đồ TP.HCM trong repo. Xác nhận API `/api/v1/routing/area` trả `area_id: binh_thanh`. [Mã chọn vùng](../src/smartroute/routing/areas.py#L209)

## 2. Điều chỉnh ngưỡng khởi động cho Bình Thạnh

Railway cấp service hiện tại **1.000.000.000 byte**, tương đương khoảng **953 MiB**. Commit `a5c9d63` yêu cầu tối thiểu **1.024 MiB** cho Bình Thạnh, nên dừng trước khi nạp đồ thị. Benchmark từng đo **400,8 MiB** lúc nạp đồ thị Bình Thạnh. Cần đo bộ nhớ của toàn server trong lúc xử lý yêu cầu để xác định mức dùng thực tế. [Benchmark định tuyến](routing/CITYWIDE.md#historical-latency-and-memory-measurements)

- Thêm cấu hình riêng cho ngưỡng khởi động Bình Thạnh và thử **900 MiB** trên môi trường demo. Dùng **1.024 MiB** làm mặc định cho Bình Thạnh và **5.120 MiB** cho chế độ TP.HCM.
- Tính ngân sách RAM từ giới hạn thật của container. Mốc 900 MiB chỉ quyết định có cho phép khởi động hay không. Giới hạn RAM của Railway vẫn là 1 GB.
- Bổ sung kiểm thử cho trường hợp Bình Thạnh khởi động với 953 MiB khi dùng ngưỡng demo và từ chối khởi động khi RAM thấp hơn ngưỡng. Kiểm tra lại hành vi mặc định và chuyển vùng khi thiếu RAM cho TP.HCM.

## 3. Kiểm thử trong container Linux giới hạn 1 GB

Chạy `python run_web.py` với một worker, `PORT` và các biến cấu hình như trên môi trường Railway demo. Đặt giới hạn container là **1.000.000.000 byte**. Dùng SQLite riêng cho lần chạy thử.

| Kiểm tra | Kết quả cần đạt |
| --- | --- |
| Trang chính và `GET /healthz` | HTTP 200, healthcheck trả `OK`. |
| `GET /api/v1/routing/area` | `area_id` là `binh_thanh`. |
| Hàng Xanh → Đại học Ngoại thương | Kịch bản 03/11/2025 lúc 17:30 trả `OK`, `engine=astar_offline`, khoảng 1,14 km và ETA 9 phút. |
| Báo ngập ngoài Bình Thạnh | Trong DB demo, thử `Chợ Bến Thành ngập 30cm` và xác nhận báo cáo dùng đúng tọa độ. |
| Bộ nhớ | Theo dõi mức đỉnh của container lúc khởi động nguội, lúc nạp đồ thị và khi gọi tìm đường liên tiếp hoặc đồng thời. Chỉ deploy khi các lần chạy lặp lại còn dư RAM và container không bị dừng hoặc khởi động lại. |

API tìm đường mẫu:

```text
GET /api/route?orig=hang_xanh&dest=ftu2&date=2025-11-03&time=17%3A30
```

## 4. Deploy lên Railway và xác nhận

1. Commit bản vá trên `codex/railway-binh-thanh`. Chọn service trong môi trường demo và đặt vùng Bình Thạnh cùng ngưỡng đã kiểm thử. Nếu demo cần lưu báo cáo qua các lần redeploy, trỏ `SMARTROUTE_DB_PATH` tới một SQLite riêng trên volume demo.
2. Deploy từ checkout của nhánh demo với đúng project, environment và service. Dùng `python run_web.py` làm lệnh chạy, nghe trên `PORT` do Railway cấp và xác nhận healthcheck `/healthz` được thiết lập trong cấu hình deploy. [Railway CLI](https://docs.railway.com/cli/up) · [Railway healthchecks](https://docs.railway.com/deployments/healthchecks)
3. Khi Railway báo `SUCCESS`, mở trang chính trên URL demo, kiểm tra lại `/healthz`, vùng định tuyến và tuyến mẫu. Xem log và mức sử dụng RAM sau khi gọi API.
4. Nếu sau này đưa bản demo lên service production, lưu deployment hiện tại và cấu hình biến môi trường để có thể khôi phục. Bản đã xác nhận chạy trên production trước đó là `ff71b04`.
