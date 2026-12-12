# AI Usage Declaration & Prompt Log — Phạm Trung Duy (`25125010`)

> **Course:** CS252 — Computational Thinking (Group 06 — SmartRoute)  
> **Student:** Phạm Trung Duy (`25125010` · GitHub: `myNameIsDy`)  
> **Primary Ownership:** Modules **M4 & M6** (138+ Vehicle Clearance Profiler $H_{\text{safe}}$, `Noisy-OR` Crowd Consensus Filter, In-Memory Dynamic Overlay), Formal Specification (Slides 5–6), Slide Decisions **D5, D8, D9**, and Full Git Commit Log Export (`3a`).  
> **AI Tools Used:** Claude (Anthropic — Week 4), Google Antigravity / Gemini (Weeks 5–11, governed by `AGENTS.md`).

---

## 1. Summary of AI Governance & Rationale

1. **Engineering Control (`AGENTS.md` — Lazy Senior Dev Mode):**
   - Instructed the AI agent to solve each task with the smallest complete diff, reuse existing repository helpers/modules, and avoid unrequested abstractions or dependencies.
   - Required every non-trivial logic change or bug fix to be verified by automated tests or self-checks (`unittest`, `pytest`, `node --check`), and required every response to close with explicit notes on what was skipped/not checked and remaining risks.
2. **Non-Technical Communication Standard (`BOSS_COMMUNICATION_NOTES.md`):**
   - Used AI to translate academic/CS phrasing on slides into plain everyday language (removing raw CS jargon such as `$O(1)$` and `Hash Table` from Decision explanations), add short titles to every diagram, and include variable meanings, units, and concrete worked numeric checks directly below every formula.
3. **Human Ownership & Verification:**
   - The student scoped all tasks, manually tested two-device consensus flows in separate browsers (capturing real app screenshots), recorded the Vietnamese voiceover demo videos personally, and reviewed/merged commits on GitHub.

---

## 2. Week-by-Week AI Usage & Key Prompts

> *Source Note:* For **Weeks 1–10**, original chat transcripts are unavailable inside the current sandbox (`PermissionError`), so key prompts are reconstructed directly from `docs/reports/AI_Declaration.md`, `docs/crowd_probability/AI_DECLARATION.md`, `AI_AGENT_HANDOFF_PHAM_TRUNG_DUY.md`, authored `.md`/`.tex` files, and `myNameIsDy` git commits. For **Week 11**, key prompts are quoted verbatim from the session transcript log.

### Weeks 1–4 — Problem Definition & Initial CT Formulation (`W4` Milestone, Oct 2026)
- **AI Tool:** Claude (Anthropic)
- **Key Prompt Themes (Reconstructed from `docs/reports/AI_Declaration.md`):**
  - *"Find public flood-map, tide-gauge, and rainfall data sources for Ho Chi Minh City and summarize their fields."*
  - *"Summarize the DeepMind / Google Maps ETA paper and A* heuristic concepts, and check Section 3 (Initial CT Formulation) for unit and terminology consistency across report and slides."*
- **Outcome & Human Verification:** Co-authored Section 3 (*Initial CT Formulation*) with Đặng Thanh Toàn; manually opened and verified all cited data sources and cross-checked formulas before submitting `CS252_GROUP_06.pdf`.

### Weeks 5–6 — Core M4 Vehicle Clearance & P7 Crowd Consensus (`feat/crowd-probability`, Nov 6, 2026)
- **AI Tool:** Google Antigravity (Gemini 2.5 Flash / Pro)
- **Key Prompt Themes (Reconstructed from `docs/crowd_probability/AI_DECLARATION.md`, `SPEC.md`, `REPORT.md`, commits `a981d78` $\to$ `ae887ab`):**
  - *"Compile ground-clearance and air-intake estimates for popular Vietnamese vehicles (138 models) and map them to 4 conservative flood limits (`0.20 m`, `0.25 m`, `0.30 m`, `0.50 m`) with fuzzy model search."*
  - *"Implement the P7 Spatiotemporal Crowd Consensus filter (`Haversine <= 50 m`, `<= 300 s`, `K >= 2`, `Noisy-OR`, official bulletin bypass `0.99`), unit tests, and connect it to the live Leaflet visualizer (`server.py`, `smartroute_demo.html`)."*
