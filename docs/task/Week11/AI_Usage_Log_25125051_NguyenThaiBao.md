# Full AI Usage Log — Nguyễn Thái Bảo (`25125051`)

> **Học phần** — CS252 · Computational Thinking · Lớp 25A01  
> **Dự án nhóm** — Group 06 · SmartRoute  
> **Thành viên** — Nguyễn Thái Bảo · MSSV `25125051` · GitHub `ntbaoheyhey`  
> **Mục đích** — Phụ lục cá nhân cho Phạm Tiến Dũng tổng hợp Hạng mục 4a, AI Usage Declaration của Lab 10.  
> **Cập nhật** — 12/12/2026

---

## 1. Tóm tắt công cụ AI sử dụng & lý do

| Công cụ AI | Phạm vi hỗ trợ | Lý do sử dụng | Kiểm chứng trong phần việc của Bảo |
| :--- | :--- | :--- | :--- |
| **OpenAI Codex** | Viết và kiểm thử bộ định tuyến M2/M8, tích hợp dữ liệu cao độ, so sánh giờ khởi hành, chuẩn bị bản demo, sửa slide và soạn nhật ký này. | Một thay đổi về ngưỡng ngập hoặc giờ xuất phát có thể làm đổi cả tuyến đường. Codex giúp chạy lại cùng một hành trình, lưu phản hồi API và so với kết quả trước đó. | Hồ sơ giữ các ca kiểm thử, phản hồi HTTP, ảnh giao diện và số liệu đối chiếu A* với Dijkstra. Ba video Lab 10 được kiểm tra đến từng khung hình. |
| **Claude (Anthropic)** | Giải thích A* trong báo cáo nhóm, hỗ trợ Bảo soạn yêu cầu cho Codex ở Lab 04. Lịch sử Git cũng ghi Claude là đồng tác giả ở các thay đổi về trọng số α, tuyến trung chuyển và đồ thị mở rộng. | Chia yêu cầu định tuyến thành từng bước có kết quả kiểm tra được và diễn đạt rõ các đánh đổi giữa thời gian đi, độ ngập và khả năng đi qua của xe. | Ví dụ tính tay, bộ kiểm thử ngưỡng xe, các trường hợp có hoặc mất đường đến trạm và dữ liệu đồ thị là căn cứ đối chiếu cho từng phần dưới đây. |

---

## 2. Nhật ký sử dụng AI chi tiết (Full AI Log — Group 06 SmartRoute)

### Entry 1 — Tuần 4 · Kiến trúc đồ thị và định tuyến

- **Thời gian** — 21/10/2026.
- **Công cụ** — Claude, theo khai báo AI của nhóm.
- **Nội dung yêu cầu (prompt tóm tắt)** — Giải thích vì sao A* chọn đường theo chi phí đã đi và ước lượng chi phí còn lại. Minh họa điều gì xảy ra khi một đoạn đường tăng chi phí.
- **Phần AI hỗ trợ** — Diễn giải quan hệ giữa A* và Dijkstra, rà công thức và ví dụ trong mục 4.2 của báo cáo.
- **Tự thực hiện & kiểm chứng** — Nhóm phân công Bảo mục 4.2. Ví dụ trong báo cáo được tính tay rồi đối chiếu bằng mã, với chi phí tuyến tăng từ 4 lên 6 sau khi đổi trọng số. Bản trình bày của Bảo được lưu ngày 21/10. [Khai báo của nhóm][group-declaration] · [Slide tuần 4 của Bảo][week4-slides]

### Entry 2 — Lab 04 · Dựng đồ thị Bình Thạnh, A* và dữ liệu cao độ

