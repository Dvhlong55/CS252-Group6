# Bảo vệ M2/M8 — Nguyễn Thái Bảo

Đây là ghi chú diễn tập, không phải xác nhận Bảo đã đọc hiểu mã.
**Human review pending:** Bảo phải tự đọc mã, chạy kiểm thử và giải thích được các quyết định trước khi trình bày.
Mọi kết quả thời gian di chuyển và ngập dưới đây là **simulation**, không phải đo ngoài đường.

### 1. Phạm vi của em là gì?

M2 tạo đồ thị đường có hướng, đa cạnh và lưu cache offline; M8 tìm đường, kiểm chứng và giải thích kết quả. Đầu vào là hai điểm, thời điểm xuất phát và xe; đầu ra là đường hợp lệ hoặc trạng thái từ chối rõ ràng.
Bằng chứng: [hợp đồng API](INTEGRATION.md).

### 2. Ranh giới Bình Thạnh lấy từ đâu?

GADM 4.1 cung cấp polygon quận cũ, diện tích khoảng 20,697 km² và tâm cách điểm tham chiếu khoảng 685 m. Ranh giới và buffer 400 m được giữ nguyên. API bản đồ chính thức của OSM đã cung cấp dữ liệu mới khi Overpass lỗi; độ phủ chiều dài đường trong polygon đạt 97,370% cho G-B và 95,697% cho G-A. Các đoạn thiếu vẫn được tính vào mẫu số; đây không phải tuyên bố phủ 100% hay kiểm chứng lòng sông độc lập.
Bằng chứng: [số liệu và phương pháp](evidence/ROAD_COVERAGE.md), [CSV](evidence/road_length_coverage.csv), [bản đồ](evidence/graph_extent.png).

### 3. CF bằng 1,2 có mâu thuẫn với CF không quá 1 không?

CF tốc độ trong W_eff thuộc khoảng (0,1], còn CF hàng đợi của công thức đèn là một hệ số khác. Với R=90, G=30 và hệ số đèn 1,2, thời gian chờ kỳ vọng là 40,5 giây.
Bằng chứng: [ví dụ công thức](evidence/reference_examples.csv).

### 4. Vì sao scooter và SUV khác nhau ở cùng mức nước?

Ngưỡng mô hình của SCOOTER_AUTO là 0,20 m, còn SUV là 0,50 m. Ở 0,32 m, scooter phải tránh cạnh; SUV có thể đi nhưng chịu chi phí tăng, không phải được khuyến cáo đi qua ngập thật.
Bằng chứng: [demo xe](evidence/demo_vehicle_clearance.txt).

### 5. Vì sao không dùng mức phạt thật lớn?

Một mức phạt hữu hạn vẫn có thể rẻ hơn đường vòng rất dài. Vô cực biểu diễn điều cấm và bị loại trước khi thêm vào heap, nên không thể đổi an toàn lấy thời gian.
Bằng chứng: [phản ví dụ](evidence/infinity_vs_penalty.csv).

### 6. A* dựa vào chứng minh nào?

Khoảng cách chim bay chia tốc độ tối đa không vượt chi phí tự do của đường đi. Chiều dài cạnh không nhỏ hơn khoảng cách hai đầu, còn đèn và ngập chỉ tăng chi phí, nên heuristic nhất quán.
Bằng chứng: [kiểm tra toàn đồ thị](../../tests/routing/test_regression.py), [chứng minh](REPORT_graph_routing.md).