- **Outcome & Human Verification:** Delivered `src/smartroute/crowd_consensus/` (`clearance.py`, `dataset.py`, `filter.py`), `tests/crowd_consensus/` (`14/14` passing offline), `SPEC.md`, `REPORT.md`, and live UI search modal; verified every threshold and test assertion locally.

### Weeks 7–8 — Cross-Module Integration & Room I61 Demo (`2026-11-17` to `2026-11-21`)
- **AI Tool:** Google Antigravity / Gemini
- **Key Prompt Themes (Reconstructed from `AI_AGENT_HANDOFF_PHAM_TRUNG_DUY.md`, commits `c14d499`, `312c555`):**
  - *"Expose `verify_crowd_consensus()` matching Phuc's `consensus_adapter.py` and Bao's routing contract, wire the unlisted-vehicle outbox queue to the web modal, and summarize Section 3 System Design & Architecture plus Q&A defense notes."*
- **Outcome & Human Verification:** Integrated `ConsensusBridge` (`c14d499`), wired `unlisted_vehicles_queue.json` (`312c555`), authored `SECTION_3_SYSTEM_DESIGN_AND_ARCHITECTURE.md`, and rehearsed live demo Q&A.

### Week 9 — SmartRoute v2.0 Upgrade & Formal Schema (`feat/week9-crowd-mobile`, Nov 30 – Dec 1, 2026)
- **AI Tool:** Google Antigravity / Gemini
- **Key Prompt Themes (Reconstructed from `SCHEMA_SPEC.md`, commits `f7e55fe`, `ffaeefe`):**
  - *"Upgrade the consensus gate for RSS + crowd reports (`TAU_CONF = 0.80`, deduplicating `source_id` and `reporter_id`), remove manual ground-clearance ruler input from the UI, enable mobile PWA/GPS support, and consolidate all system Inputs/Outputs with exact data types and units."*
- **Outcome & Human Verification:** Shipped `test_rss_consensus.py`, updated `filter.py` and `consensus_adapter.py`, removed manual ruler entry, and published `docs/crowd_probability/SCHEMA_SPEC.md`.

### Week 10 — Final Presentation Slides & Plain-Language Polish (Dec 2–4, 2026)
- **AI Tool:** Google Antigravity / Gemini
- **Key Prompt Themes (Reconstructed from `PERFECT_SLIDE_TODO_TRUNG_DUY.md`, `DRAFT_SLIDE_REVISION_TRUNG_DUY.md`, `BOSS_COMMUNICATION_NOTES.md`, commits `b2d0b44`, `ada99eb`):**
  - *"Complete `02_formal_specification_trung_duy.tex` (Slides 5–6) and `05a_mod4_6_overlay_consensus_trung_duy.tex` (Slides 14–15) following `RECORDING_32_LESSONS.md`: explicit data types/units, plain-English explanations instead of CS jargon, a `TikZ` crowd-to-overlay diagram, and two-device app screenshots."*
- **Outcome & Human Verification:** Tested crowd reporting across two independent browsers/devices (`chonxe.png`, `baocaolan1.png`, `baocaolan2.png`, `resfromanthordevice.png`, `resinthedevice1.png`) and committed the finalized section `.tex` slides.

