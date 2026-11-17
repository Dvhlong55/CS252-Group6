# Thông Báo Chốt Phân Công Tuần Code & Demo Sản Phẩm

> **Dự án:** Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time  
> **Môn học:** CS252 - Computational Thinking | Nhóm 06  
> **Mục tiêu sprint:** Tập trung toàn lực code các module kỹ thuật và hoàn thiện hệ thống để tuần tới chạy live demo trên lớp.  
> **Khu vực thử nghiệm (Scope):** **Quận Bình Thạnh, TP.HCM**  

---

## 1. Phạm Vi Bản Đồ Thử Nghiệm (Scope)

> [!IMPORTANT]
> **Chốt cứng phạm vi bản đồ là Quận Bình Thạnh (TP.HCM).**  
> Tuyệt đối **không** tải đồ thị toàn TP.HCM để tránh việc OSMnx ngốn RAM, tràn bộ nhớ và làm chậm thời gian tìm đường khi thao tác live demo trực tiếp trên lớp. Các thành viên (đặc biệt là **Thái Bảo** và **Thanh Toàn**) cần thiết lập đúng bounding box / query cho khu vực Bình Thạnh.

---

## 2. Bảng Phân Công Nhiệm Vụ Chi Tiết

| Thành viên | Nhiệm vụ kỹ thuật phụ trách | Nhánh Git chỉ định | Output / Deliverables dự kiến |
| :--- | :--- | :--- | :--- |
| **Nguyễn Thái Bảo** | Dùng OSMnx trích xuất đồ thị OpenStreetMap khu vực thí điểm (Bình Thạnh) và cài đặt thuật toán tìm đường tất định $A^*$ / Dijkstra né các cạnh có chi phí tăng cao (+ / phạt). | `feat/osm-routing` | Module load graph OSMnx Bình Thạnh + Router ($A^*$ / Dijkstra) hỗ trợ dynamic edge weights. |
| **Lê Quang Nguyên Phúc** | Xây dựng module LLM bóc tách tin báo thô/bài báo thành JSON chuẩn cấu trúc (`street`, `depth`, `severity`) và quản lý bảng băm **Delta Overlay** lưu vết sự cố tạm thời. | `feat/llm-hazard-parser` | Script/Class LLM Hazard Parser + Hash table Delta Overlay cập nhật sự cố theo thời gian thực. |
| **Phạm Trung Duy** | Thu thập bộ dữ liệu thông số gầm xe/ngưỡng an toàn $H_{\text{safe}}$ cho các dòng xe phổ biến; code hàm xác suất lọc nhiễu tin báo cộng đồng (gom tin cùng tọa độ/thời gian để loại bỏ tin ảo). | `feat/crowd-probability` | Dataset $H_{\text{safe}}$ + Hàm xác suất đồng thuận (P7: gom tin trong bán kính 50m / 5 phút). |
| **Trần Đức Toàn** | Cài đặt mô hình trễ đèn đỏ ngã tư (Webster); xây dựng logic trigger cảnh báo (voice/rung/pop-up) khi xe sắp tiến vào đoạn nguy hiểm (ổ gà, ngập sâu). | `feat/traffic-alert-system` | Hàm tính trễ $E[\text{Delay}]$ theo Webster + Logic trigger cảnh báo nguy hiểm thời gian thực. |
| **Phạm Tiến Dũng** | Cài đặt module dự báo ngập từ lịch sử triều cường + dữ liệu mưa (M5) và hoàn thiện hàm tính chi phí động $W(e,t)$. | `feat/flood-predictor` | Module dự báo mực nước ngập (M5) + Hàm tính trọng số cạnh động $W(e,t)$. |
| **Đặng Thanh Toàn** | Xây dựng 3 kịch bản test-case thực tế tại Bình Thạnh để kiểm thử thuật toán và đo đạc số liệu Before/After phục vụ cho bài đánh giá. | `feat/benchmark-eval` | 3 test cases benchmark (Bình Thạnh) + Script đo lường số liệu so sánh Before/After. |
| **Đỗ Viết Hoàng Long** | Đảm nhận dựng toàn bộ Giao diện App Demo (Streamlit + Folium) trực quan, kết nối backend các module vào pipeline chung và trực tiếp thao tác live demo trên lớp. | `feat/streamlit-demo` | Web App Demo hoàn chỉnh tích hợp luồng tìm đường, hiển thị bản đồ ngập/cảnh báo và live demo. |