- **Thời gian** — 01–06/11/2026.
- **Công cụ** — Claude và OpenAI Codex.
- **Nội dung yêu cầu (prompt tóm tắt)** — Dựng đồ thị đường từ OpenStreetMap, tìm tuyến theo chi phí thay đổi, loại đoạn xe không qua được và xuất độ cao dọc đoạn đường cho mô-đun dự báo ngập.
- **Phần AI hỗ trợ** — Claude giúp Bảo soạn yêu cầu theo giai đoạn. Codex triển khai mã đọc và lưu đồ thị, thuật toán A*/Dijkstra, bước kiểm tra lại tuyến, phần lấy mẫu raster FABDEM và giao diện xem kết quả của Lab 04.
- **Tự thực hiện & kiểm chứng** — Bảo xác định phạm vi M2/M8. Codex chạy đối chiếu với NetworkX, kiểm tra các tuyến chuẩn và lưu kết quả hồi quy. Với FABDEM, hồ sơ ghi ô raster N10E106, nguồn dữ liệu và kết quả kiểm tra định dạng đầu ra. [Khai báo Lab 04 của Bảo][lab04] · [Thay đổi tích hợp FABDEM][fabdem]

### Entry 3 — Lab 06 · Demo định tuyến khi một đoạn đường bị ngập

- **Thời gian** — 16–20/11/2026.
- **Công cụ** — OpenAI Codex.
- **Nội dung yêu cầu (prompt tóm tắt)** — Trên cùng hành trình Hàng Xanh – Ung Văn Khiêm, chỉ ra vì sao Honda Vision đổi tuyến khi vùng D5 bị ngập.
- **Phần AI hỗ trợ** — Chuẩn bị kịch bản chạy trên máy, viết lệnh kiểm tra, xử lý nhãn tuyến cũ trên bản đồ, chạy máy chủ và ghi lại phản hồi HTTP cùng thao tác trình duyệt.
- **Tự thực hiện & kiểm chứng** — Bản chạy lúc 10:00 cho xe qua khu vực D5 khi độ ngập bằng 0 cm. Lúc 17:30, độ ngập mô phỏng là 32 cm, vượt ngưỡng 20 cm của Vision. Kết quả HTTP và hình trên bản đồ đều thể hiện tuyến vòng. [Báo cáo và bằng chứng Lab 06][lab06-report] · [Khai báo AI Lab 06][lab06-ai]

### Entry 4 — Lab 07 · So sánh chín giờ khởi hành

- **Thời gian** — 27/11/2026.
- **Công cụ** — OpenAI Codex.
- **Nội dung yêu cầu (prompt tóm tắt)** — So sánh chín mốc cách nhau 15 phút, dự báo độ ngập lúc xe đến từng đoạn và phân biệt chuyến chạy nhanh nhất với chuyến đến đích sớm nhất.
- **Phần AI hỗ trợ** — Viết mã so sánh trên nhánh `feat/routing-v2`, tích hợp `GET /api/departures`, chẩn đoán ca nước dâng ở D5 và dựng trang minh họa từ phản hồi của API.
- **Tự thực hiện & kiểm chứng** — Bảo chọn tính năng thuộc phần định tuyến của mình cho Lab 07. Codex chạy 11 kiểm thử. Ở ca 18:30, đợi hai giờ giúp giảm 140 giây chạy xe nhưng đến đích muộn hơn. Ca 15:59 kiểm tra riêng đoạn D5 khi nước tăng từ 0 lên 21 cm lúc 16:00. [Báo cáo và kết quả API][lab07-report] · [Khai báo AI Lab 07][lab07-ai]

### Entry 5 — Tuần 10 và Lab 08 · Ba chế độ di chuyển và tuyến hai chặng

- **Thời gian** — 01–04/12/2026.
- **Công cụ** — Claude và OpenAI Codex.
- **Nội dung yêu cầu (prompt tóm tắt)** — Cho người dùng chọn An toàn, Bình thường hoặc Gấp trong giới hạn độ ngập của xe. Khi xe cá nhân bị cô lập, tìm phương án đổi xe tại một trạm còn tiếp cận được.
- **Phần AI hỗ trợ** — Hai commit có Claude đồng tác giả triển khai ba mức α (0,30 / 0,60 / 0,85) và hàm `plan_multimodal`. Codex trích phần trung chuyển cho Lab 08, dựng bản demo và bổ sung kiểm thử.
- **Tự thực hiện & kiểm chứng** — Các ca thử kiểm tra việc đổi α vẫn giữ ngưỡng ngập cứng và ba kết quả của bộ lập tuyến gồm đi thẳng, đổi xe và hết phương án. Khi chạy lại benchmark tuần 9 trên 20 trường hợp, kết quả có 14 tuyến trực tiếp và 6 tuyến hai chặng qua Hàng Xanh. Thời gian đổi xe trong mô hình là 600 giây. [Ba chế độ α][alpha] · [Thuật toán trung chuyển][hub] · [Kết quả chạy benchmark][week9-rerun]