### Week 11 — `ClaimFinal` Revisions, Bug Fixes & Lab 10 Demo Prep (Dec 9–12, 2026 — Verbatim Key Prompts)
- **AI Tool:** Google Antigravity (Gemini), governed by `AGENTS.md`
- **Key Prompts Used (Verbatim from Session Log):**
  1. **`2026-12-09 20:48`:** *"đọc `claimfinal_task.md`, `lab10_demo_submission.md` và `boss_communication_notes.md` cho slide và `agents` code để làm nhiệm vụ được giao cho tôi nhưng quay video thì để tôi tự làm"* *(Read `claimfinal_task.md`, `lab10_demo_submission.md`, and `boss_communication_notes.md` for slides and `AGENTS.md` rules to complete my assigned tasks, leaving video recording to me)*
     - **Outcome:** Created `fix/duy-claimfinal`; revised **D5, D8, D9** (`mod4_6_flooding_hydrology_overlay.tex`); added `DEGRADED_DATA` UI visibility and Dev `TTL` override (`repositories.py`, `app.py`, `services.py`, `dev.html`, `dev_workbench.js`, `user_app.js`); wrote TTL purge test (`test_production_db_and_modes.py`); exported 7-member `Git_Commit_Log_Full.md` (463 commits). Verified with `20/20` `unittest` + `42/42` `pytest`.
  2. **`2026-12-09 21:12`:** *"bạn chia những thứ đã làm ra thành 8 commit khác nhau để tôi push lên"* $\to$ *"chuyên lên main đi"* *(Split the work into 8 separate commits $\to$ merge onto `main`)*
     - **Outcome:** Split into 8 atomic commits (`9f5896f` $\to$ `eda9894`), merged onto `main` (`ae8b4fb`), and pushed to `origin/main`.
  3. **`2026-12-10 21:47`:** *"duyệt xem app đang có bug gì để sửa hay tính năng nào cần thêm không"* $\to$ *"ok bug thì sửa hết còn tính năng thì thêm cái 2 thôi"* $\to$ *"rồi bạn commit đi nhớ là mỗi tính năng hay 1 bug sửa thì tách ra 1 commit"* *(Audit the app for bugs/features $\to$ fix all 6 bugs and add feature #2 only $\to$ commit each bug/feature separately)*
     - **Outcome:** Fixed 6 bugs (`DEGRADED` flood-map handling, 2-leg `V_hub` multimodal fallback on `NO_SAFE_ROUTE`, `<= 2` deduplicated alternatives via `buildRouteList`, preserving `alpha`/guardrails/time window in `runAiQuery`, removing `M5`/`Webster` labels, bumping script cache versions) + added `WARNING`/`CRITICAL` alert banner; committed as 7 atomic commits (`048d86d` $\to$ `b762ab7`). Verified with `node --check` + `42/42` `pytest`.
  4. **`2026-12-10 21:59`:** *"bạn so sánh số lần commit các thành viên đi"* *(Compare commit counts across team members)*
     - **Outcome:** Generated `git shortlog` comparison across `main` (480 commits) and `--all` branches (563 commits).
  5. **`2026-12-10 22:05`:** *"một số return khi chạy Traceback ... `graph_builder.py` line 247 ... `encodings\cp1258.py` ... `UnicodeDecodeError`"* *(Reported Windows `cp1258` crash when launching `run_web.py`)*
     - **Outcome:** Fixed missing `encoding="utf-8"` across `.read_text()`/`.write_text()` in `routing/` (`graph_builder.py`, `boundary.py`, `elevation.py`, `areas.py`) and verified `default_graph()` loads `146,954` nodes under `-X utf8=0` (commit `e8bfaaf`).
  6. **`2026-12-12 10:52`:** *"cho tôi kịch bản demo"* $\to$ *"mỗi vidoe 1 feature"* *(Give me a demo script $\to$ one video per feature)*
     - **Outcome:** Prepared two separate Vietnamese demo scripts (**Video 1: M4** consensus filtering; **Video 2: M6** Dynamic Overlay, `TTL = 10 s` purge, and `DEGRADED_DATA`) aligned with `lab10_demo_submission.md`. Student recorded and uploaded both videos (`M4`: https://youtu.be/bgB8QZYyGhE, `M6`: https://youtu.be/0awifaZwBsU).
  7. **`2026-12-12 13:31`–`13:55`:** *"bạn hãy viết AI usage..."* $\to$ *"tiếng anh"* $\to$ *"đừng phân ra phần từ 1- 10 và 11 mà làm từng tuần á"* *(Write AI usage log in English, organized week by week)*
     - **Outcome:** Consolidated this unified week-by-week declaration (Weeks 1–11).
