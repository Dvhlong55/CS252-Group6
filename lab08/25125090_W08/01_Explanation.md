# Lab 08: Hugging Face API
## Exercise 01 — Individual Contribution to Group Project (SmartRoute)

**Student:** Đặng Thanh Toàn (MSSV: 25125090)  
**Course:** CS252 — Computational Thinking (CSC10014)  
**Group:** 06 (SmartRoute)  
**Branch:** `feat/hf-hazard-analyzer` (based on `demo`)

> **Disclosure.** The feature module, server integration, unit/integration tests, and initial documentation were implemented with Antigravity AI assistance under the student's direction and review. See `03_AI_Usage_Declaration` for full details.

---

## Section 1: Overview of Individual Product Feature

### 1.1 Feature Role in SmartRoute
SmartRoute aggregates real-time crowd hazard reports (`Báo sự cố`) for Ho Chi Minh City (Bình Thạnh district) to warn travelers and adapt routes around floods and roadblocks. While our team's `hazard_parser` extracts structured street names and water depths, raw citizen text also contains **urgency/distress cues** and **off-topic weather chatter or spam**.

### 1.2 The Feature: Vietnamese Crowd Hazard Urgency, Sentiment & Intent Analyzer (`smartroute.hf_analyzer`)
This individual contribution integrates the **Hugging Face Inference API** and **Hugging Face Hub API** to enrich incoming hazard reports with:
1. **Multilingual Sentiment Scoring (`text_classification`)** using `tabularisai/multilingual-sentiment-analysis` (`Very Negative` to `Very Positive`) to detect emotional distress or urgency in Vietnamese/English reports.
2. **Zero-Shot Hazard Intent & Spam Filtering (`zero_shot_classification`)** using `facebook/bart-large-mnli` across four operational SmartRoute categories:
   - `urgent road flood hazard`
   - `traffic congestion or accident`
   - `road clear or safe update`
   - `general weather complaint or spam` (flagged `actionable=False`)