---

## 3. Lưu Ý Phối Hợp & Giao Tiếp Giữa Các Module (Interface Constraints)

Nhằm đảm bảo quá trình tích hợp không bị xung đột dữ liệu, các nhóm phụ trách module liên quan cần tuân thủ nghiêm ngặt các giao ước giao tiếp sau:

### 3.1. Cặp Duy & Phúc (LLM Parser $\rightarrow$ Crowd Probability Filter $\rightarrow$ Delta Overlay)
* **Nguyên Phúc:** Module LLM Parser bóc tách tin thô thành định dạng JSON chuẩn:
  ```json
  {
    "street": "string",
    "depth": "float (cm / m)",
    "severity": "low | medium | high | critical",
    "timestamp": "ISO-8601 string",
    "coordinates": [latitude, longitude]
  }
  ```
* **Trung Duy:** Hàm xác suất lọc nhiễu đồng thuận (**P7**): gom cụm các tin báo trong phạm vi **bán kính 50m** và **khoảng thời gian 5 phút**.
* ⚠️ **Nguyên tắc tích hợp:** Phải thống nhất cấu trúc object trung gian ngay từ đầu. Dữ liệu sau khi Phúc parse **bắt buộc phải qua bộ lọc xác suất của Duy xác nhận là "sự cố thật"** thì mới được phép ghi vào bảng băm **Delta Overlay**.

### 3.2. Cặp Đức Toàn & Tiến Dũng (Webster Signal Delay $\rightarrow$ Dynamic Cost $W(e,t)$)
* **Đức Toàn:** Code mô hình trễ đèn Webster, đóng gói thành một hàm con chuẩn trả về kỳ vọng thời gian trễ:
  $$E[\text{Delay}] = \text{webster\_delay}(\dots)$$
* **Tiến Dũng:** Cài đặt hàm chi phí cạnh tổng thể $W(e,t)$:
  $$W(e, t) = \text{base\_cost} + E[\text{Delay}] + \Delta W_{\text{hazard}}$$
* ⚠️ **Nguyên tắc tích hợp:** Dũng sẽ trực tiếp `import` hàm con trả về $E[\text{Delay}]$ từ module của Toàn để cộng vào chi phí cạnh trong $W(e,t)$. Toàn cần thiết kế interface hàm rõ ràng, input/output minh bạch.

---

## 4. Deadline & Quy Định Gộp Code (Git Workflow)

> [!WARNING]
> ### ⏰ Hạn Chốt Hoàn Thành (Hard Deadline)
> **Trước 23:59 Thứ 5**  
> Mọi thành viên bắt buộc phải hoàn thành và đẩy code lên nhánh của mình trước mốc thời gian này để **Thanh Toàn** có đủ thời gian chạy bộ test-case kiểm thử (benchmark) trên toàn bộ hệ thống.

### 🌿 Quy Tắc Git:
1. **Tuyệt đối KHÔNG commit thẳng lên nhánh `main`.**
2. **Làm việc đúng nhánh:** Mỗi người chỉ làm việc trên đúng nhánh tính năng (`feat/...`) đã được phân công ở bảng trên.
3. **Quy chuẩn commit message rõ ràng:**
   * `feat: ...` khi thêm chức năng / module mới.
   * `test: ...` khi viết hoặc cập nhật test cases.
   * `fix: ...` khi sửa lỗi.
   * `docs: ...` khi cập nhật tài liệu liên quan.
4. **Tạo Pull Request (PR) gộp vào nhánh `demo`:**
   * Sau khi hoàn tất và test kỹ tại local, tạo Pull Request trỏ vào nhánh `demo`.
   * Cả nhóm sẽ cùng review, kiểm tra tích hợp và nghiệm thu độ ổn định trên nhánh `demo` trước khi chuẩn bị cho buổi thuyết trình và demo thực tế trên lớp.
