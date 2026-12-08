# Kinh Nghiệm & Pipeline Lập Luận Chuẩn Computational Thinking (CS252)

> **Ghi chú:** File này tổng hợp mạch tư duy & kinh nghiệm trình bày chuẩn môn **Computational Thinking (CT)** dựa trên hệ thống bài giảng (`Slide01`–`Slide05`), rubric đồ án, và phản hồi thực tế từ giảng viên.

---

## 1. Pipeline Lập Luận Cốt Lõi (6 Bước Đạt Điểm Tuyệt Đối)

Thay vì nhảy thẳng vào công thức toán hay code kỹ thuật, một bài trình bày CT chuẩn mực phải đi theo mạch **từ thực tế đời sống $\rightarrow$ tư duy tính toán $\rightarrow$ giải pháp máy tính**:

```text
1. OBSERVATION (Quan sát thực tế)
   └──► 2. PATTERN RECOGNITION (Nhận diện quy luật — Inductive Reasoning)
           └──► 3. DECOMPOSITION / PLAN SOLUTION (Phân rã bài toán)
                   └──► 4. ABSTRACTION (Trừu tượng hóa mô hình & Data Types)
                           └──► 5. ALGORITHM DESIGN (Thiết kế thuật toán từng bước)
                                   └──► 6. REASONING & VERIFICATION (Lập luận & Kiểm chứng)
```

---

## 2. Chi Tiết Từng Bước & Cách Áp Dụng Vào Slide

### Bước 1: Observation & Human-Language Problem Framing
- **Bản chất:** Bắt đầu từ hiện tượng quan sát được ngoài đời (triều cường, xe chết máy, kẹt đèn đỏ) và phát biểu bài toán bằng **ngôn ngữ tự nhiên (3–4 dòng)** trước khi toán học hóa.
- **Công thức chuẩn để trình bày:**
  > *"Our project allows the user to enter/submit [Inputs], and our system will do [Processing/Logic], and display [Outputs] to the user."*
- **Kèm theo:** 1 cặp **Sample Input $\rightarrow$ Sample Output** cụ thể để người nghe hình dung ngay lập tức.

### Bước 2: Pattern Recognition *(Inductive Reasoning — Quy nạp)*
- **Bản chất:** Từ nhiều quan sát riêng lẻ (*Specific Observations*), rút ra các **quy luật lặp lại (Patterns)**.
- **Nguyên tắc ăn điểm tối đa (theo nhận xét của thầy):**
  - Không chỉ liệt kê Pattern suông.
  - **Với từng Pattern**, phải chỉ rõ **Pattern đó được áp dụng thế nào vào Solution**.
  - Nếu Pattern nào **trực tiếp dẫn đến việc Phân rã bài toán (Decomposition)** thì phải **chỉ rõ mối liên kết đó** (ví dụ: *thấy quy luật đứng yên chờ đèn đỏ $\neq$ lăn bánh chịu cản nước $\implies$ tách $T_{\text{travel}} = T_{\text{transit}} + T_{\text{signal}}$*).

### Bước 3: Decomposition / Plan Solution *(Chia để trị)*
- **Bản chất:** Chia nhỏ bài toán phức tạp thành các bài toán con theo 3 tiêu chí vàng trong `Slide03`:
  1. **Single Responsibility:** Mỗi module làm đúng 1 việc rõ ràng.
  2. **Understandable:** Dễ hiểu, không phụ thuộc ngữ cảnh rườm rà.
  3. **Independent:** Có thể phát triển và kiểm thử độc lập.
- Chia theo **Structural / Functional / Data-Driven Decomposition** (đầu vào, xử lý lõi, đầu ra).

### Bước 4: Abstraction *(Trừu tượng hóa — Lọc nhiễu)*
- **Bản chất (`Slide05`):** Gạt bỏ chi tiết thừa, chỉ giữ lại đúng thông tin cốt lõi để máy tính xử lý được.
- **Thể hiện trên slide dưới mục *"Abstraction of Problem Definition into Formal Specification"*:**
  1. **Data Abstraction:** Liệt kê rõ ràng **Inputs / Outputs cùng kiểu dữ liệu (Data Types)** tương ứng.
  2. **Model Abstraction:** Chuyển đường phố thực tế thành đồ thị động $G = (V, E, W(t))$, chuyển độ cao gầm xe thành ngưỡng an toàn $H_{\text{safe}}$, chuyển rủi ro thành chốt chặn 2 tầng (Hard Gate + Elastic Space).

### Bước 5: Algorithm Design *(Thiết kế thuật toán)*
- **Bản chất:** Viết thành quy trình từng bước rõ ràng mà máy tính thực thi được không cần đoán ý (ví dụ: Time-Dependent $A^*$ + Heuristic Euclidean + Look-up Table $O(1)$).
- Thể hiện sự **tiến hóa thuật toán (Iterations $I_1 \rightarrow I_4$)** để chứng minh quá trình tối ưu hóa.

### Bước 6: Reasoning & Verification *(6 Chế độ Lập luận & Kiểm chứng)*
Theo `Slide02`, 6 chế độ lập luận là "động cơ logic" đứng sau 4 trụ cột CT:
1. **Inductive Reasoning:** Đi từ quan sát hiện trường $\rightarrow$ Pattern.
2. **Spatial & Temporal Reasoning:** Định tuyến trên không gian đồ thị theo biến thời gian $t$ (triều cường dâng/rút, giờ cao điểm).
3. **Deontic Reasoning:** Mô hình hóa ràng buộc bắt buộc/cấm đoán (Hard Safety Gate: bắt buộc $H_{\text{water}} < H_{\text{safe}}$).
4. **Probabilistic Reasoning:** Xử lý bất định (đèn đỏ ngẫu nhiên theo Webster, độ tin cậy tin báo cộng đồng).
5. **Deductive Reasoning:** Thực thi thuật toán $A^*$ từ quy tắc tổng quát $\rightarrow$ lộ trình tối ưu $P^*$.
6. **Abductive Reasoning:** Truy vết nguyên nhân lỗi (tại sao V1/V2 chết máy 56–67%) và kiểm chứng bằng thực nghiệm / đối sánh (Google Maps / Simulation Benchmark).

---

## 3. Bài Học Kinh Nghiệm Rút Ra Khi Làm Slide & Thuyết Trình

- **Không nhồi nhét kỹ thuật trước khi giải thích tư duy:** Môn CT chấm *cách bạn suy nghĩ và biến vấn đề mơ hồ thành quy trình tính toán*, không phải chấm độ dài code.
- **Đừng để đứt gãy mạch liên kết:** Luôn trả lời rõ câu hỏi *"Từ Observation/Pattern nào mà nhóm nghĩ ra Decomposition/Solution này?"*.
- **Tăng chiều sâu tư duy (Thinking Difficulty):** Hệ thống không chỉ là tìm đường ngắn nhất đơn thuần, mà phải có các bài toán tư duy khó hơn (ví dụ: ghép nối đa ràng buộc theo thời gian thực, xử lý tin giả cộng đồng, tối ưu đa mục tiêu qua tham số $\alpha$, cân bằng tốc độ truy vấn thời gian thực).