3. **Combined Urgency Classification (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`)** combining sentiment polarity, top intent label, and Vietnamese distress cues (`chết máy`, `lút yên`, `ngập sâu`).
4. **Programmatic Hub Model Discovery (`HfApi.list_models`)** matching Section 5 of the Lab 08 Hugging Face API tutorial.
5. **Resilient Fallback & Caching:** Queries `.env` `HF_TOKEN` safely via `python-dotenv`, retries transient `429` / `503` responses with exponential backoff, caches verified live API replies to `data/cache/hf_analysis_cache.json`, and gracefully falls back to a deterministic lexical analyzer (`source="offline_fallback"`) when `HF_TOKEN` is missing or the network is unavailable.

**Non-invasive integration:** Existing A* routing weights and graph topology are unchanged. The feature runs independently via CLI (`run_hf_analyzer.py`) and plugs into `server.py` (`/api/hf_analyze` and enriching `/api/parse_hazard`) plus SmartRoute's `Báo sự cố` modal in `build_ui.py` / `smartroute_demo.html`.

---

## Section 2: Hugging Face API Integration

### 2.1 SDK, Authentication & Endpoints
- **Packages:** `huggingface_hub` (`InferenceClient`, `HfApi`), `python-dotenv`, `requests`.
- **Authentication:** Reads `HF_TOKEN` from `.env` or environment variables via `resolve_hf_token()` (template provided in `.env.example`; `.env` is gitignored so credentials are never committed).
- **Primary Models Verified Live on Hugging Face Hub (`hf-inference` status = `live`):**
  - Sentiment: `tabularisai/multilingual-sentiment-analysis`
  - Zero-Shot Intent: `facebook/bart-large-mnli`
- **Resilience (`src/smartroute/hf_analyzer/client.py`):**
  - Retries `429` (rate limit), `503` (model loading), and timeouts up to `max_retries=2` with linear/exponential backoff.
  - Fails fast on `401` / `403` authentication errors without polluting the JSON cache.
  - Never caches failed or fallback responses.

### 2.2 Live Hub API Output & Offline Fallback Verification
Running `python run_hf_analyzer.py check`, `models`, and `batch` on Windows produced:

```text
> python run_hf_analyzer.py check
HF_TOKEN configured : False
Hugging Face Hub    : CONNECTED (fetched 3 models)
  - Arunavaonly/Bangla-twoclass-Sentiment-Analyzer (downloads=3487214, task=text-classification)
  - cardiffnlp/twitter-roberta-base-sentiment-latest (downloads=2318670, task=text-classification)
  - lxyuan/distilbert-base-multilingual-cased-sentiments-student (downloads=1007361, task=text-classification)
Inference API check : SKIPPED (set HF_TOKEN in .env to verify live inference)

> python run_hf_analyzer.py models --task text-classification --search sentiment --limit 5
Top 5 Hugging Face Hub models (task=text-classification, search='sentiment'):
  Arunavaonly/Bangla-twoclass-Sentiment-Analyzer | downloads=3487214 | task=text-classification
  cardiffnlp/twitter-roberta-base-sentiment-latest | downloads=2318670 | task=text-classification
  lxyuan/distilbert-base-multilingual-cased-sentiments-student | downloads=1007361 | task=text-classification
  nlptown/bert-base-multilingual-uncased-sentiment | downloads=521565 | task=text-classification
  pysentimiento/robertuito-sentiment-analysis | downloads=447242 | task=text-classification
```

Sample batch evaluation (`python run_hf_analyzer.py batch`):
```text
Batch Summary: total=4, actionable=3, critical_or_high=2, negative_rate=50.0%
Intent counts: {'urgent road flood hazard': 1, 'traffic congestion or accident': 1, 'road clear or safe update': 1, 'general weather complaint or spam': 1}
------------------------------------------------------------
Text       : Đường Nguyễn Hữu Cảnh ngập sâu tới yên xe, xe chết máy hàng loạt!
Source     : offline_fallback
Urgency    : CRITICAL (actionable=True)
Sentiment  : Very Negative (confidence=0.7200)
Top Intent : urgent road flood hazard (confidence=0.7800)
Notice     : Live HF API unavailable (HF_TOKEN is not configured. Add HF_TOKEN=hf_... to .env or environment.); used deterministic fallback.
------------------------------------------------------------
Text       : Trời hôm nay mưa buồn quá chẳng muốn đi đâu cả.
Source     : offline_fallback
Urgency    : LOW (actionable=False)
Sentiment  : Neutral (confidence=0.5800)
Top Intent : general weather complaint or spam (confidence=0.7200)
```

*(Note: Once `HF_TOKEN=hf_...` is added to `.env`, running `python run_hf_analyzer.py check` and `analyze` switches `source` automatically from `offline_fallback` to `huggingface_api` / `live_cache`.)*

---

## Section 3: Architecture & SmartRoute Web Integration

```text
  User / SmartRoute Modal ("Báo sự cố" -> "Phân tích HF AI" / "Gửi báo cáo")
        |
        v
  server.py:  POST /api/hf_analyze   |   POST /api/parse_hazard
        |
        v
  HazardSentimentAnalyzer (src/smartroute/hf_analyzer/analyzer.py)
        |
        +--[cache hit]---------------------> data/cache/hf_analysis_cache.json
        |
        +--[HF_TOKEN valid]----------------> Hugging Face InferenceClient
        |                                    - text_classification (sentiment)
        |                                    - zero_shot_classification (intent)
        |
        +--[missing token / HTTP error]----> Deterministic Vietnamese fallback
        v
  JSON response: { sentiment, intent, urgency_level, actionable, source }
        |
        v
  build_ui.py / smartroute_demo.html -> Live Urgency & Sentiment Badge
```

---

## Section 4: How to Run

```powershell
git checkout feat/hf-hazard-analyzer
pip install -r requirements.txt

# 1. Configure Hugging Face token (optional for fallback, required for live inference)
Copy-Item .env.example .env
# Edit .env and set HF_TOKEN=hf_...

# 2. Run CLI commands
python run_hf_analyzer.py check
python run_hf_analyzer.py models --task text-classification --search sentiment --limit 5
python run_hf_analyzer.py analyze "Đường Nguyễn Hữu Cảnh ngập sâu tới yên xe, chết máy rồi!"
python run_hf_analyzer.py batch

# 3. Run SmartRoute web visualizer & open http://localhost:5500/
python server.py

# 4. Run unit & integration tests + lint
python -m ruff check src/smartroute/hf_analyzer run_hf_analyzer.py tests/test_suite/test_hf_analyzer.py
python -m pytest tests/test_suite/test_hf_analyzer.py -v
```

---

## Section 5: Verification & Test Results

- **Lint (`ruff check`):** 0 errors on `src/smartroute/hf_analyzer`, `run_hf_analyzer.py`, `tests/test_suite/test_hf_analyzer.py`.
- **Unit & Integration Tests (`python -m pytest tests/test_suite/test_hf_analyzer.py -v`):** **9 passed** (plus **3 passed** in `test_verified_flood_routing.py`, confirming zero regression on existing server routing & hazard parsing):

| Test | What it verifies |
|---|---|
| `test_resolve_hf_token_reads_dotenv_and_ignores_placeholder` | `.env` loading via `python-dotenv` and ignoring template placeholder `hf_your_token_here` |
| `test_live_inference_and_cache_roundtrip` | Mocked `InferenceClient` response parsing (dataclass + dict formats), urgency scoring, and JSON cache reuse (`live_cache`) |
| `test_retry_on_429_and_fail_fast_on_401` | Retry loop on transient `429` rate limit vs immediate `HFClientError` without caching on `401 Unauthorized` |
| `test_hub_discovery` | Programmatic `HfApi.list_models` parsing into `HubModelSummary` |
| `test_auto_fallback_without_token_and_spam_filtering` | Seamless `offline_fallback` when token absent, `general weather complaint or spam` filtered as `actionable=False`, strict `mode="live"` error propagation |
| `test_batch_analysis_metrics` | Aggregate actionable count, critical/high count, and negative sentiment rate across mixed Vietnamese reports |
| `test_compute_urgency_rules` | Canonical mapping across `CRITICAL`, `HIGH`, `LOW` and clear-road updates |
| `test_cli_launcher_utf8_under_cp1252` | Subprocess CLI UTF-8 JSON output under Windows `PYTHONIOENCODING=cp1252` |
| `test_server_hf_analyze_and_parse_hazard_integration` | Live `ThreadingHTTPServer` integration test verifying `POST /api/hf_analyze` and `hf_analysis` attachment in `POST /api/parse_hazard` |

---

## Section 6: Limitations & Student Statement

### 6.1 Limitations
- **Token requirement for live inference:** While `HfApi.list_models` works unauthenticated, Hugging Face `InferenceClient` inference endpoints require a personal `HF_TOKEN` (free tier provides limited monthly credits). Without a token, `mode="auto"` transparently uses `offline_fallback`.
- **Zero-shot English labels on Vietnamese text:** `facebook/bart-large-mnli` is primarily trained on English/NLI pairs; switching `--zero-shot-model` to `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli` improves multilingual zero-shot accuracy at slightly higher latency.
- **No direct routing penalty yet:** Urgency levels inform travelers and operators on the UI without overriding crowd quorum or A* edge weights.

### 6.2 Student Statement
As the contributor for Lab 08 in Group 06 (SmartRoute), I designed and integrated the Hugging Face Inference API feature (`smartroute.hf_analyzer`) on top of our group's existing crowd hazard reporting pipeline. Rather than duplicating regex street extraction already built by our team, I focused on adding NLP sentiment, distress urgency scoring, and zero-shot spam filtering for citizen reports, exposed both through a standalone CLI (`run_hf_analyzer.py`) and live inside SmartRoute's `Báo sự cố` modal (`/api/hf_analyze` and `/api/parse_hazard`). I verified the Hugging Face Hub model metadata live, ensured resilient `429`/`503` retry and deterministic offline fallback behavior, ran the lint and test suites cleanly on Windows, and confirmed no secret tokens or personal emails are tracked in Git.
