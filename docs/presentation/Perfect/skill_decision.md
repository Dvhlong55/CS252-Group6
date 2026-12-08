# Skill: Authoring CS252 Design Decision Slides (`skill_decision.md`)

Chuẩn thiết kế slide cho các **Design Decisions** trong bài thuyết trình CS252 (*Computational Thinking*), đúc kết từ `sample_decision.tex`.

---

## 1. Cấu trúc 3-Slide (6 Bước CT Chuẩn CS252)

Mỗi Decision quan trọng nên trình bày gọn trong **2–3 slide** theo đúng mạch lập luận:

1. **Slide 1 (1/3) — Vấn đề & Lựa chọn:**
   - **Question:** 1 câu hỏi thiết kế ngắn gọn, dễ hiểu.
   - **Ví dụ minh họa trực quan (Visual Example):** Nếu có đầu vào ngôn ngữ tự nhiên, công thức, hoặc kịch bản thực tế, đặt ngay dưới Question bằng `\underbrace{...}` hoặc sơ đồ nhỏ để người xem nắm bài toán trong 3 giây.
   - **1. Observation:** Hiện tượng thực tế & rủi ro nếu làm ngây thơ.
   - **2. Pattern:** Chỉ ghi đúng tên loại Pattern (ví dụ: *Feature Extraction:*, *Direct Template Matching:*), **không** thêm cụm trong ngoặc kiểu `(Fixed Info Set)` hay `(Common Keywords)`, và giữ nguyên đầy đủ nội dung gốc.
   - **3. Options Compared:** Dùng bảng 3 cột với dấu **`$\times$`** (màu `hazardRed`) cho phương án loại và **`$\checkmark$`** (màu `pathDry`) cho phương án chọn `(Chosen)`. **Không** dùng tiêu đề *Plan Solution*.

2. **Slide 2 (2/3) — Trừu tượng hóa (Abstraction):**
   - **4. Abstraction:** 1 câu tóm tắt biến bài toán đời thực thành cấu trúc dữ liệu / mô hình toán học.
   - **Pipeline trực quan (TikZ):** Vẽ luồng xử lý bằng **1 màu hộp & mũi tên thống nhất** (`draw=primaryDark`, `fill=cardBg`, mũi tên `primaryDark`). **Tuyệt đối không nhét ký hiệu toán, tên biến code, hay thông số kỹ thuật khó hiểu vào trong các hộp pipeline** — chỉ dùng cụm từ tiếng Anh phổ thông (ví dụ: *Vietnamese Text $\to$ AI Text Reader $\to$ Safety Checks $\to$ Route Finder*).
   - **Schema / Biến chính:** Chia 2 cột dùng chung **`\colhead{...}`** (cùng 1 màu `primaryDark`, không đổi màu tiêu đề cột lung tung). Giải thích từng trường ngắn gọn, dễ hiểu, có đơn vị rõ ràng.

3. **Slide 3 (3/3) — Thuật toán & Lập luận:**
   - **5. Algorithm:** Dùng trực tiếp **`Step 1:`**, **`Step 2:`** (ngắn gọn, rõ ràng). **Không** thêm nhãn hàn lâm trong ngoặc như `(Semantic Extraction)` hay `(Guardrails Validation)`, và **không** nhét số liệu benchmark/đánh giá (như $p_{50}$, MAPE) vào trong các bước thuật toán.
   - **6. Reasoning:** Ghi đúng tiêu đề **`6. Reasoning:`** (không thêm `(CS252 Modes)`), gọi tên tường minh các chế độ suy luận (*Inductive*, *Abductive*, *Deductive*, *Probabilistic*, *Deontic*, *Spatial & Temporal*) và giải thích *vì sao* chúng đảm bảo tính đúng đắn / an toàn.

---

## 2. Quy tắc Trình bày & Ký hiệu

- **Bảo toàn 100% nội dung gốc:** Tuyệt đối **không tự ý thay đổi, cắt xén, hay viết lại ý/nội dung gốc của tác giả** ở bất kỳ mục nào (*Observation*, *Pattern*, *Options Compared*, *Abstraction*, *Algorithm*, *Reasoning*). Chỉ chuẩn hóa hình thức & trực quan (đổi nhãn *Plan Solution* $\to$ *Options Compared*, gắn dấu $\times$/$\checkmark$, thêm ví dụ/pipeline minh họa, thống nhất màu sắc) trừ khi người dùng yêu cầu sửa nội dung.
- **Thống nhất màu sắc & box:** Toàn bộ pipeline box, arrow, và `\colhead` dùng chung cặp màu chủ đạo `primaryDark` + `cardBg`. Chỉ dùng `hazardRed` / `pathDry` cho các dấu trạng thái ($\times$ / $\checkmark$, `CRITICAL` / `OK`) khi thật sự cần phân biệt đúng-sai.
- **Không viết tắt tùy tiện:** Ghi rõ `Module 1`, `Decision 1` (trừ khi đã định nghĩa ở cuối slide).
- **Chân trang (`Terms:` / `Variables:`):** Mọi slide đều có đường kẻ ngang mảnh `\hrule` và dòng `Terms:` / `Variables:` cỡ nhỏ ở cuối trang giải thích hết các ký hiệu và thuật ngữ xuất hiện trên slide đó (*Nguyên tắc "Án tại hồ sơ"*).
- **Không bịa số liệu:** Mọi con số hiệu năng hoặc giả định thiết kế chưa hiệu chỉnh phải ghi rõ nguồn (`simulation`, `100 sentences`, hoặc `uncalibrated assumption`).