**Ứng viên đã cân nhắc và loại — Duan và cộng sự (2025).** Bài “Breaking the Sorting Barrier for Directed Single-Source Shortest Paths” chứng minh SSSP tất định `O(m log^(2/3) n)` trên đồ thị có hướng với trọng số thực tĩnh, không âm. Đây chỉ là cân nhắc lý thuyết/tài liệu: dự án không triển khai hay benchmark thuật toán này. Bài toán tính khoảng cách từ một nguồn tới mọi đỉnh không có cách dừng sớm tại đích như truy vấn điểm-điểm của chúng em. Với `n ≈ 16k` để minh họa, `(log₂ n)^(1/3) ≈ 2,4×`, trước các hằng số có thể lớn; đó không phải mức tăng tốc đo được, cũng không phải số đỉnh hiện tại. P95 thực đo được đối chiếu trực tiếp với mốc 200 ms trong CSV. Đổi bộ tìm đường này tự nó không cải thiện độ chính xác ETA hay mức tiết kiệm. Quyết định: trích dẫn, không triển khai.
Bằng chứng: [bài gốc, Định lý 1.1 và Bổ đề 3.12](https://arxiv.org/abs/2504.17033), [p95 hiện tại](evidence/performance_summary.csv), [quyết định ở §4](REPORT_graph_routing.md).

### 7. Tại sao phải giữ key của cạnh?

Hai nút có thể nối bằng nhiều cạnh khác nhau về hình học, hướng hoặc quyền truy cập. Nếu chỉ lưu hai đầu nút, bộ kiểm chứng có thể kiểm tra nhầm cạnh so với cạnh được tìm kiếm.
Bằng chứng: [đếm cạnh song song](evidence/graph_patterns.csv).

### 8. Điểm người dùng không đúng vị trí một nút thì sao?

API snap tới nút gần nhất và từ chối nếu vượt giới hạn khoảng cách. Sai số snap phải được báo cáo riêng vì ETA trên đường không bao gồm toàn bộ quãng tiếp cận.
Bằng chứng: [phép đo snap](evidence/graph_coverage.csv), [API](../../src/smartroute/routing/api.py).

### 9. Các trạng thái có ý nghĩa gì?

OK là đường vượt kiểm chứng theo dữ liệu đang dùng; DEGRADED_DATA cho biết dữ liệu cũ nhưng vẫn được kiểm tra. NO_SAFE_ROUTE không được vẽ như đường đi hợp lệ, còn INVALID_INPUT báo đầu vào hoặc chế độ không hợp lệ.
Bằng chứng: [tích hợp UI](INTEGRATION.md).

### 10. Snapshot khác TD ở đâu?

Snapshot đóng băng chi phí lúc xuất phát, nhưng bộ kiểm chứng vẫn đọc nguy cơ ở thời điểm đến cạnh. V3-TD dùng dự báo bậc thang tại thời điểm đến và một bao trên đơn điệu để bảo đảm FIFO.
Bằng chứng: [so sánh thời gian](evidence/td_summary.csv), [mã TD](../../src/smartroute/routing/temporal.py).

### 11. Tại sao cần bộ kiểm chứng riêng?

Tìm kiếm có thể trả về một ứng viên đúng theo snapshot nhưng không còn an toàn khi tới cạnh. Bộ kiểm chứng đi lại đúng các key, tính lại tổng và kiểm tra nguy cơ; ứng viên sai bị từ chối, cạnh bị chặn được loại và tìm lại tối đa 3 lần trước khi báo NO_SAFE_ROUTE.
Bằng chứng: [demo giữa chuyến](evidence/demo_midtrip.txt).

### 12. Dữ liệu cũ hoặc CLOSED được xử lý thế nào?

Staleness được phản ánh trong trạng thái và lời giải thích, không bị giấu như dữ liệu mới. CLOSED không tự biến mất theo decay/TTL trong stub hiện tại; dự báo TD phải khai báo sự thay đổi một cách tường minh.
Bằng chứng: [stub](../../src/smartroute/routing/stubs.py), [verifier](../../src/smartroute/routing/verify.py).

### 13. G-B hơn G-A ở điểm nào?

Mẫu gồm 600 tâm công trình được chọn độc lập từ footprint Microsoft trong polygon, không dựa vào đường của G-A hay G-B. Bảng so sánh khoảng cách snap, khả năng kết nối, ETA mô phỏng, bộ nhớ và thời gian; lối vào và nhu cầu thực chưa được kiểm chứng.
Bằng chứng: [600 điểm và 300 cặp](evidence/graph_coverage.csv).

### 14. So sánh I1 có công bằng chưa?

I1 tĩnh thắng truy vấn dùng lại trọng số đã dựng, và kết quả đó được giữ nguyên. I1-dynamic tính cả dựng lại trọng số và bỏ cạnh vô cực cho mỗi overlay/xe/giờ mới, rồi so chi phí với Dijkstra và A*.
Bằng chứng: [I1 tĩnh](evidence/algorithm_summary.csv), [I1 động](evidence/dynamic_i1_summary.csv).

### 15. Ground truth có thật sự độc lập không?

Bộ đánh giá đọc YAML riêng, dùng các luồng ngẫu nhiên theo cạnh/nút và không nhập công thức routing. T-base vẫn sao chép giả định lịch sử; T-perturbed và T-adversarial thay đổi phân phối để kiểm tra độ nhạy, không biến mô phỏng thành thực nghiệm.
Bằng chứng: [kiểm thử độc lập](../../tests/routing/test_truth.py), [thứ hạng](evidence/rank_stability.csv).

## Mười câu khó nhất

### 16. [Khó] Zero vi phạm có chứng minh an toàn ngoài đường không?

Không: sweep kiểm tra bất biến với đầu vào mô hình, còn độ sâu thật có thể khác dự báo. Một cohort adversarial trước sửa access có một chuyến V3 gặp cạnh nguy hiểm; cohort cuối có không, nhưng không được suy ra bảo đảm ngoài thực tế.
Bằng chứng: [cohort trước](evidence/before_access_fix/rank_stability.csv), [cohort cuối](evidence/rank_stability.csv).

### 17. [Khó] Vì sao không đạt tiết kiệm 15–25%?

Mục tiêu gốc vẫn giữ, còn mức đo ở cohort hiện tại thấp hơn ngưỡng dưới. Bảng phân rã từng cặp an toàn đo đóng góp lái xe, đèn và ngập, cùng số chuyến bị loại khỏi mẫu so sánh. Đây là phân tích số học trên simulation; chưa cô lập tác động của mật độ lưới hoặc biên độ tắc nghẽn.
Bằng chứng: [scorecard](evidence/kpi_scorecard.csv), [phân rã saving](evidence/saving_components.csv).

### 18. [Khó] MAPE vượt 8% thì còn tuyên bố thành công được không?

Không được tuyên bố đạt KPI ETA; bảng ghi rõ NOT MET. Phân rã từng chuyến cho thấy dự đoán thiếu thời gian lái là thành phần lớn nhất ở T-base, còn sai số đèn có thể cộng hoặc triệt tiêu một phần. Cần đo tốc độ, đèn và nước thực để hiệu chỉnh thay vì sửa truth cho đẹp kết quả.
Bằng chứng: [phân rã sai số ETA](evidence/error_components_summary.csv), [trường hợp xấu nhất](evidence/worst_cases.csv).

### 19. [Khó] Vì sao số liệu đổi sau khi sửa motorcar?

Bản dựng cache thủ công đã làm mất tag motorcar trên một số cạnh; bản dựng chung đã khôi phục điều cấm cho xe hơi. Tập nút phù hợp xe hơi thay đổi, kéo theo mẫu OD mới, nên không được coi chênh lệch cohort là tác động nhân quả của một tối ưu thuật toán.
Bằng chứng: [nhật ký sửa](FIX_LOG.md), [kết quả được giữ lại](evidence/before_access_fix/scenario_summary.csv).

### 20. [Khó] V3-TD tối ưu theo thực tế hay theo bao trên?

Nó tối ưu theo mô hình bao trên bảo thủ đã khai báo, không theo mọi khả năng diễn biến ngoài đường. FIFO giữ đúng khi thời điểm đến cạnh là một trong các đầu vào của hàm đã được chứng minh, chứ không áp dụng tự động cho callable bất kỳ.
Bằng chứng: [bao trên và miền thời gian](../../src/smartroute/routing/temporal.py).

### 21. [Khó] Tại sao nước rút mà đường vẫn đóng trong truy vấn?

Một đoạn vô cực phải được giữ lại trong bao trên để thời điểm đến không giảm từ vô cực xuống hữu hạn. Truy vấn mới sau lúc nước rút có thể mở lại cạnh; muốn chờ tại nút trong cùng truy vấn phải xây dựng trạng thái chờ tường minh.
Bằng chứng: [kiểm thử nước rút](../../tests/routing/test_temporal.py).

### 22. [Khó] Tại sao TD chưa có các đường thay thế?

Phạt mục tiêu và tiến đồng hồ thời gian là hai đại lượng khác nhau, nên một nhãn cho mỗi nút không đủ để bảo đảm tối ưu mục tiêu phạt trong mọi trường hợp TD. API chỉ trả đường TD tốt nhất đã kiểm chứng; các phương án thay thế hiện thuộc snapshot.
Bằng chứng: [hợp đồng TD](INTEGRATION.md), [API](../../src/smartroute/routing/api.py).

### 23. [Khó] Có sửa truth sau khi thấy kết quả không?

Tham số được commit riêng tại 5d0651d trước commit thêm kết quả, và tệp đó không đổi trong các sửa tiếp theo. Các bảng trước thay đổi đồ thị vẫn được giữ, vì sửa dữ liệu đầu vào cũng có thể đổi mẫu và kết luận.
Bằng chứng: [tham số đóng băng](../../benchmarks/routing/truth_params.yaml), [manifest hash](evidence/benchmark_manifest.json).

### 24. [Khó] Benchmark nhanh có phải do bỏ công việc khỏi timer?

Gate hiệu năng chạy tiến trình riêng, tính cả đường tốt nhất và verifier, nhưng báo rõ không gồm alternatives, snap tọa độ hay lần nạp đầu tiên. Thời gian nạp và RSS được đo riêng; I1-dynamic đưa dựng trọng số vào timer thay vì giấu dưới tên setup.
Bằng chứng: [hai chế độ hiệu năng](evidence/performance_summary.csv), [query động](evidence/dynamic_i1_queries.csv).

### 25. [Khó] Thêm 5 cm có giải quyết sai số độ sâu không?

Thí nghiệm margin chỉ minh họa một hành lang và phân phối nhiễu đã cố định; đổi đường làm giảm các lần gặp nguy hiểm trong mẫu nhưng tăng ETA. Nó không chứng minh mọi cạnh khác đều khô, cũng không thay thế việc Bảo đọc mã và nhóm kiểm chứng dữ liệu thật.
Bằng chứng: [margin simulation](evidence/monte_carlo_summary.csv), [tuyên bố AI](../reports/AI_Declaration.md).

## Kịch bản demo 3 phút — offline

Chạy trước: `python benchmarks/routing/defense_demo.py`.
Script chặn truy cập mạng, nạp graph cache thật và dùng nước ngập **simulation**.

- **0:00–0:20:** Nêu input/output và các ngưỡng xe; xác nhận đây không phải đo ngập ngoài đường.
- **0:20–1:10:** Mở [demo hai xe](evidence/demo_vehicle_clearance.txt). Cùng cạnh 0,32 m: scooter đi vòng, SUV đi qua cạnh với chi phí tăng.
- **1:10–2:10:** Mở [demo giữa chuyến](evidence/demo_midtrip.txt). Nước xuất hiện sau khi xuất phát, trước lúc tới cạnh: bộ kiểm chứng từ chối đường của snapshot rồi V3 tìm lại đường tránh; TD tránh ngay từ đầu.
- **2:10–2:40:** Mở [scorecard](evidence/kpi_scorecard.csv). Đọc đúng hai KPI NOT MET và giới hạn của zero vi phạm mô phỏng.
- **2:40–3:00:** Nêu phần đường còn thiếu dù độ phủ vượt 95%, sai số footprint và nhu cầu, giới hạn FIFO; nhắc human review vẫn pending.

Đầu ra máy đọc: [manifest demo](evidence/demo_manifest.csv).