### Entry 6 — Tuần 10 · Mở rộng phạm vi đồ thị

- **Thời gian** — 01/12/2026.
- **Công cụ** — Claude, được ghi là đồng tác giả trong commit đưa đồ thị mở rộng vào kho mã.
- **Nội dung yêu cầu (prompt tóm tắt)** — Mở rộng bản đồ từ Bình Thạnh sang khu vực nội thành và Thủ Đức, đồng thời cho phép máy chủ chọn đồ thị phù hợp với bộ nhớ.
- **Phần AI hỗ trợ** — Triển khai phần đọc đồ thị mở rộng và cấu hình chọn khu vực. Tài liệu bàn giao ghi nguồn OpenStreetMap, ranh giới hành chính và cách tái tạo hai đồ thị cho xe máy và ô tô.
- **Tự thực hiện & kiểm chứng** — Hồ sơ lưu mã kiểm tra dữ liệu đầu vào và số nút, cạnh sau khi rút gọn. Ví dụ, đồ thị xe máy của vùng mở rộng có 146.954 nút và 330.998 cạnh có hướng. Demo trung chuyển Lab 10 dùng kịch bản Bình Thạnh. [Commit mở rộng đồ thị][city-commit] · [Dữ liệu và quy trình tái tạo][city-doc]

### Entry 7 — Tuần 11 · Rà slide ClaimFinal

- **Thời gian** — 03 và 10/12/2026.
- **Công cụ** — OpenAI Codex.
- **Nội dung yêu cầu (prompt tóm tắt)** — Dùng ảnh kết quả của ứng dụng để minh họa ba chế độ, chín giờ khởi hành và trạm đổi xe. Sửa phần D10–D12 và đặt phần giải thích ùn tắc theo khung giờ cạnh D4.
- **Phần AI hỗ trợ** — Soạn ví dụ cho slide, thống nhất cách trình bày bước loại đoạn đường, sắp xếp bảng ngưỡng của bốn dòng xe và xuất bản PDF để Bảo xem.
- **Tự thực hiện & kiểm chứng** — Các slide đối chiếu ngưỡng theo xe bằng ảnh từ giao diện SmartRoute. Bản sửa ngày 10/12 nằm trên nhánh `fix/bao-claimfinal`, có thể so trực tiếp với bộ hình minh họa ngày 03/12. [Ví dụ tuyến và trạm đổi xe][slide-examples] · [Bản sửa ClaimFinal][claimfinal]

### Entry 8 — Lab 10 · Tách video theo tính năng và lập AI Usage Log

- **Thời gian** — 10 và 12/12/2026.
- **Công cụ** — OpenAI Codex và FFmpeg/ffprobe để xử lý, kiểm tra tệp.
- **Nội dung yêu cầu (prompt tóm tắt)** — Chuẩn bị bản demo để thu giọng tiếng Việt. Theo phân công cập nhật, tách thành ba video độc lập và lập nhật ký theo mẫu của Đặng Thanh Toàn.
- **Phần AI hỗ trợ** — Codex chuẩn bị bản quay 4K và lời thuyết minh, sau đó tách tại các mốc 00:07, 00:48 và 01:10 của bản gốc. Phụ đề được canh lại theo từng clip. Codex cũng đối chiếu khai báo các lab trước với lịch sử Git để soạn tài liệu này.
- **Tự thực hiện & kiểm chứng** — Bảo yêu cầu tách mỗi tính năng thành một video. Codex đối chiếu dữ liệu hình và thời điểm của từng khung với bản gốc, kiểm tra phụ đề và giải mã cả ba MP4. Video **Ba chế độ di chuyển** dài 41 giây, **Giờ vàng khởi hành** dài 22 giây và **Trung chuyển qua Hàng Xanh** dài 34 giây. Cả ba bản xuất có độ phân giải 3840 × 2160 ở 30 khung hình/giây. [Phân công video Lab 10][lab10-task]

