# Lab04 submission - Lê Quang Nguyên Phúc

Student 25125070, CS252 Group 06, CSC10014 Computational Thinking, HCMUS APCS.

This package contains the complete SmartRoute Module M4 (LLM Hazard Parser: Vietnamese citizen report NLP extraction, address normalization, Name-Guided spatial snapping, and consensus filtering) and Module M6 (In-Memory Ephemeral Delta Overlay: O(1) concurrent hash table, physical exponential flood decay, environmental safety hold, and M5 physics snapshot bootstrapping), alongside a standalone, lightweight Hazard Viewer CLI utility.

Assigned feature branch: `feat/llm-hazard-parser` (baseline commit `5feecb3`). Delivery branch: `docs/lab04-25125070`.

## Five required submission items

| Item | Start here |
|---|---|
| 1. Source code | [FEATURE_SCOPE.md](01_source_code/FEATURE_SCOPE.md), [manifest](01_source_code/feature_files.txt), [source_snapshot.zip](01_source_code/source_snapshot.zip), [viewer](01_source_code/hazard_viewer/README.md) |
| 2. Screenshots | [SCREENSHOTS.md](02_screenshots/SCREENSHOTS.md), S01-S08 PNGs in `02_screenshots/` |
| 3. Development report | [Markdown](03_development_report/Lab04_Report_25125070.md), [PDF](03_development_report/Lab04_Report_25125070.pdf), Mermaid sources/images and Spec Kit artifacts under `03_development_report/` |
| 4. Git commit logs | [LOG_INFO.md](04_git_logs/LOG_INFO.md), seven exported log files in `04_git_logs/` |
| 5. AI usage declaration | [Markdown](05_ai_declaration/AI_Usage_Declaration_Lab04_25125070.md), [PDF](05_ai_declaration/AI_Usage_Declaration_Lab04_25125070.pdf) |

## Current acceptance status

All R1–R16 PASS in the comprehensive verification report. All 57 tests pass in 0.57s. All 8 screenshots are authentic CLI terminal captures with recorded SHA-256 hashes. [Verification results](VERIFICATION_REPORT.md) [Current run state](STATE.md)

## Run the feature

From a clone of `https://github.com/Dvhlong55/CS252-Group6`, check out `docs/lab04-25125070`.

```bash
# 1. Setup virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows (or source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt
pip install -e .

# 2. Run automated test suite (57 tests)
python -m pytest tests/hazard_parser lab04/25125070_Lab04/01_source_code/hazard_viewer/tests -v

# 3. Run interactive Hazard Viewer CLI demo
python lab04/25125070_Lab04/01_source_code/hazard_viewer/app.py --demo

# 4. Extract custom Vietnamese citizen hazard report
python lab04/25125070_Lab04/01_source_code/hazard_viewer/app.py --text "Nguyễn Hữu Cảnh ngập lút bánh xe đoạn The Manor"
```

## Verify and rebuild

```bash
# Execute submission verification gate (checks R1-R16)
python lab04/25125070_Lab04/verify_submission.py
```

## Human completion

Reviewed and confirmed by Lê Quang Nguyên Phúc on 06/11/2026 (see report §10 and AI declaration §3). Lê Quang Nguyên Phúc completed the checklist, confirmed the personal contribution statement, and verified all 57 tests locally. The final ZIP package is ready in `dist/25125070_Lab04.zip`.
