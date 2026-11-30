# PHÂN CÔNG SLIDE THUYẾT TRÌNH & BÁO CÁO FINAL (WEEK 10)
## Nguyên tắc cốt lõi: Mọi quyết định thuật toán đều đi từ *Observation $\rightarrow$ Pattern $\rightarrow$ Algorithm $\rightarrow$ Reasoning*

> **Người thuyết trình chính (Presenters):** **Đỗ Viết Hoàng Long** & **Lê Quang Nguyên Phúc**  
> **Mục tiêu:** Đáp ứng 100% góp ý của giảng viên trong [claim.md](../../task/Week9/claim.md) và mạch lập luận CT trong [experience.md](../../task/Week9/experience.md).

---

## 1. CẤU TRÚC SLIDE & PHÂN CÔNG NỘI DUNG (7 THÀNH VIÊN)

Mỗi thành viên phụ trách **tính năng/module nào** thì tự viết phần **Observation $\rightarrow$ Pattern $\rightarrow$ Plan Solution $\rightarrow$ Algorithm $\rightarrow$ Reasoning** của tính năng đó vào file Report tương ứng để ghép lên Slide:

### 1. ĐỖ VIẾT HOÀNG LONG (`25125024`) — *Co-Presenter, Problem Framing & Core Patterns*
- **Mục *"Abstraction of Problem Definition into Formal Specification"* (Theo yêu cầu thầy):**
  - Viết đoạn mô tả bài toán bằng **ngôn ngữ tự nhiên (3–4 dòng)** theo đúng mẫu: *"Our project allows the user to enter..., our system will do..., and display..."*.
  - Đưa 1 cặp **Sample Input $\rightarrow$ Sample Output** cụ thể.
  - Chuẩn hóa **Slide 1 (Formal Optimization)** đặt dưới tiêu đề trên.
- **Chuỗi Core Patterns & Decomposition:**
  - Hệ thống hóa các **Pattern cốt lõi** và **chỉ rõ Pattern nào dẫn đến Decomposition** (tách $T_{\text{transit}} + T_{\text{signal}}$, tách 2 tầng Hard Gate vs. Elastic Space, tách Graph tĩnh vs. Delta Overlay).
- **MoSCoW & Live Demo Flow** (`SECTION_4`).

### 2. LÊ QUANG NGUYÊN PHÚC (`25125070`) — *Co-Presenter & AI Parser / RSS*
- **Nhiệm vụ Slide & Report (`SECTION_2`):**
  - Giải thích *Observation $\rightarrow$ Pattern $\rightarrow$ Algorithm $\rightarrow$ Reasoning* cho:
    1. **AI Semantic Parser + Regex Offline Fallback + Guardrails** (vì sao dùng AI hiểu ngôn ngữ bất định nhưng phải khóa chặt bằng thuật toán tất định khi tìm đường).
    2. **RSS Báo chí (`feedparser`) + Delta Overlay $O(1)$** (cập nhật sự cố tức thì không cần rebuild đồ thị).
- **Nhiệm vụ thuyết trình:** Trình bày phần kiến trúc trợ lý AI, luồng nhập liệu tự nhiên, và phối hợp demo trực tiếp.

### 3. NGUYỄN THÁI BẢO (`25125051`) — *Routing & Advanced Path Algorithms*
- **Nhiệm vụ Slide & Report (`SECTION_3`):**
  - Viết phần *Observation $\rightarrow$ Pattern $\rightarrow$ Algorithm $\rightarrow$ Reasoning* cho:
    1. **Time-Dependent $A^*$** + Heuristic Euclidean + FIFO + $O(1)$ lookup cache (so sánh với Dijkstra/RL).
    2. **Bounded Penalty Alternatives** (`< 70%` overlap, `<= 1.5x` ETA).
    3. **Tính năng mới — Departure-Time Optimization** (quét $t_0$ theo cửa sổ thủy triều/cao điểm).
    4. **Tính năng mới — Multi-Modal Hub Transfer ($V_{\text{hub}}$)** (tách 2 chặng qua bãi xe/Metro để cứu 9% ca `NO_SAFE_ROUTE`).

