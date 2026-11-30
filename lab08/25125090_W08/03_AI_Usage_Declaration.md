# AI Usage Declaration

**Course:** CS252 — Computational Thinking (CSC10014)  
**Assignment:** Lab 08: Hugging Face API  
**Student:** Đặng Thanh Toàn (MSSV: 25125090)  
**Group:** Group 06 (SmartRoute)  
**Contribution Scope:** Vietnamese Crowd Hazard Sentiment, Zero-Shot Intent & Urgency Analyzer integrated with Hugging Face Inference API (`src/smartroute/hf_analyzer/`).

---

## 1. Overview of AI Integration

AI coding assistance (Antigravity / Gemini) was used under the student's direction to design, scaffold, implement, and test the `smartroute.hf_analyzer` module, server/UI hooks, automated tests, and initial documentation drafts for Lab 08.

The student selected the option (Group Project Feature Integration — SmartRoute), chose the naming/submission convention (`W08`), reviewed the generated architecture and code, executed verification on Windows, created personal Hugging Face credentials locally (kept strictly outside Git), and recorded the demonstration video.

## 2. AI Tools and Specific Applications

| Area | Tool | AI Contribution | Student Role | Verification |
|---|---|---|---|---|
| Feature module (`src/smartroute/hf_analyzer/`, `run_hf_analyzer.py`) | Antigravity (Gemini) | Implemented `HFInferenceClient`, `HazardSentimentAnalyzer`, retry/caching, deterministic fallback, and CLI launcher | Selected feature direction and reviewed API/fallback behavior | Live Hub connectivity tested via `run_hf_analyzer.py check` & `models`; batch verified |
| Web integration (`server.py`, `build_ui.py`) | Antigravity (Gemini) | Added `/api/hf_analyze`, enriched `/api/parse_hazard`, added modal preview button & badge in `smartroute_demo.html` | Reviewed non-invasive scope and verified UI behavior in browser | Live HTTP integration tested via `test_server_hf_analyze_and_parse_hazard_integration` |
| Tests (`tests/test_suite/test_hf_analyzer.py`) | Antigravity (Gemini) | Wrote 9 unit and HTTP server integration tests using mocked SDK responses and real `ThreadingHTTPServer` | Ran `pytest` and `ruff` checks on Windows | Verified `9 passed` (HF suite) + `3 passed` (`test_verified_flood_routing.py`) and 0 `ruff` errors |
| Documentation (`01`–`05`, `README.md`) | Antigravity (Gemini) | Generated Markdown/PDF drafts, source listing, Git commit log script, and video script | Reviewed accuracy against real test outputs, added `HF_TOKEN` locally, recorded video | Verified no secret tokens (`HF_TOKEN`) or author emails leaked |

## 3. What AI Was NOT Used For
1. Creating and managing the student's personal Hugging Face account and `HF_TOKEN` in `.env` (kept private outside version control).
2. Recording the live demonstration video following `05_Video_Script.md`.
3. Final academic verification, portal packaging check, and submission.

## 4. Human Review and Ownership
*   **Reviewed code & API compliance:** Verified usage of `huggingface_hub.InferenceClient` (`text_classification`, `zero_shot_classification`) and `HfApi.list_models` matching the course Hugging Face Inference API tutorial.
*   **Caught & fixed edge cases during verification:** Updated Vietnamese lexical fallback rules to accurately recognize `"kẹt cứng"` as `traffic congestion or accident`, ensured `sys.path` compatibility in `pytest` on Windows, and fixed `ruff` import ordering.
*   **Readiness:** Ready to explain `HFInferenceClient` retry/cache logic, zero-shot spam filtering, urgency rules, and `/api/hf_analyze` UI flow in oral assessment.

## 5. Verification and Validation
*   **Lint (`ruff check`):** Passed with 0 errors across `src/smartroute/hf_analyzer`, `run_hf_analyzer.py`, and `tests/test_suite/test_hf_analyzer.py`.
*   **Automated tests (`pytest`):** 9 passed in `tests/test_suite/test_hf_analyzer.py` and 3 passed in `tests/test_suite/test_verified_flood_routing.py`.
*   **Live Hugging Face Hub check:** `python run_hf_analyzer.py check` & `models` connected live to Hugging Face Hub and verified live `hf-inference` availability for `tabularisai/multilingual-sentiment-analysis` and `facebook/bart-large-mnli`.

## 6. Academic Integrity Statement

- [x] I have read and understood the source code in `src/smartroute/hf_analyzer/` and the integrations in `server.py` / `build_ui.py`.
- [x] The test results, lint checks, and command outputs reported are genuine outputs observed on this machine.
- [x] I can explain how the Hugging Face Inference API is authenticated, called, cached, and how the urgency/intent analysis works.
- [x] No API keys (`HF_TOKEN`), passwords, or personal emails are included in any committed or submitted file.
- [x] This declaration accurately describes all AI assistance used.

I, **Đặng Thanh Toàn**, certify the above.

**Date:** 28 / 11 / 2026  
**Signature:** Đặng Thanh Toàn
