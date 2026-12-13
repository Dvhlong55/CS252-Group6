# Full Git Commit Log & Contribution Summary — Group 06 (`main` branch)

> **Phụ trách xuất Full Log (Mục 3a):** Phạm Trung Duy (`25125010`)  
> **Phụ trách viết Summary (Mục 3b):** Đặng Thanh Toàn (`25125090`)  
> **Kho mã nguồn (Public GitHub):** `https://github.com/Dvhlong55/CS252-Group6`  
> **Nguồn:** `git log main` (chạy trực tiếp trên repository `CS252-Group6`, cập nhật 12/12/2026).

---

## Phần A — Summary Đóng Góp & Danh Sách 7 Video Demo (Lab 10)

> *Ghi chú:* Tổng tỷ lệ đóng góp của 7 thành viên vừa tròn **100%** (phân bổ cân bằng theo khối lượng module, báo cáo, kiểm thử và tích hợp thực tế; các thành viên/nhóm trưởng có thể rà lại trước khi đóng gói `Group06_ZipTool.zip`).  
> *Ngoài 527 commit trực tiếp của 7 thành viên trên `main`, repo có thêm 5 commit công cụ/đồng tác giả ghi nhận dưới tên `Claude` (tổng 532 commit trên `main`).*

| MSSV | Họ và tên | GitHub Username | Số commit (`main`) | % đóng góp | Tóm tắt công việc chính | Link Video Demo YouTube (Unlisted/Public) |
| :---: | :--- | :--- | :---: | :---: | :--- | :--- |
| `25125024` | **Đỗ Viết Hoàng Long** | `Dvhlong55` | 166 | **15%** | Team Leader, CT Design & Decomposition, định hướng thảo luận các sub-group, Web UI (HTML5/JS PWA), D14 Credit Score & D7A 5-step LUT, tích hợp pipeline & hoàn thiện Slide/Report. | 1. Cập nhật lộ trình di chuyển trực tiếp: [https://youtu.be/JTgOdp4iDZ8](https://youtu.be/JTgOdp4iDZ8)<br>2. Thu gọn và mở rộng dashboard cho mobile: [https://youtu.be/NDUvqC16IoA](https://youtu.be/NDUvqC16IoA)<br>3. Lấy địa chỉ từ thao tác ghim: [https://youtu.be/3aMxPlR6YDo](https://youtu.be/3aMxPlR6YDo)<br>4. Chọn xe, khởi tạo xe mới: [https://youtu.be/SHdVQDDcE_g](https://youtu.be/SHdVQDDcE_g)<br>5. Đăng kí và đăng nhập tài khoản người dùng: [https://youtu.be/gmoaRkNda44](https://youtu.be/gmoaRkNda44)<br>6. Xử lý ngoại lệ & lỗi nhập liệu (Exceptional Flow 1): [https://youtu.be/e5RQtXHE4kQ](https://youtu.be/e5RQtXHE4kQ)<br>7. Xử lý ngoại lệ & lỗi nhập liệu (Exceptional Flow 2): [https://youtu.be/M1k8znZ8MFU](https://youtu.be/M1k8znZ8MFU) |
| `25125051` | **Nguyễn Thái Bảo** | `ntbaoheyhey` | 141 | **15%** | M2, M8 & M11: Đồ thị OSMnx Bình Thạnh, Time-Dependent $A^*$ ($k \le 2$), 9 mốc giờ khởi hành, Hub khô $V_{\text{hub}}$, triển khai FastAPI Web (`run_web.py`). | 1. Video demo 1 (M7/M8/M11): [https://youtu.be/nODedDDa19g](https://youtu.be/nODedDDa19g)<br>2. Video demo 2 (M7/M8/M11): [https://youtu.be/Fhjlakik-wQ](https://youtu.be/Fhjlakik-wQ)<br>3. Video demo 3 (M7/M8/M11): [https://youtu.be/xBWFmpjKNCI](https://youtu.be/xBWFmpjKNCI) |
| `25125041` | **Phạm Tiến Dũng** | `dogsidtp` | 78 | **14%** | M5 & M7: Dự báo triều cường `UTide` (30 ngày), mô hình ngập Triều + Mưa trên DEM, tốc độ dâng nước $dH/dt$, `safety_buffer.py`, đặc tả KPIs. | 1. M5.1 (Thủy triều UTide + DEM): [https://youtu.be/MRpkG_S9Aw0](https://youtu.be/MRpkG_S9Aw0)<br>2. M5.2 (Mưa + Triều & $C_{\text{drain}}$): [https://youtu.be/ykbKxDM1mvQ](https://youtu.be/ykbKxDM1mvQ)<br>3. M5.3 (Live Flood Map 5 km): [https://youtu.be/vVVi-fifUxQ](https://youtu.be/vVVi-fifUxQ) |
| `25125090` | **Đặng Thanh Toàn** | `Risa4224` | 52 | **14%** | M10: Kịch bản benchmark (`S1–S3`, `V1–V3`, `I1–I4`), benchmark thực nghiệm $A^*$ + Heuristic vs. Dijkstra, đối chiếu 60 chuyến Google Maps, phân tích giới hạn & Section 9. | 1. Video demo 1 (M7/M10): [https://youtu.be/U4HOBC0ZID0](https://youtu.be/U4HOBC0ZID0)<br>2. Video demo 2: [https://www.youtube.com/watch?v=YNBCpENX8Lk](https://www.youtube.com/watch?v=YNBCpENX8Lk) |
| `25125091` | **Trần Đức Toàn** | `Toan-Tran-lab` | 28 | **14%** | M3 & M12: Tách thời gian chạy/chờ đèn đỏ Webster, cảnh báo tiếp cận 3 cấp (`INFO/WARNING/CRITICAL`), Point of No Return & tương thích TTS/Flash/Beep Android/iOS, tổng hợp phân công. | 1. Phân tách ETA & Độ trễ đèn tín hiệu (M3): [https://youtu.be/6uSDSPIl18Y](https://youtu.be/6uSDSPIl18Y)<br>2. Cảnh báo tiếp cận ngập, Point of No Return & Dự phòng iOS (M12): [https://youtu.be/E0nJgNHdkUQ](https://youtu.be/E0nJgNHdkUQ) |
| `25125070` | **Lê Quang Nguyên Phúc** | `LeQuangNguyenPhuc` | 26 | **14%** | M1 & M6: Bộ đọc yêu cầu & tin ngập tiếng Việt LLM + Regex offline fallback, Guardrails chống tin nhiễu/prompt injection, RSS Ingestor & `DeltaOverlay`. | 1. Video demo 1 (M1): [https://www.youtube.com/watch?v=uvJGv45FJiw](https://www.youtube.com/watch?v=uvJGv45FJiw)<br>2. Video demo 2 (M1): [https://www.youtube.com/watch?v=MeMAQ8lpfa0](https://www.youtube.com/watch?v=MeMAQ8lpfa0)<br>3. Video demo 3 (M1): [https://www.youtube.com/watch?v=bLcXTkKLUM4](https://www.youtube.com/watch?v=bLcXTkKLUM4) |
| `25125010` | **Phạm Trung Duy** | `myNameIsDy` | 36 | **14%** | M4 & M6: Bộ dữ liệu 138+ dòng xe ($H_{\text{safe}}$), bộ lọc đồng thuận đám đông `Noisy-OR` (50 m / 300 s, $\ge 80\%$), xử lý TTL & `DEGRADED_DATA`, cập nhật UI an toàn, xuất Full Git Log. | 1. M4 (Báo ngập cộng đồng): [https://youtu.be/bgB8QZYyGhE](https://youtu.be/bgB8QZYyGhE)<br>2. M6 (Bảng ngập động Overlay): [https://youtu.be/0awifaZwBsU](https://youtu.be/0awifaZwBsU) |
| | **Tổng cộng (7 thành viên)** | | **527** *(+5 `Claude` = 532)* | **100%** | **Hoàn thiện đủ 12 module SmartRoute + Benchmark + Hồ sơ Lab 10** | **7/7 video thuyết minh giọng Việt thật** |

---

## Phần B — Full Git Commit Log Chi Tiết Theo Thành Viên (`main`)

## 1. Đỗ Viết Hoàng Long (`25125024` — `Dvhlong55`, 166 commits)

```text
083a473 | 2026-12-12T15:25:14+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): add Nguyen Phuc demo links (7/7 complete)
71ec4d4 | 2026-12-12T15:14:50+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): add second demo video link for Dang Thanh Toan (25125090)
986f566 | 2026-12-12T15:06:34+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): update Week11 task statuses to Done
04e64b9 | 2026-12-12T15:04:35+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): update Long's actual End-User GUI demo scope
109cebb | 2026-12-12T15:03:22+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): align Long's AI usage detail entries strictly with summary
17e3faf | 2026-12-12T15:02:47+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): narrow Long's AI usage scope strictly to UI, tests, sync, and docx/pptx
8edbb7a | 2026-12-12T15:01:01+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): clean purpose header in Long's AI usage log
08980f8 | 2026-12-12T14:55:08+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): add Nguyen Thai Bao (25125051) 3 YouTube demo links
499b7bc | 2026-12-12T14:54:17+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): remove Claude references from Hoang Long's AI usage log
f5af08f | 2026-12-12T14:51:35+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): refine Long's AI usage log to project-initiation wording
24fa9af | 2026-12-12T14:46:56+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): add 2 exceptional flow demo links for Hoang Long (25125024)
35652b1 | 2026-12-12T14:33:31+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): add Long's AI log, 5 demo links, and sync Week11 allocation
2155f53 | 2026-12-11T21:10:21+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(report): include Long's web UI, project oversight, and discussion framing
5603b0a | 2026-12-11T21:07:56+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(report): align Section 5.4 contributions with actual git history
7f0b830 | 2026-12-11T21:03:41+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Sync report and slides with codebase and replace em-dashes in report
02ebd16 | 2026-12-11T20:48:04+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(report): sync benchmark R1-R4/D12 scope and move document into docs/presentation/Perfect
2fa35ae | 2026-12-11T20:44:12+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(report): update Hoang Long contributions (decisions, subgroup debates, decomposition, D5/D13) and sync Sec 5.4
3fe6dd6 | 2026-12-11T20:26:07+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(report): sync document and algorithm_decisions with final 94-slide deck and D5/D13 code
0b53052 | 2026-12-11T13:14:10+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(presentation): polish 94-slide ClaimFinal deck, human-language 4-pillar linkage, and rebuild main.pdf
b540f89 | 2026-12-11T09:49:09+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge branch 'fix/long-claimfinal'
720ac5d | 2026-12-11T09:49:08+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge remote-tracking branch 'origin/fix/thanh-toan-claimfinal'
82eb188 | 2026-12-11T09:49:08+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge remote-tracking branch 'origin/fix/phuc-claimfinal'
3b702bc | 2026-12-11T09:49:07+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge remote-tracking branch 'origin/fix/bao-claimfinal'
bf4597d | 2026-12-11T09:48:53+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(core,slides): implement D5 credit-score trust and D13 static 4cm LUT
770e4bd | 2026-12-08T09:56:48+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week11): update claimfinal core coding scope and add lab10 demo submission task
5872c3e | 2026-12-08T09:19:27+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(task): add Week11 ClaimFinal slide & code revision assignment
93084b8 | 2026-12-08T09:08:22+07:00 | Dvhlong55 <dvhlong55@gmail.com> | merge: integrate origin/main (4ac6b9f) into docs/ reorganization
7e860b6 | 2026-12-08T09:07:56+07:00 | Dvhlong55 <dvhlong55@gmail.com> | chore(repo): organize presentation, report, and task under docs/ without modifying contents
b38ad84 | 2026-12-03T16:17:19+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(presentation): remove stale D6/D7 draft and drop duplicate Section 8
8625023 | 2026-12-03T15:06:12+07:00 | Dvhlong55 <dvhlong55@gmail.com> | merge: integrate teammate UI screenshots & D4/D6/D7/D10/D13-D21 with concise Sec 3 and Sec 8 Worked Examples
4acf692 | 2026-12-03T15:01:22+07:00 | Dvhlong55 <dvhlong55@gmail.com> | refactor(presentation): concise Pattern->Cut in Sec 3, format D4, move worked examples after Sec 7
c99be5d | 2026-12-03T12:36:03+07:00 | Dvhlong55 <dvhlong55@gmail.com> | refactor(presentation): align Problem Def/Formal Spec, move D1-D8 before Decomp, renumber D1-D21, drop Sec 10
7e86f55 | 2026-12-03T11:50:44+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(presentation): add sample_decision template, skill_decision.md, and balanced task split
fa8216b | 2026-12-03T10:15:05+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(presentation): add screenshot_task.md assigning UI screenshots and visual aids
09d2c19 | 2026-12-03T10:11:12+07:00 | Dvhlong55 <dvhlong55@gmail.com> | polish(presentation): drop redundant alert-tiers table slide, keep PoNR worked example
522e1ef | 2026-12-03T10:07:58+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(presentation): clean layout and remove 49pt overflow on slides 77-78
ff21d76 | 2026-12-03T10:05:47+07:00 | Dvhlong55 <dvhlong55@gmail.com> | polish(presentation): align 0.01m drag threshold, fill Section 8, unify alpha, clarify decomposition
af4bcf6 | 2026-12-03T00:29:19+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Add symbol & variable footnotes to all remaining Decisions (1/2) & 4-Pillar Linkage
5d86d0c | 2026-12-03T00:26:21+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Fix overflow & clipping on pages 33-34 (04a split box-free & 04b box-free layout)
a265070 | 2026-12-03T00:23:59+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Add plain-English variable & symbol footnotes across Decisions 3-21
9888bb5 | 2026-12-03T00:13:33+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Remove redundant/estimated comparison tables from Decisions & tag Decision IDs in Section 9 Evaluation
34839f4 | 2026-12-03T00:06:23+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Condense 05a into 1 clean box-free Worked Examples slide (138 vehicle models & Noisy-OR)
8589b42 | 2026-12-03T00:00:35+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Remove 4 empty placeholder slides from 05b, 06, 08
3f8cb00 | 2026-12-02T23:57:16+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Split Decision 9 Abstraction into clean 2-column variable list (3/4 & 4/4)
d7615b1 | 2026-12-02T23:54:14+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Document all variables and units in Decision 9 (3/3) footnote
9a1d022 | 2026-12-02T23:51:28+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Polish Decision 9 (Live Flood Table) to match Decision 1-2 plain-English standard
d129991 | 2026-12-02T23:43:03+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Add Decision 1-2 style rules and per-member Decision ownership to SLIDE_REVISION_PLAN.md
0279a0c | 2026-12-02T23:39:05+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Trim duplicate theory slides in 04a/04b/07b, keep concrete worked examples
ade6245 | 2026-12-02T23:16:43+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Add detailed Formal Spec Inputs/Outputs tables (types & units) to 02_
4f826dc | 2026-12-02T23:13:18+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Reorganize sections/ 01-11 to match Modules 1-12, integrate Duc Toan 04b/07b & update SLIDE_REVISION_PLAN
74f53a0 | 2026-12-02T23:08:11+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Sync split Decisions (88 slides) & updated SLIDE_REVISION_PLAN without overwriting teammates
f74f0e4 | 2026-12-02T22:28:54+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Update presentation/Perfect: 5-type Decomposition, module-aligned Decisions 1-21, evaluation charts & SLIDE_REVISION_PLAN
064f539 | 2026-12-02T19:52:26+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(slides): separate English algorithmic decisions into decisions/ folder to prevent merge conflicts
617d3e0 | 2026-12-02T19:21:16+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(slides): initialize modular presentation/Perfect for Final Re-Defense
1b4e5cc | 2026-12-01T10:42:38+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week9): rebuild PDFs from Report_Beamer tex sources
1d711c1 | 2026-12-01T09:24:57+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week9): push Report_Beamer (document, beamer, algorithm_decisions)
cb12301 | 2026-12-01T09:24:57+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week9): push Report_Beamer (document, beamer, algorithm_decisions)
07cb137 | 2026-11-30T08:47:21+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week10): add urgent 1-2h priority checklist at top of assignment
a421568 | 2026-11-30T08:47:21+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week10): add urgent 1-2h priority checklist at top of assignment
8725bf6 | 2026-11-30T08:44:10+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week10): assign Render web deployment to Thai Bao
6904003 | 2026-11-30T08:44:10+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(deploy): add PWA Add-to-Home-Screen support and Render 0.0.0.0/PORT config
9baf189 | 2026-11-30T08:44:10+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week10): assign Render web deployment to Thai Bao
546a1b8 | 2026-11-30T08:42:28+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week10): add LaTeX report template, guides, Beamer slides, and latest slide reference
c460c81 | 2026-11-30T08:42:28+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week10): add LaTeX report template, guides, Beamer slides, and latest slide reference
669839b | 2026-11-30T07:56:00+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week10): create Week10_Final report templates and slide/pipeline assignment
36eeaa0 | 2026-11-30T07:56:00+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week10): create Week10_Final report templates and slide/pipeline assignment
c6f3062 | 2026-11-29T11:27:26+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(ui): implement right floating action rail (Voice, AI, Info Hub) and unified 3-tab Information Hub modal
338d822 | 2026-11-29T10:55:03+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(ui,slides): standardize iOS vector icons, PTT voice FAB, decoupled Demo Lab, auto-collapse panel, and streamline Week 9 slides
1bb092c | 2026-11-28T15:31:28+07:00 | Dvhlong55 <dvhlong55@gmail.com> | chore(week9): remove algorithm_decisions from main
e58cd85 | 2026-11-28T15:31:24+07:00 | Dvhlong55 <dvhlong55@gmail.com> | chore(week9): remove algorithm_decisions from repository
6e0b454 | 2026-11-28T15:26:47+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week9): add user evaluation Google Form link and updated algorithm decisions
c01629f | 2026-11-28T15:26:47+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week9): add user evaluation Google Form link and updated algorithm decisions
a4fddb3 | 2026-11-28T08:38:11+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(week9): implement AI NL assistant, departure advisor, RSS scanner and standardize Week 9 slides
bb7d5d1 | 2026-11-26T19:13:15+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week9): add Week 9 task assignment, claim/experience/upgrade plan, and Google Maps ground truth repo
2ea3f96 | 2026-11-26T19:13:15+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week9): add Week 9 task assignment, claim/experience/upgrade plan, and Google Maps ground truth repo
d9f093f | 2026-11-21T22:38:32+07:00 | Dvhlong55 <dvhlong55@gmail.com> | chore(week8): include full src/ code and GitHub repo link in Group06.zip
8e14a89 | 2026-11-21T22:05:39+07:00 | Dvhlong55 <dvhlong55@gmail.com> | merge(demo_fix): integrate full-graph-routing with inline pin icons and minimalist UI
29a7a82 | 2026-11-21T21:23:22+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week8): translate Post-Presentation dossier and Group06.zip into English
a86ed2f | 2026-11-21T19:47:40+07:00 | Dvhlong55 <dvhlong55@gmail.com> | chore(report): save Post-Presentation deliverables and Group06.zip under report/Week8_MVP
f8b4313 | 2026-11-21T19:47:05+07:00 | Dvhlong55 <dvhlong55@gmail.com> | style(ui): simplify add vehicle button to plus icon
961f4f5 | 2026-11-21T19:46:02+07:00 | Dvhlong55 <dvhlong55@gmail.com> | chore(week8): repackage Group06.zip with updated UI
b0193a7 | 2026-11-21T19:45:40+07:00 | Dvhlong55 <dvhlong55@gmail.com> | style(ui): simplify departure bar to clock icon button + date + time inputs
849f469 | 2026-11-21T19:44:31+07:00 | Dvhlong55 <dvhlong55@gmail.com> | style(ui): make origin/dest inputs directly searchable like Google Maps and streamline flood list modal
d617a09 | 2026-11-21T19:36:07+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(hydrology,ui): add date+time Phuan/FABDEM flood model, flood overview modal, 75 street segments search, and TTS proximity alerts per Post-MVP feedback
51d248c | 2026-11-21T15:24:07+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(routing,ui): normalize graphml LF checksum on Windows and fallback to client A* on ROUTING_UNAVAILABLE
5d67d95 | 2026-11-21T15:02:39+07:00 | Dvhlong55 <dvhlong55@gmail.com> | style(ui): simplify custom vehicle bar labels to 'Thêm xe mới' and 'Tên xe' on a single row
b8f5a2b | 2026-11-21T14:59:55+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(ui): add custom vehicle name and clearance (cm) input bar and self-learning outbox
a0f36aa | 2026-11-21T14:48:03+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(routing,ui): include full 6-decimal LINESTRING curved geometry and main-road snapping for A* paths
27bdf63 | 2026-11-21T14:40:43+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge branch 'origin/demo' (c6851ff verified flood routing) into demo_fix
54dcd24 | 2026-11-21T14:35:23+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(routing,ui): embed full 9654-node 21928-edge Binh Thanh graph and real-time JS A* rerouting on demo_fix
cba56fb | 2026-11-21T14:27:08+07:00 | Dvhlong55 <dvhlong55@gmail.com> | style(ui): make bottom bar ultra-compact 1-row pill aligned beside mic FAB on mobile
b2c2ab3 | 2026-11-21T14:21:34+07:00 | Dvhlong55 <dvhlong55@gmail.com> | style(ui): make bottom navigation card compact for desktop and mobile
7ca5e82 | 2026-11-21T14:16:11+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(ui): clear stale callout markers, turn passable SUV routes blue (isBlocked), allow click-to-remove dynamic hazard pins
95e6de2 | 2026-11-21T14:11:41+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(routing,ui): re-evaluate routes dynamically against reported hazards and flag impassable paths in red
0449fc8 | 2026-11-21T14:01:15+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(gps,nlp): pin current userGPS location when reporting 'chỗ tôi / ở đây / vị trí hiện tại'
1d2631c | 2026-11-21T13:55:40+07:00 | Dvhlong55 <dvhlong55@gmail.com> | style(ui): remove redundant collapse chevron button on bottom card
1aaa14a | 2026-11-18T23:11:31+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week8): merge Phuc and Bao report details into SECTION_2, SECTION_3, SECTION_5 and clean up member_notes
7170714 | 2026-11-18T23:07:43+07:00 | Dvhlong55 <dvhlong55@gmail.com> | chore(week8): unify presentation/Week8 and Group06.zip to clean SECTION_1..5 structure
c2b1a72 | 2026-11-18T23:03:25+07:00 | Dvhlong55 <dvhlong55@gmail.com> | chore: remove duplicate index.html, keep smartroute_demo.html only
e7d98ee | 2026-11-18T23:01:35+07:00 | Dvhlong55 <dvhlong55@gmail.com> | chore: remove obsolete smartroute_ui.html and MVP_Demo_Schedule_Group06.ics
73cedb1 | 2026-11-18T22:55:12+07:00 | Dvhlong55 <dvhlong55@gmail.com> | chore: clean up obsolete task_week8.md, old slide pdf, and temporary test artifacts
6928d21 | 2026-11-18T22:50:20+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week8): integrate SC1-SC3 benchmark into Section 5 and exclude old slide from Group06.zip
8ae58d7 | 2026-11-18T22:13:15+07:00 | Dvhlong55 <dvhlong55@gmail.com> | chore(week8): repackage Group06.zip with all latest teammate reports and W8 benchmark summary
473af77 | 2026-11-18T22:12:41+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge branch 'origin/feat/benchmark-eval-w8' into demo
e75c759 | 2026-11-18T22:12:28+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge remote-tracking branch 'origin/feat/osm-routing-week8' into demo
7e45b12 | 2026-11-18T22:12:28+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge remote-tracking branch 'origin/feat/llm-hazard-parser' into demo
f264cf2 | 2026-11-18T22:12:28+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge remote-tracking branch 'origin/feat/flood-predictor' into demo
1dea7c4 | 2026-11-18T21:58:03+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week8): add SmartRoute_Presentation_Week08.pdf (main(1)) and document alpha/phase-transition/V3 upgrades
df509dd | 2026-11-18T21:50:34+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(ui): switch quick-voice mic FAB from 3s hold to double-click
576b038 | 2026-11-18T21:26:38+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix: reject spam reports, fix D2->200cm offline parsing, make Section 5 reflect real test runs
8acd21e | 2026-11-18T20:52:55+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(ui): Apple Maps navigation puck, remove redundant vehicle bar, 3s hold-to-record mic FAB
027c6ff | 2026-11-18T20:47:25+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(nlp): parse 30m, 30cm, and raw numbers correctly to 30cm flood depth
27d503a | 2026-11-18T20:39:24+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(ui,server): resolve street detection dynamically from voice text instead of hardcoded Gia Tri
1eb5ef9 | 2026-11-18T20:25:41+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(week8): finalize MVP pre-presentation dossier and end-to-end integration pipeline
48e44b1 | 2026-11-18T20:17:09+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge branch 'origin/feat/osm-routing-week8' into demo
ab89cdc | 2026-11-18T20:16:58+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge branch 'origin/feat/flood-predictor' into demo
93b7ded | 2026-11-18T20:16:37+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge branch 'origin/feat/traffic-alert-system' into demo
9d8673a | 2026-11-18T20:16:24+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge branch 'origin/feat/llm-hazard-parser' into demo
32701b8 | 2026-11-18T20:15:07+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge branch 'feat/streamlit-demo' into demo
c9aa4dc | 2026-11-17T08:26:08+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(task): keep task_week7.md in task folder, remove pdf
6d544ff | 2026-11-17T08:15:45+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(task): add task_week7.pdf and task_week7.md sprint assignments
f5c6823 | 2026-11-17T08:14:07+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(presentation): save week 7 slide improvements
73f85a1 | 2026-11-14T13:46:52+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(ui): position Apple Maps callout badges snugly touching the road line
fe97c15 | 2026-11-14T13:43:51+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(ui): implement Apple Maps floating route callout speech bubbles and ultra-clean bottom card
b12adc8 | 2026-11-14T13:37:57+07:00 | Dvhlong55 <dvhlong55@gmail.com> | refactor(ui): remove redundant statusTag and routeAlert paragraph from bottom card
8d99aeb | 2026-11-14T13:34:55+07:00 | Dvhlong55 <dvhlong55@gmail.com> | refactor(ui): streamline navigation to single 'Bắt đầu' button and clean up hazard reporting modal
7f0e551 | 2026-11-14T08:58:37+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(ui): add voice recording mic, quick chips, GPS auto-detect and haptic vibration alert
0562ca6 | 2026-11-12T10:48:52+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(presentation): restore rigorous well-defined problem formulation on Slide 1
0cde402 | 2026-11-12T10:39:55+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(presentation): unify 11-slide deck with structured CT pillars, pattern recognition and version benchmarks
116f81c | 2026-11-11T12:47:42+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs(presentation): add Week 7 Beamer slide deck, Monte Carlo simulation, and group defense guide
c5405e9 | 2026-11-07T14:28:51+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(routing): regenerate entire matrix via standard OSRM engine, eliminating all manual coordinate patches and sorting artifacts
5ef81ac | 2026-11-07T14:19:35+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(routing): snap flooded D5-FTU2 route strictly to real OSM streets, eliminate building cut-throughs
1274382 | 2026-11-07T14:06:45+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(routing): restore high-density continuous road coordinates for all 25 pairs
ca49922 | 2026-11-07T13:14:59+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(routing): use exact road centerline coordinates for arterial avenues without any building cuts
b19a369 | 2026-11-07T13:11:15+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(routing): remove all U-turns and back-alley loops with clean direct arterial avenues
9469c45 | 2026-11-07T13:06:13+07:00 | Dvhlong55 <dvhlong55@gmail.com> | style(ui): clean emojis/icons, make dangerous route auto-red and secondary route soft sky-blue
9dd3bc4 | 2026-11-07T12:56:16+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(ui): add Google Maps style multi-route selection with interactive tabs and gray alternative polylines
bf399ff | 2026-11-07T12:51:45+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(routing): strictly bypass Ung Van Khiem flood zone via Dien Bien Phu with 0% circle overlap
8fe1afa | 2026-11-07T11:43:45+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix(routing): replace straight lines with 200 real-street OpenStreetMap routes for all 25 landmark pairs
cd9aeb8 | 2026-11-07T11:34:24+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(ui): eliminate artificial tide scenario dropdown, add scrollable time picker and dynamic forecast
7ad759f | 2026-11-07T11:22:47+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(ui): replace static scenario dropdown with interactive departure time selector and dynamic tide condition badge
24eed4a | 2026-11-07T11:04:49+07:00 | Dvhlong55 <dvhlong55@gmail.com> | refactor(ui): streamline settings modal with friendly consumer wording and remove technical jargon
b17ae7a | 2026-11-07T10:55:54+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(ui): integrate full 138-vehicle catalog from Duy with search and clearance profiler into navigation profile modal
e00c8f9 | 2026-11-07T10:41:43+07:00 | Dvhlong55 <dvhlong55@gmail.com> | refactor(ui): streamline vehicle selector and remove redundant notices from profile modal
4a68b6a | 2026-11-07T10:28:55+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge S1 tide benchmark and evaluation tests from Dang Thanh Toan
bb15dce | 2026-11-06T20:32:56+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(demo): integrate live routing server, interactive OSM web UI, and streamlit app
c7a905c | 2026-11-06T18:49:45+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge latest OSM routing quality gate updates from Nguyen Thai Bao
7764b85 | 2026-11-06T18:49:38+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge latest traffic alert updates from Tran Duc Toan
cf73cab | 2026-11-06T18:49:32+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat(hazard-parser): restore hazard parser modules for full pipeline integration
0304dbc | 2026-11-06T12:38:28+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge origin/feat/flood-predictor into feat/streamlit-demo
283b4e3 | 2026-11-05T14:13:48+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge origin/feat/llm-hazard-parser into feat/streamlit-demo
3f03f83 | 2026-11-05T14:13:20+07:00 | Dvhlong55 <dvhlong55@gmail.com> | Merge remote-tracking branch 'origin/feat/traffic-alert-system' into feat/streamlit-demo
878a5c6 | 2026-11-03T09:13:58+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs: add sprint task assignment for code and demo week
813d9dc | 2026-10-19T23:51:36+07:00 | Dvhlong55 <dvhlong55@gmail.com> | fix: correct member name, anchor tables with [H], and refine depth model and metrics
ba7aa53 | 2026-10-19T23:43:24+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs: unify system architecture, vehicle clearance tiers, and cost equations across all sections
f99ff91 | 2026-10-19T23:36:35+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs: clean internal notes and formalize module references
ac8e094 | 2026-10-19T23:33:02+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs: restructure CT formulation as Section 3 to match group outline
a2e6491 | 2026-10-19T23:23:07+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs: complete 4 CT pillars, reconcile routing models, and update report PDF
5a7b6b6 | 2026-10-19T23:10:50+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs: integrate complete input output metrics and computational thinking formulation
497543d | 2026-10-19T23:05:05+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs: integrate multi-source telemetry ingestion and dynamic override section
4bcad41 | 2026-10-19T22:57:59+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs: integrate traffic signal delay modeling section into planning solution
8dd490d | 2026-10-19T22:48:37+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs: initialize W4 project report template and integrate routing engine section
fdcb8f7 | 2026-10-16T13:14:29+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs: update project title, team contract, and member roster
f129108 | 2026-10-16T00:23:34+07:00 | Dvhlong55 <dvhlong55@gmail.com> | docs: standardize README and complete team contract
23826b5 | 2026-10-15T23:50:31+07:00 | Dvhlong55 <dvhlong55@gmail.com> | feat: initialize project structure and folders according to course layout
6ad5991 | 2026-10-15T23:42:22+07:00 | Hoang Long Do <hoanglong251027@gmail.com> | Initial commit
```

## 2. Nguyễn Thái Bảo (`25125051` — `ntbaoheyhey`, 141 commits)

```text
35e08aa | 2026-12-12T11:59:28+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(week11): add AI usage log for Nguyen Thai Bao (25125051)
7feba99 | 2026-12-10T10:38:41+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(slides): align Bao’s ClaimFinal frames with the team deck
a85446c | 2026-12-10T10:07:41+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(slides): unify the road filter and explain congestion after D4
20600dc | 2026-12-03T18:17:09+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(presentation): remove the D13 flood-depth calculation slide
79cc27f | 2026-12-03T18:11:57+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(presentation): rebuild the group PDF with the latest D20A and D21 slides
3cdfd39 | 2026-12-03T17:13:59+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(presentation): revise Section 6 and fix slide wrapping
3db2693 | 2026-12-03T13:27:15+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(presentation): complete routing mode, departure and hub examples
9321e0d | 2026-12-03T13:00:31+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(presentation): add Sample I/O screenshots and format decisions 14, 16 and 19
e00ac27 | 2026-12-01T15:28:02+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | style(tests): remove patch trailing whitespace
dcc75ce | 2026-12-01T15:25:54+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(routing): explain graph memory budgets and demo selection
561a20c | 2026-12-01T15:25:54+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(benchmarks): sample routable endpoints inside each district footprint
f8fedc8 | 2026-12-01T15:16:49+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(web): identify the failed area when graph warmup falls back
d8652d2 | 2026-12-01T15:15:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | style(routing): resolve new formatter findings
f75eb35 | 2026-12-01T15:15:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test(routing): exercise the documented offline graph rebuild
66d760b | 2026-12-01T15:15:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | perf(routing): freeze shared flood forecasts once per trajectory
04ff694 | 2026-12-01T15:15:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | perf(routing): restrict flood corridor initialization to named roads
562e86b | 2026-12-01T15:15:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | perf(routing): batch geometry projection for report lookups
765cb25 | 2026-12-01T15:15:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(deploy): select a graph within the service memory budget
67435f5 | 2026-12-01T15:15:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): serialize first loads of the active map
1d357ec | 2026-12-01T15:15:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): preserve pilot snap ordering for coincident roads
55a42b2 | 2026-12-01T15:15:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): ignore hazard IDs absent from the active map
11a9b9b | 2026-12-01T15:15:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(web): isolate flood map indexes by graph and forecast store
ca75870 | 2026-12-01T15:14:23+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(routing): document verified city graph rebuild and data terms
0eb0c94 | 2026-12-01T15:14:23+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): reject coordinate endpoints outside the city footprint
b6da252 | 2026-12-01T15:14:23+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(underpass): restore verified layer advisories for the shipped city graphs
20f305c | 2026-12-01T15:14:23+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): keep city elevation exports separate from pilot summaries
6fd0e0d | 2026-12-01T15:14:23+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): bind graph replay provenance and output to area and track
f1c6da5 | 2026-12-01T15:14:23+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): preserve boundary roads and reentering ways during PBF clipping
d5d8537 | 2026-12-01T15:14:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(ui): display the selected area and route coverage in the served demo
c3e526e | 2026-12-01T15:14:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(web): qualify unmapped roads in dev safety assessments
47905df | 2026-12-01T15:14:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(web): reject invalid hydrology and departure inputs
afc442b | 2026-12-01T15:14:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): honor offline mode after a route matrix miss
8bff5e2 | 2026-12-01T15:14:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(web): qualify precomputed routes without mapped flood data
53c5385 | 2026-12-01T15:14:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(hazards): remove unverified city edge and elevation placeholders
0267bf1 | 2026-12-01T15:14:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(signals): report unavailable named junction delays
a7930e5 | 2026-12-01T15:14:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): scope transfer recommendations to their pilot area
e630abe | 2026-12-01T15:14:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(web): report flood coverage for each route and departure
684aa3b | 2026-12-01T15:14:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): keep sparse city road geometry continuous
0632000 | 2026-12-01T15:14:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): isolate cached maps and flood zones by area
72203a8 | 2026-12-01T11:30:16+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat(routing): city-wide HCMC routing graph (urban core + Thu Duc)
dcc1a22 | 2026-12-01T09:30:00+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | Merge origin/demo_fix (Report_Beamer docs) into demo_fix
1e2bc29 | 2026-12-01T09:29:23+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(advisor): never claim 'sớm hơn 0.0 phút' when arrivals tie or the now-slot has no safe route
18f600f | 2026-12-01T09:23:37+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | Merge origin/eval/w10-final-25125090-local (Risa: W10 evidence, advisor QĐ17/I1/n_flood fixes) into demo_fix
e25638f | 2026-12-01T09:07:56+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(merge): record verified demo_fix push
477959c | 2026-12-01T09:05:02+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(merge): log Dy demo merge, invariants and test results
a595f28 | 2026-12-01T08:50:26+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(bench): regenerate W9 evidence on demo_fix routing (QĐ5/QĐ18/F-0001)
7cd37a7 | 2026-12-01T08:45:59+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | Merge remote-tracking branch 'origin/demo_fix' into demo_fix
2d9b8ec | 2026-12-01T08:44:34+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(bench): run W9 hub benchmark through plan_multimodal
216b100 | 2026-12-01T08:44:08+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(consensus): preserve independent sources through the RSS bridge
cd49c61 | 2026-12-01T08:43:12+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(consensus): make the mock-filter fallback reachable
7f743e0 | 2026-12-01T08:42:48+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | Merge origin/demo (Dy: W9 benchmarks, RSS/crowd consensus) into demo_fix
873e7f4 | 2026-12-01T08:35:23+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(ui): QĐ11 keep last flood layer and warn DEGRADED_DATA when the flood map fails or is stale
31fa20d | 2026-12-01T01:15:25+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs+bench: report corrections, inventory, T1b/T4b/T5 evidence; verified advisor slots are never DANGER
26f7cc9 | 2026-12-01T01:06:17+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix: make code match the final report (QĐ2, 5, 8, 11-18)
7454c97 | 2026-12-01T00:09:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | Merge remote-tracking branch 'origin/demo_fix' into demo_fix
09c9e92 | 2026-12-01T00:06:33+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat(routing): two-leg V_hub transfer when cut off, per final report QĐ18
5af1cc2 | 2026-12-01T00:05:34+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat(routing): alpha time-risk objective per final report QĐ5 (F-0006)
6fcb475 | 2026-12-01T00:01:43+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test(routing): give the browser probe an inert DOM after the UI merge
8a507a6 | 2026-11-30T23:56:55+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | Merge branch 'codex/railway-fastapi' into demo_fix
e9b8cad | 2026-11-30T23:56:51+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | Merge branch 'feat/flood-predictor' into demo_fix
be06a2e | 2026-11-30T23:26:03+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | build(ui): rebuild demo HTML with F-0001 >= threshold
db1c53f | 2026-11-30T23:11:12+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | Merge branch 'fix/audit-server-ui' into demo_fix (Người 2 audit fixes)
577e7b9 | 2026-11-30T23:11:12+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | Merge branch 'fix/audit-routing' into demo_fix (Người 1 audit fixes)
ea51f81 | 2026-11-30T23:04:57+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test(server): custom clearance equal to flood depth is impassable (F-0001)
ee8ce1d | 2026-11-30T23:01:41+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(routing): refresh report numbers from regenerated evidence
6e9c008 | 2026-11-30T23:01:41+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test(routing): future flood is rejected, then detoured (F-0004)
7554ba8 | 2026-11-30T22:58:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(evidence): regenerate seed-42 routing benchmark on this branch
7636320 | 2026-11-30T22:57:21+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(benchmarks): phase-aware Yen baseline; demo shows verifier reroute (F-0023, F-0004)
082f08d | 2026-11-30T22:52:35+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | chore(routing): archive superseded route scripts, dedupe evidence snapshots
70bac6c | 2026-11-30T22:51:20+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat(routing): bring departure-time comparison from feat/routing-v2 (F-0019)
05711d1 | 2026-11-30T22:51:09+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): keep the verifier reason when no detour exists; TD replay (F-0004)
8231c22 | 2026-11-30T22:48:51+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(benchmarks): flatten I1 over the engine's access-phase states (F-0023)
0167845 | 2026-11-30T22:47:35+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(scripts): declare the Week 8 proof cohort, report exclusions (F-0013)
3cd73bd | 2026-11-30T22:45:13+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): retry nearby core nodes when snapped nodes are disconnected (F-0011)
fbf4c74 | 2026-11-30T22:42:08+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(signals): name the uniform delay term, share it, validate cycle (F-0007, F-0018)
c884dbd | 2026-11-30T22:40:38+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(routing): state that α/RiskPenalty is a slide experiment (F-0006)
30f3a22 | 2026-11-30T22:39:48+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): reroute when the verifier rejects a mid-trip closure (F-0004)
19592d3 | 2026-11-30T22:38:01+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test: run every test folder by default (F-0005)
009495a | 2026-11-30T22:38:01+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test(benchmark): align SC1-SC3 oracle with H >= H_safe rule (F-0001)
bc7d8e5 | 2026-11-30T22:35:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(data): refresh stale meta.json digests in elevation summary (F-0008)
95279a4 | 2026-11-30T22:35:22+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): treat depth equal to H_safe as impassable (F-0001)
e7e2104 | 2026-11-21T21:45:47+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(demo): route between map pins with verified vehicle access and shared flood costs
bf4f162 | 2026-11-21T14:55:05+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(demo): use through routes at Chu Van An and block unsafe navigation
c6851ff | 2026-11-21T14:29:09+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): reroute around verified floods and reject impassable paths
ca79d13 | 2026-11-18T18:53:10+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(week8): add routing engine section for MVP pre-presentation report
02cd76f | 2026-11-16T23:55:59+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test(routing): finalize F1-F5 verification and handoff
be5a766 | 2026-11-16T23:52:47+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(routing): provide UI status-handling patch for Long
ea6cc90 | 2026-11-16T23:48:23+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(routing): clarify demo graph choice
d48dbaa | 2026-11-16T23:44:48+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(routing): add road-class evidence for route quality
bba58a3 | 2026-11-16T23:41:17+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): reroute fallback flood entries around D5 zone
1a3d728 | 2026-11-16T23:13:32+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test(routing): finalize week 8 verification and local handoff
ad66f25 | 2026-11-16T23:08:08+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(routing): add evidence-based demo defense questions
07fd470 | 2026-11-16T23:06:25+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(routing): describe graph architecture with verified source references
1ec514c | 2026-11-16T23:04:47+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(routing): document week 8 integration and demo limitations
163dde9 | 2026-11-16T23:03:28+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): bound live fallback and prove offline graph routing
8611c8e | 2026-11-16T22:50:59+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): validate server fallback and report routing safety honestly
482e39a | 2026-11-16T22:48:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test(routing): repair OSRM fixtures and prefer checkout integration bridges
92fa333 | 2026-11-16T22:44:02+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): complete OSRM fallback matrix for HUTECH destination
a829945 | 2026-11-16T22:43:48+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat(routing): add demo-safe A* -> OSRM fallback chain
0cc9ec8 | 2026-11-06T16:07:03+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(gate): allow-list FABDEM increment paths in historical scope audit
dcabf06 | 2026-11-03T15:54:11+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | chore: normalize vendored FABDEM text formatting
08338a9 | 2026-11-03T15:53:08+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat(routing): derive edge terrain elevations from FABDEM
3f9ea12 | 2026-11-02T14:50:19+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs(routing): record round3 delivery and missing demo fallback
f09036e | 2026-11-02T14:45:42+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix(routing): refresh Thanh Da roads with retained OSM evidence
31035f1 | 2026-11-02T01:33:18+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: record verified routing push and missing demo fallback
a274328 | 2026-11-02T01:16:01+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: record final strict routing grade and remaining gaps
304e71a | 2026-11-02T00:40:17+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test: explain KPI shortfalls and validate independent graph-access evidence
5b8daf5 | 2026-11-02T00:27:24+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test: freeze independent building origins before access evaluation
d320686 | 2026-11-01T23:34:15+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: record strict round-one grade and remaining evaluation defects
ed8d6d6 | 2026-11-01T23:29:32+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: prepare Vietnamese defense and reproducible offline routing demos
ce2aced | 2026-11-01T23:03:14+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: compact routing PR body and clarify measured algorithm trade-offs
e791ea0 | 2026-11-01T22:59:27+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: rewrite lecturer report and slides from current measured evidence
21d3254 | 2026-11-01T22:49:56+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: ground graph patterns and module decomposition in measured evidence
d26e4e3 | 2026-11-01T22:46:13+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix: preserve motorcar restrictions when rebuilding cached OSM responses
1d55b36 | 2026-11-01T22:41:49+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat: add conservative FIFO arrival-time routing with temporal safety evidence
64e1f98 | 2026-11-01T22:32:13+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | perf: include dynamic NetworkX weight rebuilding in changing-overlay comparison
4aa599b | 2026-11-01T22:27:36+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test: quantify graph snapping and routing trade-offs with declared proxy sample
2bddae8 | 2026-11-01T22:21:44+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test: evaluate three frozen independent truth regimes and report adverse safety error
5d0651d | 2026-11-01T22:18:28+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test: freeze independent truth regimes before generating results
34e0c40 | 2026-11-01T22:18:28+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix: make KPI claims traceable and distinguish trips from edge encounters
245615f | 2026-11-01T22:15:28+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix: validate GADM pilot boundary and clip both cached graph tracks
2c06742 | 2026-11-01T14:09:02+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: establish strict correction baseline and examiner score
505fdf7 | 2026-11-01T13:42:01+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: tidy pull request metadata formatting
e95282d | 2026-11-01T13:39:32+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: record verified push and missing demo PR fallback
0bc5a78 | 2026-11-01T13:38:25+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: prepare routing pull request and release handoff
2b63faf | 2026-11-01T13:37:32+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: rubric audit
1b939f6 | 2026-11-01T13:37:31+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test: complete closure coverage and normalize benchmark evidence
df0b29f | 2026-11-01T13:33:20+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | fix: reject malformed routing data and aggregate OSM access safely
5bafa43 | 2026-11-01T13:27:44+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | docs: routing report, defense Q&A, AI declaration
d06d7f3 | 2026-11-01T13:22:07+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | perf: benchmark harness and iteration evidence
ac48ad1 | 2026-11-01T13:12:20+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test: golden regression, perf and safety sweep
438cf45 | 2026-11-01T13:04:50+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat: plan_route facade, CLI and integration docs
5c8784e | 2026-11-01T13:02:34+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat: route verifier, alternatives and statuses
76336ad | 2026-11-01T13:01:09+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat: osmnx graph builder and cache for Binh Thanh
af9a132 | 2026-11-01T12:55:54+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat: V1/V2/V3 cost models and teammate adapters
03eed1b | 2026-11-01T12:54:43+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat: time-dependent A*/Dijkstra with inf pruning
954d0ed | 2026-11-01T12:53:26+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | test: deterministic routing fixtures
32bce7c | 2026-11-01T12:53:13+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | feat: routing contracts, config and test stubs
f28450c | 2026-11-01T12:51:06+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | chore: routing workspace and integration notes
6bb43d8 | 2026-10-21T23:39:05+07:00 | ntbaoheyhey <108352255+ntbaoheyhey@users.noreply.github.com> | Merge pull request #2 from Dvhlong55/docs/bao-week4-presentation
dba980a | 2026-10-21T23:36:19+07:00 | Nguyen Thai Bao <108352255+ntbaoheyhey@users.noreply.github.com> | docs: add Bao's week 4 routing presentation
```

## 3. Phạm Tiến Dũng (`25125041` — `dogsidtp`, 78 commits)

```text
335e1e4 | 2026-12-12T14:49:17+07:00 | dogsidtp <ptiendung1610@gmail.com> | docs(week11): mark Pham Tien Dung M5 demo video and 4a AI log tasks Done
56680d8 | 2026-12-12T14:43:44+07:00 | dogsidtp <ptiendung1610@gmail.com> | docs(week11): complete 7/7 AI usage summary with 25125024, 25125010, and 25125070
d99034d | 2026-12-12T14:31:08+07:00 | dogsidtp <ptiendung1610@gmail.com> | Merge remote-tracking branch 'origin/main'
7dfd740 | 2026-12-12T14:28:40+07:00 | dogsidtp <ptiendung1610@gmail.com> | docs(week11): integrate AI usage logs for 25125051, 25125090, and 25125091
df83a60 | 2026-12-12T14:28:40+07:00 | dogsidtp <ptiendung1610@gmail.com> | chore(deploy): add .railwayignore to exclude non-runtime assets
2b5201b | 2026-12-12T14:11:18+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix(routing,ui): enable M5 flood overlay on /api/route and align red flood threshold with vehicle clearance
01c3627 | 2026-12-12T13:40:11+07:00 | dogsidtp <ptiendung1610@gmail.com> | Merge branch 'main' of https://github.com/Dvhlong55/CS252-Group6
53da574 | 2026-12-12T13:40:08+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix AI USAGE SUMMARY
4c8229a | 2026-12-12T11:27:40+07:00 | dogsidtp <ptiendung1610@gmail.com> | docs(week11): add Pham Tien Dung M5 demo video links and AI usage log
8c5765a | 2026-12-01T23:28:37+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(routing): allow configuring binh_thanh startup memory threshold
2dd67c4 | 2026-12-11T15:34:37+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix(routing): enforce UTF-8 encoding for routing metadata and boundary files
216a961 | 2026-12-11T15:33:47+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(weather,ui): add 7-day 3-hour Binh Thanh weather forecast with Phu An tide
4744f30 | 2026-12-08T13:53:15+07:00 | dogsidtp <ptiendung1610@gmail.com> | Clarify UTide inputs and segment flood depth in Decisions 6 and 7
6121462 | 2026-12-03T18:17:41+07:00 | dogsidtp <ptiendung1610@gmail.com> | docs(presentation): replace M2/S2/K1/O1 jargon with plain-English tidal cycles in D6
706ef42 | 2026-12-03T13:08:23+07:00 | dogsidtp <ptiendung1610@gmail.com> | Merge branch 'main' of https://github.com/Dvhlong55/CS252-Group6
a4ff188 | 2026-12-03T13:07:18+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix slides
5b98f9c | 2026-12-03T13:02:24+07:00 | dogsidtp <ptiendung1610@gmail.com> | docs(presentation): reformat D6/D7/D13, add Binh Thanh DEM flood map & worked example, and audit Section 8 KPIs
dcb21f5 | 2026-12-01T19:42:24+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(ui,flood): add Vinhomes Central Park tide override and streamline iOS UI
388bd4e | 2026-12-01T22:11:40+07:00 | dogsidtp <ptiendung1610@gmail.com> | Merge feat/citywide-routing into main
26898e8 | 2026-12-01T17:24:37+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix(ui): fall back when the demo basemap tiles stall
f9ed030 | 2026-12-01T17:09:32+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix(ui): label the current Dev routing graph accurately
68d13a8 | 2026-12-01T17:09:32+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix(data): preserve elevation manifest checksums on checkout
fff3140 | 2026-12-01T16:58:46+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix(benchmarks): measure peak routing memory on Windows
805656a | 2026-12-01T16:58:46+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix(routing): detect Windows physical memory before graph load
09d3a2a | 2026-12-01T03:06:38+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(ui): GPS flood-map UX, move login into settings, clean up status bars
91cc956 | 2026-11-30T21:20:13+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix(weather): load forecasts on first visit and bound live refresh latency
56b65c5 | 2026-11-30T20:33:39+07:00 | dogsidtp <ptiendung1610@gmail.com> | deploy: serve SmartRoute with FastAPI on Railway
360a7e2 | 2026-11-30T20:03:14+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(auth): add full SQLite account login, saved places, and preference sync on both servers
c23e54f | 2026-11-30T18:55:37+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(ui): add account login/register modal and origin-destination swap button
83ffc0d | 2026-11-30T18:55:11+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(hcmc): add hcmc_m2 config, citywide web integration, tests, and 300k benchmark
89f0e2c | 2026-11-30T18:54:45+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(flood_predictor): add multi-point rain grid, vectorized IDW/B1, and CitywideFloodForecaster
dd93ea5 | 2026-11-30T18:54:15+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(flood_predictor): add multi-station tide calibration and HCMC tide network
2d41e26 | 2026-11-30T18:53:29+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(flood_predictor): add citywide area config, zoning limits, and subregion overrides
eb87ba3 | 2026-11-30T17:59:28+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(web): adopt integrated demo UI and merge all server.py endpoints into FastAPI
9daad2e | 2026-11-30T17:06:36+07:00 | dogsidtp <ptiendung1610@gmail.com> | Merge remote-tracking branch 'origin/demo_fix' into feat/flood-predictor
e1e5e5f | 2026-11-30T17:04:59+07:00 | dogsidtp <ptiendung1610@gmail.com> | perf(flood_predictor): precompile drainage params and fast-path B1 dry steps
71f189d | 2026-11-30T11:25:56+07:00 | dogsidtp <ptiendung1610@gmail.com> | Apply calibrated B1 ponding across Binh Thanh flood forecasts and routing
4bbdfeb | 2026-11-30T11:11:01+07:00 | dogsidtp <ptiendung1610@gmail.com> | Bundle the calibrated Phu An model and surface M5 map errors
d4c4401 | 2026-11-29T15:33:22+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(dev): return PONR coordinates and escape branches from safety-buffer API and render overlays on Dev map
77b6568 | 2026-11-29T15:29:41+07:00 | dogsidtp <ptiendung1610@gmail.com> | test(web): add integration tests for SQLite DB, User/Dev isolation, ingestion, and UI routes
29be993 | 2026-11-29T15:29:11+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix(legacy): harden legacy server static serving and fix demo UI vehicle selection
625b644 | 2026-11-29T15:28:48+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(ui): add modular User/Dev web frontend, PWA support, OSM tiles, and UX fixes
feee55e | 2026-11-29T15:28:21+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(web): add FastAPI backend with strict User/Dev mode isolation, auth, and rate limiting
8c0aaa0 | 2026-11-29T15:27:53+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(ingestion): add Vietnamese RSS flood crawler and background weather/RSS scheduler
4d013d8 | 2026-11-29T15:27:27+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(db,consensus): add SQLite WAL relational schema, repositories, and distinct-reporter quorum
8fbdf87 | 2026-11-29T14:00:00+07:00 | dogsidtp <ptiendung1610@gmail.com> | test(flood): add unit tests covering accuracy, B1 hydrology, caching, elevation, and safety buffer upgrades
a97d3e5 | 2026-11-29T14:00:00+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(flood,server): add water-drag & 2-hop escape checks in Safety Buffer and sync server APIs
3f3da78 | 2026-11-29T14:00:00+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(flood): wire B1 stateful mode, uncertainty, residual anchor, and vectorized overlay in FutureFloodForecaster
870b2c7 | 2026-11-29T14:00:00+07:00 | dogsidtp <ptiendung1610@gmail.com> | perf(flood): optimize startup caching, compact zoning index, O(1) snapshots, and lazy routing import
bbbd7b6 | 2026-11-29T13:59:44+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(flood): add smooth rain bias, smooth C_drain, B1 ponding state, and depth uncertainty
a2c8ed7 | 2026-11-29T13:59:44+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(flood): upgrade estuarine harmonic tide, fast FUV evaluation, and residual assimilation
8cb6aac | 2026-11-29T13:59:44+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(elevation): mask FABDEM 0m water pixels and compute TPI runoff ratios
1aa920c | 2026-11-29T01:44:24+07:00 | dogsidtp <ptiendung1610@gmail.com> | test(flood): verify freeboard-aware C_drain parity, safety buffer, and dynamic forecast location
609e228 | 2026-11-29T01:44:24+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix(flood): configure C_drain freeboard thresholds and center Binh Thanh forecast location
e4e963f | 2026-11-29T01:44:11+07:00 | dogsidtp <ptiendung1610@gmail.com> | fix(flood): attenuate high-tide C_drain choking by road elevation freeboard
f64e97c | 2026-11-29T00:39:53+07:00 | dogsidtp <ptiendung1610@gmail.com> | test(flood): add 5 km flood map, time-variation, and live Open-Meteo clamping tests
3b6da74 | 2026-11-29T00:39:29+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(ui): render 5 km per-road flood map, searchable street modal, and live weather bar
3a6a0e1 | 2026-11-29T00:39:05+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(server,flood): add 5 km per-road flood map API and cached live Open-Meteo forecaster
6a256a2 | 2026-11-29T00:10:36+07:00 | dogsidtp <ptiendung1610@gmail.com> | test(flood): add M5 server integration tests for C_drain, advisor, and Safety Buffer
5522363 | 2026-11-29T00:10:08+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(ui): connect M5 Safety Buffer, rain surge PONR, dynamic C_drain, and advisor UI
be225fb | 2026-11-29T00:09:33+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(server,flood): wire FutureFloodForecaster, dynamic C_drain, and Safety Buffer APIs
edf9456 | 2026-11-28T23:45:55+07:00 | dogsidtp <ptiendung1610@gmail.com> | Merge remote-tracking branch 'origin/demo_fix' into feat/flood-predictor
fa4262e | 2026-11-27T00:46:44+07:00 | dogsidtp <ptiendung1610@gmail.com> | test(flood): add Safety Buffer, Point of No Return tests, and update M5 telemetry docs
a1cf98d | 2026-11-27T00:46:15+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(flood): add dH/dt rising rate, Safety Buffer, Point of No Return, and rain surge API
92c4e93 | 2026-11-27T00:45:48+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(flood): add tide- and rain-dependent C_drain model and Binh Thanh M2 config
ecc02f5 | 2026-11-27T00:10:09+07:00 | dogsidtp <ptiendung1610@gmail.com> | test(flood): add future forecast parity, routing, live cache, and multi-area tests
22c869d | 2026-11-27T00:09:42+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(flood): add FutureFloodForecaster API, ForecastOverlay adapter, and live rain cache
10eb60c | 2026-11-27T00:08:58+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(flood): generalize M2 road provider, area config, and CLI by area_id
cc67e69 | 2026-11-26T23:17:37+07:00 | dogsidtp <ptiendung1610@gmail.com> | Merge branch 'main' of https://github.com/Dvhlong55/CS252-Group6 into feat/flood-predictor
6d67666 | 2026-11-18T22:10:04+07:00 | dogsidtp <ptiendung1610@gmail.com> | refactor: chỉnh lại report section 1 công thức pothole
4d9867d | 2026-11-17T11:21:19+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat(routing): model flood-adjusted speed and size-based pothole delays
63feb48 | 2026-11-17T08:36:32+07:00 | dogsidtp <ptiendung1610@gmail.com> | Merge branch 'main' of https://github.com/Dvhlong55/CS252-Group6 into feat/flood-predictor
440613e | 2026-11-05T12:26:37+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat: add coordinate to edge_id parser and lookup_edge_depth via edge_id and timestamp
490331a | 2026-11-05T11:33:11+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat: integrate Google Earth Engine and adding coefficient to the algorithm for more precision
b35f79d | 2026-11-03T15:59:18+07:00 | dogsidtp <ptiendung1610@gmail.com> | Merge branch 'feat/osm-routing' of https://github.com/Dvhlong55/CS252-Group6 into feat/flood-predictor
aeedd08 | 2026-11-03T15:59:04+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat: integrate M2 graph to M5
931e8ac | 2026-11-03T14:37:55+07:00 | dogsidtp <ptiendung1610@gmail.com> | Merge branch 'feat/osm-routing' of https://github.com/Dvhlong55/CS252-Group6 into feat/flood-predictor
263eb0b | 2026-11-03T14:37:06+07:00 | dogsidtp <ptiendung1610@gmail.com> | feat: implement historical area-wide H_water pipeline
```

## 4. Đặng Thanh Toàn (`25125090` — `Risa4224`, 52 commits)

```text
dec0ab4 | 2026-12-12T13:27:45+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week11): update Dang Thanh Toan (25125090) M7/M10 YouTube demo video link
963e1ce | 2026-12-10T23:00:52+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week11): add Full AI Usage Log for Dang Thanh Toan (25125090)
6af827f | 2026-12-10T22:56:43+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week11): add Dang Thanh Toan (25125090) YouTube demo video link
59a3169 | 2026-12-10T00:56:27+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week11): add 7-member Git Commit Log Summary table (100% split + YouTube slots)
73c81e9 | 2026-12-10T00:56:27+07:00 | Risa4224 <dttoan2007@gmail.com> | feat(benchmark,slides): add A* vs Dijkstra edge-pruning benchmark and revise Section 9
3d0c431 | 2026-12-03T18:28:24+07:00 | Risa4224 <dttoan2007@gmail.com> | Merge branch 'main' of https://github.com/Dvhlong55/CS252-Group6
38834b7 | 2026-12-03T11:24:31Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | docs(slides): remove Decisions 8, 15, 17, 18 and renumber remaining Decisions 1-17
5226db7 | 2026-12-03T18:19:19+07:00 | Risa4224 <dttoan2007@gmail.com> | Merge branch 'main' of https://github.com/Dvhlong55/CS252-Group6
fafabd8 | 2026-12-03T18:17:05+07:00 | Risa4224 <dttoan2007@gmail.com> | Merge branch 'main' of https://github.com/Dvhlong55/CS252-Group6
6fe7e21 | 2026-12-03T11:16:21Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | docs(slides): reformat Decision 8 to 3-slide skill_decision.md structure (Question, Options x/check, pipeline, Step 1/2)
0d3e7e2 | 2026-12-03T11:13:30Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | docs(slides): rewrite Section 9 (slides 23-29) and sync Decision 3/17 + KPI numbers to re-measured Binh Thanh benchmarks
de2fb46 | 2026-12-02T21:17:06+07:00 | Risa4224 <dttoan2007@gmail.com> | Merge branch 'main' of https://github.com/Dvhlong55/CS252-Group6
ef5fea8 | 2026-12-02T07:29:12Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | docs(slides): keep only D17 under Extended Feature Benchmarks on the validation slide
4af2ea4 | 2026-12-01T04:50:01Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | docs(report): rename D5 'Inductive & Design Reasoning' to slide-02 'Inductive Reasoning'
bd11961 | 2026-12-01T04:49:14Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | docs(report): split combined reasoning labels in D13 and D16 into slide-02 types
769b5f3 | 2026-12-01T04:47:42Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | Merge origin/docs/deepen-m1-m4-m6-ct into main
0a8d4d5 | 2026-12-01T04:44:08Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | docs(report): add missing reasoning items (slide-02 types) grounded in each decision's formula/algorithm
1498ca1 | 2026-12-01T04:40:42Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | docs(report): state explicitly that MAPE <= 8% target is not met (matches slides)
cbc16ae | 2026-12-01T04:39:34Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | docs(slides): add Design Decisions thinking-ladder and measured-comparison slides (35 slides)
d569da9 | 2026-12-01T04:35:09Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | docs(report): section 4 thinking ladders (Think 1 -> n), measured comparisons and technical limitations; fix '4 Groups' title
c7fc12a | 2026-12-01T04:20:39Z | Dang Thanh Toan <25125090@student.hcmus.edu.vn> | docs: 33-slide thinking-style deck as beamer.tex; HCMC scope with Binh Thanh pilot benchmarks; Regex fallback p50 0.14 ms
1387da4 | 2026-12-01T10:59:16+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week10): replace 0.2 s regex fallback claim with measured p50 0.14 ms
d8812b4 | 2026-12-01T10:47:47+07:00 | Risa4224 <dttoan2007@gmail.com> | Merge remote-tracking branch 'origin/main'
c3c545b | 2026-12-01T10:46:36+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week10): rebuild report and slide PDFs with corrected numbers
e8eff9f | 2026-12-01T03:22:36Z | Risa4224 <Risa4224@users.noreply.github.com> | docs(week10): shorten the Google Maps bullet so the Validation Protocol frame fits
fec3641 | 2026-12-01T03:12:48Z | Risa4224 <Risa4224@users.noreply.github.com> | Merge fix/w10-numbers-25125090 (corrected report/slide numbers, Google Maps table, contribution table)
ade3256 | 2026-12-01T03:12:46Z | Risa4224 <Risa4224@users.noreply.github.com> | Merge origin/main into demo_fix (docs): keep demo_fix versions of presentation/Week10/main.tex and the assignment file
e35a047 | 2026-12-01T03:10:07Z | Risa4224 <Risa4224@users.noreply.github.com> | docs(week10): drop the Hugging Face analyzer from the contribution table
6af7d19 | 2026-12-01T03:08:59Z | Risa4224 <Risa4224@users.noreply.github.com> | docs(week10): make the contribution table match the repository
982b31f | 2026-12-01T03:03:49Z | Risa4224 <Risa4224@users.noreply.github.com> | docs(week10): re-run Google Maps comparison on submitted code (60/60 routed, MAPE 21.60%)
995737b | 2026-12-01T02:47:34Z | Risa4224 <Risa4224@users.noreply.github.com> | docs(week10): add Google Maps ETA comparison (60 trips, MAPE 23.07%) as Table 3
d6eb183 | 2026-12-01T02:44:04Z | Risa4224 <Risa4224@users.noreply.github.com> | docs(week10): replace stale benchmark numbers in final report and slides
ed9e916 | 2026-12-01T02:00:15+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week10): add W10 handoff for Long (verified, differences, changes, missing; p95 and V_hub decisions)
08f92ec | 2026-12-01T01:59:34+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week10): add DEMO_CHECK.md (45 endpoint requests, 5-min demo script, failure modes, 4 advisor/config fixes)
07b713c | 2026-12-01T01:58:51+07:00 | Risa4224 <dttoan2007@gmail.com> | fix(advisor): server.py recommends the earliest-arrival slot (QĐ17), not the shortest ride
69b2bb1 | 2026-12-01T01:51:10+07:00 | Risa4224 <dttoan2007@gmail.com> | fix(advisor): server.py slots report arrival_time/arrive_at and n_flood (report output 4)
f364595 | 2026-12-01T01:50:53+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week10): add P0 VERIFY.md and _rerun evidence for T1b/T4b/T5
f2ac8ee | 2026-12-01T01:48:00+07:00 | Risa4224 <dttoan2007@gmail.com> | fix(advisor): server.py never labels a verified departure slot DANGER_FLOOD (I1)
423e271 | 2026-12-01T01:47:53+07:00 | Risa4224 <dttoan2007@gmail.com> | fix(bench): report_latency writes machine line when RAM size is unknown (Windows)
5193333 | 2026-12-01T01:46:50+07:00 | Risa4224 <dttoan2007@gmail.com> | fix(config): read routing_config.yaml as UTF-8 so server.py starts on Windows
0ecd61a | 2026-12-01T01:45:00+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week10): add evidence tables T1/T1b, T2, T4b + W9 stress row, V_hub; mark Google Maps and survey tables as NO DATA
732bb4d | 2026-12-01T01:45:00+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week10): fix broken \tiny/\texttt in latency caption, T1 is 50 OD pairs, qualify p95 claim
8981272 | 2026-12-01T01:38:16+07:00 | Risa4224 <dttoan2007@gmail.com> | docs(week10): replace stale latency/MAPE/hydrolock numbers in W10 slides with T1/T2/T5 evidence
4d5a084 | 2026-11-30T16:51:44Z | Risa4224 <dttoan2007@gmail.com> | feat(eval): Week 10 tables 1, 2 and 4 with charts
441d856 | 2026-11-30T12:19:35Z | Risa4224 <dttoan2007@gmail.com> | feat(benchmark): add W9 MAPE, departure-time and hub benchmarks
b37ddd5 | 2026-11-28T18:35:37+07:00 | Risa4224 <dttoan2007@gmail.com> | feat(server,ui,tests): integrate HF hazard analyzer API, modal preview, and tests
87ffaa1 | 2026-11-28T18:35:36+07:00 | Risa4224 <dttoan2007@gmail.com> | feat(hf_analyzer): add Hugging Face Inference API hazard sentiment and intent module
764f21a | 2026-11-04T14:06:08+07:00 | Risa4224 <dttoan2007@gmail.com> | test: add S1 Binh Quoi tide benchmark and datum sensitivity
e7f3aa6 | 2026-10-21T23:45:33+07:00 | Risa4224 <dttoan2007@gmail.com> | docs: add W4 logbook
e2ad89b | 2026-10-21T23:36:37+07:00 | Risa4224 <dttoan2007@gmail.com> |    docs: update report PDF, add slides and AI declaration, clean up stale files
60ace11 | 2026-10-21T23:11:53+07:00 | Risa4224 <dttoan2007@gmail.com> | Report W4: consistency, rubric and citation fixes
daa0403 | 2026-10-21T22:03:10+07:00 | Risa4224 <dttoan2007@gmail.com> | Merge pull request #1 from Dvhlong55/docs/project-report-w4
```

## 5. Trần Đức Toàn (`25125091` — `Toan-Tran-lab`, 28 commits)

```text
dbad5da | 2026-12-12T15:10:25+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | docs(week11): update Tran Duc Toan (25125091) demo links to 2 separate ETA and PoNR videos
bf215af | 2026-12-12T12:54:25+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | docs(week11): add Tran Duc Toan (25125091) M3/M12 YouTube demo video link
8769ea8 | 2026-12-12T12:50:02+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | docs(week11): add AI usage log for Tran Duc Toan (25125091)
7ecaedd | 2026-12-08T22:06:55+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | Merge branch 'fix/duc-toan-claimfinal'
8924c0d | 2026-12-08T21:35:28+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | fix(ui): remove internal M3/M5/Webster labels and style WARNING vs CRITICAL alert banners
203ff7c | 2026-12-08T20:52:27+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | feat(ui): display M3 ETA breakdown bar and PoNR escape branch fallback in demo UI
a6186cf | 2026-12-08T20:33:01+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | docs(week11): add comprehensive Group 06 task allocation document for Lab 10 submission
d880364 | 2026-12-08T20:29:11+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | docs(presentation): revise D2, D3, D4 per Week11 ClaimFinal guidelines
0db6516 | 2026-12-03T18:00:24+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | polish(presentation): document tau_buf rationale (0s CRITICAL, 300s 5-min M5 step)
093a672 | 2026-12-03T16:36:08+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | docs(perfect): Immprove D21 pattern statement
fd7f311 | 2026-12-03T13:48:01+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | polish(presentation): format D4, D9, D21 per skill_decision and add M12 PoNR UI evidence slide
8f9fb9a | 2026-12-02T23:09:41+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | Merge branch 'main' of https://github.com/Dvhlong55/CS252-Group6
787efdf | 2026-12-02T23:09:35+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | docs(perfect): complete sections 8(signals and alerts) with concrete examples
444c0f6 | 2026-12-01T12:48:05+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | merge: integrate M3/M12 alert engine and iOS/vi-VN telemetry
4e4b65a | 2026-12-01T11:12:02+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | feat(alerts,ui): connect Safari iOS audio unlock, vi-VN voice, visual flash, and offline PNR onto Week 10 main
1547cb6 | 2026-12-01T11:07:08+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | merge: integrate origin/main (Week 10 Final) keeping Week 9 M3/M12 alert engine
5f6de1f | 2026-11-28T13:32:19+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | docs(alerts): document Week 9 Point of No Return, Mobile Telemetry, and Thanh Da field guide
8fd10d9 | 2026-11-28T13:32:19+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | feat(ui,server): wire Point of No Return API and cross-platform iOS/Android mobile telemetry
b29f0f9 | 2026-11-28T13:19:43+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | feat(alerts): add Point of No Return alert engine and cross-platform iOS/Android voice helpers
d5fde2a | 2026-11-28T13:16:32+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | merge: integrate origin/demo_fix (Week 9 UI/docs) and origin/feat/flood-predictor (Safety Buffer API)
f8c7646 | 2026-11-17T22:21:05+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | docs(traffic-alert): add Section 1 Computational Thinking report for Week 8 pre-presentation
1898264 | 2026-11-17T21:05:22+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | feat(signals,alerts): add Webster intersection delays and Web Speech voice alert for simulation demo
763bfa1 | 2026-11-06T14:31:10+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | fix(alerts): support standard dict mapping in proximity overlay lookup
377320b | 2026-11-05T12:44:05+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | Merge remote-tracking branch 'origin/feat/flood-predictor' into feat/traffic-alert-system
bc1f29d | 2026-11-04T12:07:52+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | Merge remote-tracking branch 'origin/feat/flood-predictor' into feat/traffic-alert-system
3e8d588 | 2026-11-04T11:55:16+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | docs(traffic-alert): add module guide, CT iterations report, and defense Q&A
6c9102b | 2026-11-02T23:57:37+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | feat(alerts): add proximity hazard alerts and multi-tier triggers
2390512 | 2026-11-02T23:44:36+07:00 | Toan-Tran-lab <tranductoan2k7nt@gmail.com> | feat(signals): implement Webster traffic light delay model with 3 CT iterations and unit tests
```

## 6. Lê Quang Nguyên Phúc (`25125070` — `LeQuangNguyenPhuc`, 26 commits)

```text
bdb8b5c | 2026-12-12T14:19:32+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | docs(week11): add individual full AI usage log for 25125070
4af0b17 | 2026-12-10T16:53:36+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | feat(m1,slides,docs): complete ClaimFinal M1 offline synonyms, guardrails, D1 slide, and Lab 10 AI summary
4ac6b9f | 2026-12-03T18:38:26+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | docs(presentation): simplify Functional pipeline pattern and separate Data-Driven vs Temporal views
5f652bc | 2026-12-03T17:16:34+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | docs(slides): restore upgraded Decision 11 visuals and fit Decision 20A title on 1 line
f71067b | 2026-12-03T13:35:30+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | docs(slides): upgrade D7, D12, and split D20 into D20A/D20B with clean visuals and concrete rationales
f689b0c | 2026-12-02T22:46:25+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | docs(slides): complete Slide 22 (AI Parser, Guardrails & RSS) with concrete examples and stress tests
8783c9b | 2026-12-01T11:32:23+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | docs(week10): deepen M1/M4/M6 CT synthesis (RSS-crowd unification, Name-Guided snapping, Safety Hold, multi-tier geocoding)
aaa159f | 2026-11-30T22:48:27+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | fix(audit): resolve N-01, F-0002/03/09/10/12/15/16/20/21, and N-02 duplicates on server/UI/crowd/overlay
7dd1a47 | 2026-11-30T16:43:42+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | feat(geocoder): add VietMap v3, dynamic Wikidata alias fallback, and security/privacy hardening
72e463a | 2026-11-30T13:41:38+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | feat(citywide): add 2-tier HCMC geocoder, Grab-style search & top-10 recents, city-wide OSRM routing fallback, and M5 expansion handoff doc
d15b33f | 2026-11-30T12:32:54+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | feat(demo_fix): live VN datetime/clock, EN i18n, DB-driven vehicle UI, map flood overlays, RSS/Firebase integration, and Windows test fixes
d81475a | 2026-11-30T12:32:52+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | Merge branch 'feat/hf-hazard-analyzer' into demo_fix
384e910 | 2026-11-30T12:32:31+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | Merge branch 'feat/flood-predictor' into demo_fix
9cbd6e6 | 2026-11-30T12:32:30+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | Merge remote-tracking branch 'origin/feat/underpass-warning' into demo_fix
20e1254 | 2026-11-30T12:32:30+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | Merge remote-tracking branch 'origin/feat/llm-hazard-parser' into demo_fix
581d421 | 2026-11-27T20:29:50+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | feat(m4-m6): add Firebase RTDB store, Google Translate API, query parser, and RSS ingestor
296c757 | 2026-11-18T15:13:12+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | docs(presentation): add Week 8 MVP report for M4/M6 (25125070)
6c94f3d | 2026-11-17T15:58:20+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | feat(hazard-parser): add parse_hazard_input API, <0.2s offline fallback, and Week 08 demo deliverables
5feecb3 | 2026-11-04T10:06:11+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | feat(hazard-parser): implement PhysicsFloodLoader for M5 snapshot ground truth
9563fba | 2026-11-04T09:40:19+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | fix(overlay): make timestamp optional in overlay.get for seamless parameter flexibility
f956513 | 2026-11-04T09:30:55+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | feat(hazard-parser): add spatial hazard matcher and coordinate-to-edge snapping
efe4855 | 2026-11-02T10:14:34+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | fix(hazard-parser): resolve report contradictions and cross-module friction
6e80494 | 2026-11-01T21:06:55+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | fix(hazard-parser): align decay rate, causal queries and staleness with router config
25764ba | 2026-11-01T17:35:40+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | feat(hazard-parser): enhance overlay decay, spatial consensus, and multi-provider LLM
fc2cf5b | 2026-11-01T16:15:46+07:00 | Le Quang Nguyen Phuc <lqnguyenphuc@gmail.com> | feat(hazard-parser): implement LLM parser, dynamic delta overlay and teammate bridges
9a7cdc7 | 2026-11-01T16:03:29+07:00 | Le Quang Nguyen Phuc <25125070@student.hcmus.edu.vn> | docs(hazard-parser): add specification, architectural plan and task breakdown for Lab 4
```

## 7. Phạm Trung Duy (`25125010` — `myNameIsDy`, 36 commits)

```text
f803d6a | 2026-12-12T14:55:04+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | docs(week11): remove duplicate demo links file after consolidating into Git_Commit_Log_Full.md
11ee66b | 2026-12-12T14:02:40+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | docs(week11): add M4 and M6 YouTube demo video links for 25125010
ff9ddba | 2026-12-12T14:02:39+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | docs(week11): add week-by-week AI usage log for Pham Trung Duy (25125010)
b762ab7 | 2026-12-10T21:58:53+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | chore(ui): bump static script cache-busting versions in user.html and dev.html
05d82d3 | 2026-12-10T21:58:45+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | feat(user-ui): add WARNING and CRITICAL flood safety alert banner
162ae1a | 2026-12-10T21:58:34+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | fix(user-ui): preserve alpha, enforce guardrails, and clamp out-of-window AI query time
1b46dbf | 2026-12-10T21:58:23+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | fix(ui): show primary route plus up to 2 deduplicated alternatives
9a0043d | 2026-12-10T21:58:13+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | fix(ui): render 2-leg V_hub multimodal transfer route on NO_SAFE_ROUTE
c0f1814 | 2026-12-10T21:57:58+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | fix(user-ui): preserve verified hazards on DEGRADED flood-map responses
048d86d | 2026-12-10T21:57:50+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | fix(ui): remove internal M5 and Webster labels from breakdown card
ae8b4fb | 2026-12-09T21:18:24+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | Merge branch 'fix/duy-claimfinal'
70f2a52 | 2026-12-09T21:16:43+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | anh
eda9894 | 2026-12-09T21:13:07+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | docs(week11): export full git commit log across all 7 team members
120872d | 2026-12-09T21:13:07+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | test(dev): verify custom TTL expiry and ingestion purge in DB suite
acb5fe1 | 2026-12-09T21:13:07+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | fix(user-ui): show DEGRADED_DATA warning and <80% pending consensus feedback
c6102df | 2026-12-09T21:13:07+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | feat(dev-ui): add TTL input and auto-refresh map after ingestion purge
534f743 | 2026-12-09T21:13:06+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | fix(services): hold last known floods on flood-map when feeds are degraded
0d41da8 | 2026-12-09T21:13:06+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | feat(api): add optional ttl_s parameter on POST /api/dev/hazards
9d6d32b | 2026-12-09T21:13:06+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | feat(db): support optional ttl_override_s in HazardRepository.ingest_report
9f5896f | 2026-12-09T21:13:06+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | docs(slides): revise D5, D8, D9 in mod4_6 per ClaimFinal and boss notes
ada99eb | 2026-12-03T13:56:05+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | docs(presentation): add plain-language visual flow and two-device app screenshots to 05a
b2d0b44 | 2026-12-02T23:04:28+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | docs(perfect): complete Trung Duy slides (formal spec, clearance, delta overlay & consensus)
ffaeefe | 2026-12-01T07:11:45+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | Merge branch 'feat/week9-crowd-mobile' into demo
90ce983 | 2026-12-01T07:10:16+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | Merge remote-tracking branch 'origin/feat/benchmark-w9' into demo
f7e55fe | 2026-11-30T11:59:42+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | feat(w09): add RSS+crowd consensus gate, remove manual clearance spec UI, enable mobile PWA/GPS
312c555 | 2026-11-21T12:54:02+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | feat(ui,server): wire unlisted vehicle self-learning outbox to web modal
f101a4d | 2026-11-18T18:13:25+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | Merge branch 'feat/crowd-probability' into demo
c14d499 | 2026-11-18T00:28:45+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | feat(crowd-consensus): add verify_crowd_consensus function, Section 3 architecture doc, and wire real filter into adapter
ae887ab | 2026-11-06T22:47:17+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | Merge branch 'feat/crowd-probability' into demo: vehicle clearance profiler, P7 crowd consensus, and smart visualizer
f608c3b | 2026-11-06T22:45:09+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | docs(crowd-probability): expand comprehensive development report and git audit trail
f684fbd | 2026-11-06T22:33:55+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | feat(ui): add smart vehicle search with 138-model autocomplete and custom clearance input
81fbf32 | 2026-11-06T22:24:47+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | feat(demo): connect vehicle clearance and crowd consensus to live web server
ac71c61 | 2026-11-06T22:18:18+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | merge: integrate full visualizer and pipeline from origin/feat/streamlit-demo
7b6bfee | 2026-11-06T22:11:50+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | docs(crowd-probability): add specification, 138-model dataset catalog, report and AI declaration
f3bc008 | 2026-11-06T22:11:42+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | test(crowd-probability): add unit tests for vehicle clearance and spatiotemporal consensus
a981d78 | 2026-11-06T22:11:35+07:00 | myNameIsDy <93959074+myNameIsDy@users.noreply.github.com> | feat(crowd-probability): implement vehicle clearance profiler and P7 crowd consensus filter
```

## 8. Tool / Co-authored Commits (`Claude`, 5 commits)

```text
d5ecd23 | 2026-11-20T15:59:44Z | Claude <noreply@anthropic.com> | fix(underpass): handle Overpass remark errors, UTF-8/PowerShell CLI, honest advice text
1923122 | 2026-11-20T15:35:16Z | Claude <noreply@anthropic.com> | feat(underpass): add OSM underpass/tunnel flood-risk warning (Overpass + graph-tag fallback)
c6b9b3c | 2026-11-18T05:42:06Z | Claude <noreply@anthropic.com> | docs(benchmark): clarify graph labels in runner comment (avoid G-A/G-B clash with report tracks)
c09e559 | 2026-11-18T05:19:34Z | Claude <noreply@anthropic.com> | fix(benchmark): show NO_SAFE_ROUTE in a status band so it is not read as an edge count
a83e5b7 | 2026-11-18T05:06:03Z | Claude <noreply@anthropic.com> | test(benchmark): add SC1-SC3 Binh Thanh Before/After benchmark, S1 datum sensitivity and charts
```