### 4. PHẠM TIẾN DŨNG (`25125041`) — *Hydrology, Flood Depth & Safety Buffer*
- **Nhiệm vụ Slide & Report (`SECTION_1`):**
  - Viết phần *Observation $\rightarrow$ Pattern $\rightarrow$ Algorithm $\rightarrow$ Reasoning* cho:
    1. **Mô hình thủy triều điều hòa UTide** ($M_2, S_2, K_1, O_1$) & cộng hưởng ngập Triều + Mưa (`water_depth.py`, nguyên tắc *Fail-Closed*).
    2. **Hàm cản thủy lực từng khúc $\Phi_{\text{water}}$** & hàm trọng số $W(e,t)$.
    3. **Tính năng mới — Tốc độ dâng nước $\frac{dH}{dt}$ & Safety Buffer** phục vụ cảnh báo sớm.

### 5. PHẠM TRUNG DUY (`25125010`) — *Data Types, Clearance & Crowd Consensus*
- **Nhiệm vụ Slide & Report (`SECTION_3` + Slide Formal Spec):**
  - **Lập bảng Inputs / Outputs & Data Types chi tiết** (đặt dưới mục *"Abstraction of Problem Definition into Formal Specification"* theo yêu cầu thầy).
  - Viết phần *Observation $\rightarrow$ Pattern $\rightarrow$ Algorithm $\rightarrow$ Reasoning* cho:
    1. **Bộ lọc đồng thuận Không gian–Thời gian ($P_7$)** ($r \le 50\text{ m}, \Delta t \le 300\text{ s}, K \ge 2$, Official Bypass & công thức **Noisy-OR** $P = 1 - \prod(1 - p_i)$).
    2. **138-Vehicle Clearance Profiler ($H_{\text{safe}}$)** & học xe tùy chỉnh.

### 6. TRẦN ĐỨC TOÀN (`25125091`) — *Signals, Point of No Return & Alerts*
- **Nhiệm vụ Slide & Report (`SECTION_1`):**
  - Viết phần *Observation $\rightarrow$ Pattern $\rightarrow$ Algorithm $\rightarrow$ Reasoning* cho:
    1. **Kỳ vọng trễ đèn đỏ Webster** ($T_{\text{signal}} = \frac{R_v^2}{2(R_v + G_v)} \cdot \frac{1}{C_{\text{traffic}}(t)}$) thay cho camera SPaT.
    2. **Cảnh báo tiệm cận 3 mức (`INFO`/`WARNING`/`CRITICAL`) & Tính năng mới *Point of No Return*** tại ngã tư cuối trước vùng trũng.
    3. **Mobile Web Telemetry** (GPS `watchPosition`, Web Speech TTS, Visual Flash/Beep cho iOS).

### 7. ĐẶNG THANH TOÀN (`25125090`) — *Evaluation, Google Maps Ground Truth & User Survey*
- **Nhiệm vụ Slide & Report (`SECTION_5`):**
  - Tổng hợp toàn bộ số liệu kiểm chứng:
    1. **Benchmark thuật toán ($I_1 \to I_4$) & phiên bản ($V_1 \to V_3$)**.
    2. **Đối sánh Google Maps Ground Truth** (kèm ảnh chụp thực tế từ nhóm).
    3. **Kết quả Google Form đánh giá người dùng** (biểu đồ điểm trung bình 1–5 sao theo tiêu chí + tổng hợp góp ý mở).
    4. **Đánh giá hiệu quả tính năng mới** (*Departure-Time* tiết kiệm bao nhiêu phút & *$V_{\text{hub}}$* giảm tỷ lệ cô lập `NO_SAFE_ROUTE`).

---

## 2. CHECKLIST NỘP BÀI MOODLE (TRƯỚC 11:00 THỨ BA 01/12/2026)

- [ ] **Report (.docx):** Hoàn thiện 5 file `SECTION_*.md` trong `report/Week10_Final/`, xuất sang Word (`.docx`) sạch đẹp, kiểm tra công thức & hình ảnh.
- [ ] **Slide (.pptx):** Cập nhật Slide bám sát nội dung `Week10_Final/`, xuất sang `.pptx` (nếu file nặng vượt giới hạn Moodle thì tách thành `Part1.pptx`, `Part2.pptx`).
- [ ] **Nộp bài:** Dùng **duy nhất 1 tài khoản Moodle** đại diện Nhóm 06 nộp cả Slide (`.pptx`) và Report (`.docx`) trước **11:00 AM ngày 01/12/2026**.