---

## 3. Cam kết học thuật (Academic Integrity)

- Nguyễn Thái Bảo chịu trách nhiệm về phần đồ thị và định tuyến được giao, việc rà lại nội dung khai báo và giải thích kết quả khi vấn đáp.
- Các độ sâu, ngưỡng xe, thời gian đến đích và kết quả trung chuyển trong video là số liệu của kịch bản mô phỏng. Các mục trên ghi rõ công cụ đã triển khai, chạy kiểm thử hoặc chuẩn bị tài liệu ở từng giai đoạn.
- Bản video ngày 12/12 có phần hình và phụ đề. Phần thuyết minh cần Bảo tự thu bằng giọng thật tiếng Việt trước khi nộp.

**Người khai báo** — Nguyễn Thái Bảo (`25125051`)  
**Ngày lập** — 12/12/2026

[group-declaration]: https://github.com/Dvhlong55/CS252-Group6/blob/4c8229a4d6cea3ae6f8ee0319db95deaf23155b8/docs/reports/AI_Declaration.md
[week4-slides]: https://github.com/Dvhlong55/CS252-Group6/commit/dba980a2be895edde42da2b9e35dc6402945c1ff
[lab04]: https://github.com/ntbaoheyhey/CS252-Personal/blob/f00261372f6ca2b13f6292a0971ef0c5e580cb73/25125051_W05/Exercise01/05_ai_declaration/AI_Usage_Declaration_Lab04_25125051.md
[fabdem]: https://github.com/Dvhlong55/CS252-Group6/commit/08338a925d47e4a102b8a94691489bbf8de714e6
[lab06-report]: https://github.com/ntbaoheyhey/CS252-Personal/blob/662c140b895185fd818292e7b9ac46d7359f3d05/25125051_W06/Exercise01/Report.md
[lab06-ai]: https://github.com/ntbaoheyhey/CS252-Personal/blob/662c140b895185fd818292e7b9ac46d7359f3d05/25125051_W06/README.md
[lab07-report]: https://github.com/ntbaoheyhey/CS252-Personal/blob/662c140b895185fd818292e7b9ac46d7359f3d05/25125051_W07/Exercise01/Report.md
[lab07-ai]: https://github.com/ntbaoheyhey/CS252-Personal/blob/662c140b895185fd818292e7b9ac46d7359f3d05/25125051_W07/README.md
[alpha]: https://github.com/Dvhlong55/CS252-Group6/commit/5af1cc2a6f8884282483663897e5ee8376aad511
[hub]: https://github.com/Dvhlong55/CS252-Group6/commit/09c9e92b7d66d5a5e4e2eae1ae84fb3c9d7918d2
[week9-rerun]: https://github.com/Dvhlong55/CS252-Group6/blob/4c8229a4d6cea3ae6f8ee0319db95deaf23155b8/docs/merge_logs/W9_RERUN.md
[city-commit]: https://github.com/Dvhlong55/CS252-Group6/commit/72203a8f4547606f38c80c4597126e31ec2be305
[city-doc]: https://github.com/Dvhlong55/CS252-Group6/blob/4c8229a4d6cea3ae6f8ee0319db95deaf23155b8/docs/routing/CITYWIDE.md
[slide-examples]: https://github.com/Dvhlong55/CS252-Group6/commit/3db269319036642aadecdb4f7ea3a4a877d63815
[claimfinal]: https://github.com/Dvhlong55/CS252-Group6/commit/7feba99d5b33764a8b383b45afe8d98a119017f7
[lab10-task]: https://github.com/Dvhlong55/CS252-Group6/blob/4c8229a4d6cea3ae6f8ee0319db95deaf23155b8/docs/task/Week11/lab10_demo_submission.md
