# Lab 08 — Source Code Listing

**Student:** Đặng Thanh Toàn (MSSV: 25125090)  
**Course:** CS252 — Computational Thinking (CSC10014)  
**Branch:** `feat/hf-hazard-analyzer`

---

## `src/smartroute/hf_analyzer/__init__.py`

```python
"""SmartRoute Hugging Face Inference API hazard & feedback analyzer."""

from .analyzer import HazardSentimentAnalyzer, compute_urgency
from .client import HFClientError, HFInferenceClient, resolve_hf_token
from .models import (
    DEFAULT_SENTIMENT_MODEL,
    DEFAULT_ZERO_SHOT_MODEL,
    HAZARD_INTENT_LABELS,
    MULTILINGUAL_ZERO_SHOT_MODEL,
    BatchAnalysisSummary,
    HazardAnalysisResult,
    HubModelSummary,
    IntentScore,
    SentimentScore,
)

__all__ = [
    "BatchAnalysisSummary",
    "DEFAULT_SENTIMENT_MODEL",
    "DEFAULT_ZERO_SHOT_MODEL",
    "HAZARD_INTENT_LABELS",
    "HFClientError",
    "HFInferenceClient",
    "HazardAnalysisResult",
    "HazardSentimentAnalyzer",
    "HubModelSummary",
    "IntentScore",
    "MULTILINGUAL_ZERO_SHOT_MODEL",
    "SentimentScore",
    "compute_urgency",
    "resolve_hf_token",
]
```

## `src/smartroute/hf_analyzer/models.py`

```python
"""Data models and constants for SmartRoute Hugging Face Hazard Analyzer."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

DEFAULT_SENTIMENT_MODEL = "tabularisai/multilingual-sentiment-analysis"
DEFAULT_ZERO_SHOT_MODEL = "facebook/bart-large-mnli"
MULTILINGUAL_ZERO_SHOT_MODEL = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"

HAZARD_INTENT_LABELS: tuple[str, ...] = (
    "urgent road flood hazard",
    "traffic congestion or accident",
    "road clear or safe update",
    "general weather complaint or spam",
)


@dataclass(frozen=True)
class SentimentScore:
    """Single sentiment label and probability score."""

    label: str
    score: float

    def to_dict(self) -> dict[str, Any]:
        return {"label": self.label, "score": round(self.score, 4)}


@dataclass(frozen=True)
class IntentScore:
    """Zero-shot intent label and probability score."""

    label: str
    score: float

    def to_dict(self) -> dict[str, Any]:
        return {"label": self.label, "score": round(self.score, 4)}


@dataclass(frozen=True)
class HubModelSummary:
    """Metadata summary for a model returned by Hugging Face Hub search."""

    model_id: str
    downloads: int
    pipeline_tag: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "downloads": self.downloads,
            "pipeline_tag": self.pipeline_tag,
        }


@dataclass(frozen=True)
class HazardAnalysisResult:
    """Structured analysis output combining sentiment, intent, and urgency."""

    text: str
    sentiment_label: str
    sentiment_score: float
    sentiment_breakdown: list[SentimentScore] = field(default_factory=list)
    top_intent: str = ""
    intent_score: float = 0.0
    intent_breakdown: list[IntentScore] = field(default_factory=list)
    urgency_level: str = "LOW"
    actionable: bool = False
    source: str = "offline_fallback"
    models_used: dict[str, str] = field(default_factory=dict)
    notice: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "sentiment": {
                "label": self.sentiment_label,
                "score": round(self.sentiment_score, 4),
                "breakdown": [s.to_dict() for s in self.sentiment_breakdown],
            },
            "intent": {
                "top_label": self.top_intent,
                "score": round(self.intent_score, 4),
                "breakdown": [i.to_dict() for i in self.intent_breakdown],
            },
            "urgency_level": self.urgency_level,
            "actionable": self.actionable,
            "source": self.source,
            "models_used": dict(self.models_used),
            "notice": self.notice,
        }


@dataclass(frozen=True)
class BatchAnalysisSummary:
    """Aggregate statistics across a batch of citizen hazard reports."""

    total_reports: int
    actionable_count: int
    critical_or_high_count: int
    negative_sentiment_rate: float
    intent_counts: dict[str, int]
    results: list[HazardAnalysisResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_reports": self.total_reports,
            "actionable_count": self.actionable_count,
            "critical_or_high_count": self.critical_or_high_count,
            "negative_sentiment_rate": round(self.negative_sentiment_rate, 3),
            "intent_counts": dict(self.intent_counts),
            "results": [r.to_dict() for r in self.results],
        }
```

## `src/smartroute/hf_analyzer/client.py`

```python
"""Hugging Face Inference API & Hub client for SmartRoute.

Follows the official Hugging Face InferenceClient workflow:
- Reads `HF_TOKEN` from environment or `.env` (via python-dotenv).
- Calls `text_classification` and `zero_shot_classification` via `InferenceClient`.
- Searches models programmatically via `HfApi.list_models`.
- Retries transient rate-limit (429) or cold-start (503) responses.
- Caches verified live inference responses on disk (`data/cache/hf_analysis_cache.json`).
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .models import (
    DEFAULT_SENTIMENT_MODEL,
    DEFAULT_ZERO_SHOT_MODEL,
    HAZARD_INTENT_LABELS,
    HubModelSummary,
    IntentScore,
    SentimentScore,
)

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - optional fallback if dotenv missing
    def load_dotenv(*_args: Any, **_kwargs: Any) -> bool:
        return False


DEFAULT_CACHE_PATH = Path(__file__).resolve().parents[3] / "data" / "cache" / "hf_analysis_cache.json"


class HFClientError(RuntimeError):
    """Raised when a live Hugging Face Inference API call fails or cannot authenticate."""


def resolve_hf_token(explicit_token: str | None = None, env_path: Path | None = None) -> str | None:
    """Resolve HF_TOKEN from explicit parameter, environment, or .env file."""
    if explicit_token and explicit_token.strip():
        return explicit_token.strip()
    if env_path is not None and env_path.is_file():
        load_dotenv(dotenv_path=env_path, override=False)
    else:
        repo_env = Path(__file__).resolve().parents[3] / ".env"
        if repo_env.is_file():
            load_dotenv(dotenv_path=repo_env, override=False)
        else:
            load_dotenv(override=False)
    token = os.environ.get("HF_TOKEN", "").strip()
    if not token or token == "hf_your_token_here":
        return None
    return token


def _extract_label_score(item: Any) -> tuple[str, float]:
    """Normalize dict or InferenceClient dataclass element to (label, score)."""
    if isinstance(item, dict):
        return str(item.get("label", "")), float(item.get("score", 0.0))
    label = getattr(item, "label", "")
    score = getattr(item, "score", 0.0)
    return str(label), float(score)


def _normalize_scores(raw_result: Any) -> list[tuple[str, float]]:
    """Flatten nested Hugging Face classification outputs and sort descending."""
    if not raw_result:
        return []
    items = raw_result[0] if isinstance(raw_result, list) and raw_result and isinstance(raw_result[0], list) else raw_result
    parsed = [_extract_label_score(item) for item in items]
    return sorted(parsed, key=lambda pair: pair[1], reverse=True)


def _cache_key(task: str, model: str, text: str, labels: tuple[str, ...] = ()) -> str:
    payload = json.dumps({"task": task, "model": model, "text": text, "labels": list(labels)}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class HFInferenceClient:
    """Resilient wrapper around `huggingface_hub.InferenceClient` and `HfApi`."""

    def __init__(
        self,
        token: str | None = None,
        cache_path: Path | None = DEFAULT_CACHE_PATH,
        max_retries: int = 2,
        backoff_s: float = 2.0,
        client_factory: Callable[[str | None], Any] | None = None,
        hub_api_factory: Callable[[], Any] | None = None,
    ) -> None:
        self.token = resolve_hf_token(token)
        self.cache_path = cache_path
        self.max_retries = max(0, max_retries)
        self.backoff_s = max(0.0, backoff_s)
        self._client_factory = client_factory
        self._hub_api_factory = hub_api_factory

    @property
    def has_token(self) -> bool:
        return bool(self.token)

    def _get_inference_client(self) -> Any:
        if not self.token:
            raise HFClientError("HF_TOKEN is not configured. Add HF_TOKEN=hf_... to .env or environment.")
        if self._client_factory is not None:
            return self._client_factory(self.token)
        try:
            from huggingface_hub import InferenceClient
        except ImportError as exc:  # pragma: no cover
            raise HFClientError(f"huggingface_hub package is not installed: {exc}") from exc
        return InferenceClient(token=self.token)

    def _get_hub_api(self) -> Any:
        if self._hub_api_factory is not None:
            return self._hub_api_factory()
        try:
            from huggingface_hub import HfApi
        except ImportError as exc:  # pragma: no cover
            raise HFClientError(f"huggingface_hub package is not installed: {exc}") from exc
        return HfApi(token=self.token)

    def _call_with_retry(self, fn: Callable[[], Any]) -> Any:
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                return fn()
            except Exception as exc:
                last_exc = exc
                msg = str(exc)
                is_transient = any(code in msg.lower() for code in ("429", "503", "rate limit", "loading", "timeout"))
                is_auth_error = any(code in msg.lower() for code in ("401", "403", "unauthorized", "forbidden", "invalid token"))
                if is_auth_error or not is_transient or attempt >= self.max_retries:
                    break
                if self.backoff_s > 0:
                    time.sleep(self.backoff_s * (attempt + 1))
        raise HFClientError(f"Hugging Face API call failed: {last_exc}") from last_exc

    def read_cache(self, key: str) -> dict[str, Any] | None:
        if not self.cache_path or not self.cache_path.is_file():
            return None
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                entry = data.get(key)
                return entry if isinstance(entry, dict) else None
        except (OSError, json.JSONDecodeError):
            return None
        return None

    def write_cache(self, key: str, value: dict[str, Any]) -> None:
        if not self.cache_path:
            return
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        existing: dict[str, Any] = {}
        if self.cache_path.is_file():
            try:
                loaded = json.loads(self.cache_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    existing = loaded
            except (OSError, json.JSONDecodeError):
                existing = {}
        existing[key] = value
        self.cache_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")

    def classify_sentiment(
        self,
        text: str,
        model: str = DEFAULT_SENTIMENT_MODEL,
        use_cache: bool = True,
    ) -> tuple[list[SentimentScore], str]:
        """Run text classification using Hugging Face Inference API or cache."""
        key = _cache_key("sentiment", model, text)
        if use_cache:
            cached = self.read_cache(key)
            if cached and cached.get("scores"):
                scores = [SentimentScore(label=s["label"], score=float(s["score"])) for s in cached["scores"]]
                return scores, "live_cache"

        client = self._get_inference_client()
        raw = self._call_with_retry(lambda: client.text_classification(text, model=model))
        pairs = _normalize_scores(raw)
        if not pairs:
            raise HFClientError(f"Empty text_classification response from model {model}")
        scores = [SentimentScore(label=label, score=score) for label, score in pairs]
        if use_cache:
            self.write_cache(key, {
                "task": "text-classification",
                "model": model,
                "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "scores": [s.to_dict() for s in scores],
            })
        return scores, "huggingface_api"

    def classify_intent(
        self,
        text: str,
        candidate_labels: tuple[str, ...] | list[str] = HAZARD_INTENT_LABELS,
        model: str = DEFAULT_ZERO_SHOT_MODEL,
        use_cache: bool = True,
    ) -> tuple[list[IntentScore], str]:
        """Run zero-shot classification for hazard intent detection."""
        labels_tuple = tuple(candidate_labels)
        key = _cache_key("zero_shot", model, text, labels_tuple)
        if use_cache:
            cached = self.read_cache(key)
            if cached and cached.get("scores"):
                scores = [IntentScore(label=s["label"], score=float(s["score"])) for s in cached["scores"]]
                return scores, "live_cache"

        client = self._get_inference_client()
        raw = self._call_with_retry(
            lambda: client.zero_shot_classification(text, candidate_labels=list(labels_tuple), model=model)
        )
        pairs = _normalize_scores(raw)
        if not pairs:
            raise HFClientError(f"Empty zero_shot_classification response from model {model}")
        scores = [IntentScore(label=label, score=score) for label, score in pairs]
        if use_cache:
            self.write_cache(key, {
                "task": "zero-shot-classification",
                "model": model,
                "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "scores": [s.to_dict() for s in scores],
            })
        return scores, "huggingface_api"

    def discover_models(
        self,
        task: str = "text-classification",
        search: str = "sentiment",
        limit: int = 5,
    ) -> list[HubModelSummary]:
        """Query Hugging Face Hub API for top downloaded models matching filters."""
        api = self._get_hub_api()
        raw_models = self._call_with_retry(
            lambda: list(api.list_models(filter=task, search=search, sort="downloads", limit=limit))
        )
        return [
            HubModelSummary(
                model_id=str(getattr(m, "id", "")),
                downloads=int(getattr(m, "downloads", 0) or 0),
                pipeline_tag=getattr(m, "pipeline_tag", None),
            )
            for m in raw_models
        ]
```

## `src/smartroute/hf_analyzer/analyzer.py`

```python
"""Urgency, Sentiment & Intent Analyzer for SmartRoute citizen hazard reports."""

from __future__ import annotations

import unicodedata

from .client import HFClientError, HFInferenceClient
from .models import (
    DEFAULT_SENTIMENT_MODEL,
    DEFAULT_ZERO_SHOT_MODEL,
    HAZARD_INTENT_LABELS,
    BatchAnalysisSummary,
    HazardAnalysisResult,
    IntentScore,
    SentimentScore,
)


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def _offline_sentiment(text: str) -> list[SentimentScore]:
    norm = _strip_accents(text)
    critical_kw = ("chet may", "lut yen", "cuu", "te liet", "ngap sau", "khong qua duoc", "terrible", "emergency")
    neg_kw = ("ngap", "lut", "ket xe", "ket cung", "un tac", "un u", "o ga", "tai nan", "lo cot", "chan duong", "bad", "slow", "flood")
    pos_kw = ("thong thoang", "rut het", "an toan", "binh thuong", "tuyet voi", "tot", "clear", "safe", "great")

    if any(k in norm for k in critical_kw):
        return [
            SentimentScore("Very Negative", 0.72),
            SentimentScore("Negative", 0.21),
            SentimentScore("Neutral", 0.05),
            SentimentScore("Positive", 0.02),
        ]
    if any(k in norm for k in neg_kw):
        return [
            SentimentScore("Negative", 0.61),
            SentimentScore("Very Negative", 0.22),
            SentimentScore("Neutral", 0.13),
            SentimentScore("Positive", 0.04),
        ]
    if any(k in norm for k in pos_kw):
        return [
            SentimentScore("Positive", 0.68),
            SentimentScore("Very Positive", 0.18),
            SentimentScore("Neutral", 0.11),
            SentimentScore("Negative", 0.03),
        ]
    return [
        SentimentScore("Neutral", 0.58),
        SentimentScore("Negative", 0.24),
        SentimentScore("Positive", 0.18),
    ]


def _offline_intent(text: str) -> list[IntentScore]:
    norm = _strip_accents(text)
    flood_kw = ("ngap", "lut", "lu", "trieu cuong", "nuoc dang", "lut bo", "lut yen", "nua banh", "flood")
    traffic_kw = ("ket xe", "ket cung", "un tac", "un u", "nhich tung chut", "tac duong", "tai nan", "va cham", "o ga", "lo cot", "cong trinh", "accident", "traffic")
    clear_kw = ("thong thoang", "rut nuoc", "het ngap", "di binh thuong", "an toan", "clear", "safe")

    if any(k in norm for k in flood_kw):
        scores = [0.78, 0.14, 0.03, 0.05]
    elif any(k in norm for k in traffic_kw):
        scores = [0.16, 0.72, 0.04, 0.08]
    elif any(k in norm for k in clear_kw):
        scores = [0.05, 0.07, 0.80, 0.08]
    else:
        scores = [0.08, 0.09, 0.11, 0.72]

    pairs = sorted(zip(HAZARD_INTENT_LABELS, scores), key=lambda pair: pair[1], reverse=True)
    return [IntentScore(label=label, score=score) for label, score in pairs]


def compute_urgency(sentiment_label: str, top_intent: str, text: str) -> tuple[str, bool]:
    """Combine sentiment polarity, zero-shot intent, and lexical distress cues."""
    norm = _strip_accents(text)
    sentiment_lower = sentiment_label.lower()
    is_spam = top_intent == "general weather complaint or spam"
    is_clear = top_intent == "road clear or safe update"
    actionable = not is_spam

    if is_spam or is_clear:
        return "LOW", actionable

    severe_cues = ("chet may", "lut yen", "cuu", "ngap sau", "te liet", "khong the qua", "nguy hiem")
    if "very negative" in sentiment_lower or any(cue in norm for cue in severe_cues):
        return "CRITICAL", True
    if "negative" in sentiment_lower or top_intent == "urgent road flood hazard":
        return "HIGH", True
    return "MEDIUM", True


class HazardSentimentAnalyzer:
    """High-level analyzer integrating Hugging Face Inference API with offline fallback."""

    def __init__(
        self,
        client: HFInferenceClient | None = None,
        sentiment_model: str = DEFAULT_SENTIMENT_MODEL,
        zero_shot_model: str = DEFAULT_ZERO_SHOT_MODEL,
    ) -> None:
        self.client = client or HFInferenceClient()
        self.sentiment_model = sentiment_model
        self.zero_shot_model = zero_shot_model

    def analyze(
        self,
        text: str,
        mode: str = "auto",
        use_cache: bool = True,
    ) -> HazardAnalysisResult:
        """Analyze a Vietnamese/English traffic report for sentiment, intent, and urgency."""
        cleaned = (text or "").strip()
        if not cleaned:
            raise ValueError("Input report text must not be empty.")
        if mode not in ("auto", "live", "offline"):
            raise ValueError(f"Unsupported mode: {mode}")

        sentiments: list[SentimentScore]
        intents: list[IntentScore]
        source = "offline_fallback"
        notice = ""

        if mode == "offline":
            sentiments = _offline_sentiment(cleaned)
            intents = _offline_intent(cleaned)
            notice = "Offline lexical fallback requested (--mode offline)."
        else:
            try:
                sentiments, s_src = self.client.classify_sentiment(
                    cleaned, model=self.sentiment_model, use_cache=use_cache
                )
                intents, i_src = self.client.classify_intent(
                    cleaned, candidate_labels=HAZARD_INTENT_LABELS, model=self.zero_shot_model, use_cache=use_cache
                )
                source = "live_cache" if (s_src == "live_cache" and i_src == "live_cache") else "huggingface_api"
            except HFClientError as exc:
                if mode == "live":
                    raise
                sentiments = _offline_sentiment(cleaned)
                intents = _offline_intent(cleaned)
                source = "offline_fallback"
                notice = f"Live HF API unavailable ({exc}); used deterministic fallback."

        top_sentiment = sentiments[0]
        top_intent = intents[0]
        urgency, actionable = compute_urgency(top_sentiment.label, top_intent.label, cleaned)

        return HazardAnalysisResult(
            text=cleaned,
            sentiment_label=top_sentiment.label,
            sentiment_score=top_sentiment.score,
            sentiment_breakdown=sentiments,
            top_intent=top_intent.label,
            intent_score=top_intent.score,
            intent_breakdown=intents,
            urgency_level=urgency,
            actionable=actionable,
            source=source,
            models_used={
                "sentiment": self.sentiment_model,
                "zero_shot": self.zero_shot_model,
            },
            notice=notice,
        )

    def analyze_batch(
        self,
        texts: list[str],
        mode: str = "auto",
        use_cache: bool = True,
    ) -> BatchAnalysisSummary:
        """Analyze multiple reports and aggregate urgency/topic metrics."""
        results = [self.analyze(t, mode=mode, use_cache=use_cache) for t in texts if (t or "").strip()]
        total = len(results)
        actionable_count = sum(1 for r in results if r.actionable)
        critical_or_high = sum(1 for r in results if r.urgency_level in ("CRITICAL", "HIGH"))
        negative_count = sum(1 for r in results if "negative" in r.sentiment_label.lower())
        intent_counts: dict[str, int] = {}
        for r in results:
            intent_counts[r.top_intent] = intent_counts.get(r.top_intent, 0) + 1

        return BatchAnalysisSummary(
            total_reports=total,
            actionable_count=actionable_count,
            critical_or_high_count=critical_or_high,
            negative_sentiment_rate=(negative_count / total) if total else 0.0,
            intent_counts=intent_counts,
            results=results,
        )
```

## `src/smartroute/hf_analyzer/__main__.py`

```python
"""CLI entry point for SmartRoute Hugging Face API Hazard Analyzer."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analyzer import HazardSentimentAnalyzer
from .client import HFClientError, HFInferenceClient
from .models import DEFAULT_SENTIMENT_MODEL, DEFAULT_ZERO_SHOT_MODEL

SAMPLE_REPORTS = [
    "Đường Nguyễn Hữu Cảnh ngập sâu tới yên xe, xe chết máy hàng loạt!",
    "Ngã tư Hàng Xanh kẹt cứng do mưa lớn, xe nhích từng chút một.",
    "Đoạn Xô Viết Nghệ Tĩnh nước đã rút hết, đi lại thông thoáng bình thường rồi.",
    "Trời hôm nay mưa buồn quá chẳng muốn đi đâu cả.",
]


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            reconf(encoding="utf-8", errors="replace")


def _print_result(res_dict: dict) -> None:
    s = res_dict["sentiment"]
    intent = res_dict["intent"]
    print(f"Text       : {res_dict['text']}")
    print(f"Source     : {res_dict['source']}")
    print(f"Urgency    : {res_dict['urgency_level']} (actionable={res_dict['actionable']})")
    print(f"Sentiment  : {s['label']} (confidence={s['score']:.4f})")
    print(f"Top Intent : {intent['top_label']} (confidence={intent['score']:.4f})")
    if res_dict.get("notice"):
        print(f"Notice     : {res_dict['notice']}")


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdio()
    parser = argparse.ArgumentParser(
        prog="run_hf_analyzer.py",
        description="SmartRoute Hugging Face Inference API Hazard Analyzer",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("check", help="Check HF_TOKEN status and live Hugging Face Hub connectivity")

    p_models = sub.add_parser("models", help="Search Hugging Face Hub models via HfApi.list_models")
    p_models.add_argument("--task", default="text-classification", help="Pipeline task filter")
    p_models.add_argument("--search", default="sentiment", help="Search query")
    p_models.add_argument("--limit", type=int, default=5, help="Max models to return")

    p_analyze = sub.add_parser("analyze", help="Analyze sentiment, intent, and urgency of a report")
    p_analyze.add_argument("text", help="Vietnamese or English traffic/flood report text")
    p_analyze.add_argument("--mode", choices=["auto", "live", "offline"], default="auto")
    p_analyze.add_argument("--no-cache", action="store_true", help="Bypass JSON cache")
    p_analyze.add_argument("--json", action="store_true", help="Output raw JSON")
    p_analyze.add_argument("--sentiment-model", default=DEFAULT_SENTIMENT_MODEL)
    p_analyze.add_argument("--zero-shot-model", default=DEFAULT_ZERO_SHOT_MODEL)

    p_batch = sub.add_parser("batch", help="Analyze a sample batch of citizen reports")
    p_batch.add_argument("--mode", choices=["auto", "live", "offline"], default="auto")
    p_batch.add_argument("--file", type=Path, default=None, help="Optional text file (one report per line)")
    p_batch.add_argument("--json", action="store_true", help="Output raw JSON")

    args = parser.parse_args(argv)
    client = HFInferenceClient()

    if args.cmd == "check":
        print(f"HF_TOKEN configured : {client.has_token}")
        try:
            models = client.discover_models(task="text-classification", search="sentiment", limit=3)
            print(f"Hugging Face Hub    : CONNECTED (fetched {len(models)} models)")
            for m in models:
                print(f"  - {m.model_id} (downloads={m.downloads}, task={m.pipeline_tag})")
        except HFClientError as exc:
            print(f"Hugging Face Hub    : FAILED ({exc})", file=sys.stderr)
            return 2

        if not client.has_token:
            print("Inference API check : SKIPPED (set HF_TOKEN in .env to verify live inference)")
            return 0

        analyzer = HazardSentimentAnalyzer(client=client)
        try:
            res = analyzer.analyze("Đường Nguyễn Hữu Cảnh ngập sâu, xe chết máy hàng loạt!", mode="live", use_cache=False)
            print("Inference API check : PASSED (HTTP 200 live response)")
            _print_result(res.to_dict())
            return 0
        except HFClientError as exc:
            print(f"Inference API check : FAILED ({exc})", file=sys.stderr)
            return 2

    if args.cmd == "models":
        try:
            models = client.discover_models(task=args.task, search=args.search, limit=args.limit)
        except HFClientError as exc:
            print(f"HUB SEARCH FAILED: {exc}", file=sys.stderr)
            return 2
        print(f"Top {len(models)} Hugging Face Hub models (task={args.task}, search={args.search!r}):")
        for m in models:
            print(f"  {m.model_id} | downloads={m.downloads} | task={m.pipeline_tag}")
        return 0

    if args.cmd == "analyze":
        analyzer = HazardSentimentAnalyzer(
            client=client,
            sentiment_model=args.sentiment_model,
            zero_shot_model=args.zero_shot_model,
        )
        try:
            res = analyzer.analyze(args.text, mode=args.mode, use_cache=not args.no_cache)
        except (HFClientError, ValueError) as exc:
            print(f"ANALYZE FAILED: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
        else:
            _print_result(res.to_dict())
        return 0

    if args.cmd == "batch":
        texts = (
            [line.strip() for line in args.file.read_text(encoding="utf-8").splitlines() if line.strip()]
            if args.file
            else list(SAMPLE_REPORTS)
        )
        analyzer = HazardSentimentAnalyzer(client=client)
        try:
            summary = analyzer.analyze_batch(texts, mode=args.mode)
        except (HFClientError, ValueError) as exc:
            print(f"BATCH FAILED: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(summary.to_dict(), ensure_ascii=False, indent=2))
        else:
            print(
                f"Batch Summary: total={summary.total_reports}, "
                f"actionable={summary.actionable_count}, "
                f"critical_or_high={summary.critical_or_high_count}, "
                f"negative_rate={summary.negative_sentiment_rate:.1%}"
            )
            print("Intent counts:", summary.intent_counts)
            for item in summary.results:
                print("-" * 60)
                _print_result(item.to_dict())
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
```

## `run_hf_analyzer.py`

```python
"""Root launcher for SmartRoute Hugging Face Hazard Analyzer CLI (no PYTHONPATH needed)."""

from __future__ import annotations

import sys
from pathlib import Path


def _run() -> int:
    root = Path(__file__).resolve().parent
    src = str(root / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from smartroute.hf_analyzer.__main__ import main

    return main()


if __name__ == "__main__":
    raise SystemExit(_run())
```

## `tests/test_suite/test_hf_analyzer.py`

```python
"""Unit and integration tests for SmartRoute Hugging Face Hazard Analyzer."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.request import Request, urlopen

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
for p in (str(ROOT_DIR), str(ROOT_DIR / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

from smartroute.hf_analyzer.analyzer import (  # noqa: E402
    HazardSentimentAnalyzer,
    compute_urgency,
)
from smartroute.hf_analyzer.client import (  # noqa: E402
    HFClientError,
    HFInferenceClient,
    resolve_hf_token,
)
from smartroute.hf_analyzer.models import HAZARD_INTENT_LABELS  # noqa: E402


class _FakeInferenceSDK:
    """Mock of huggingface_hub.InferenceClient supporting fail-then-succeed."""

    def __init__(self, fail_times: int = 0, fail_msg: str = "429 rate limit") -> None:
        self.fail_times = fail_times
        self.fail_msg = fail_msg
        self.calls: list[tuple[str, str]] = []

    def text_classification(self, text: str, *, model: str | None = None):
        self.calls.append(("sentiment", model or ""))
        if self.fail_times > 0:
            self.fail_times -= 1
            raise RuntimeError(self.fail_msg)
        return [
            SimpleNamespace(label="Very Negative", score=0.71),
            SimpleNamespace(label="Negative", score=0.22),
            SimpleNamespace(label="Neutral", score=0.07),
        ]

    def zero_shot_classification(self, text: str, candidate_labels: list[str], *, model: str | None = None):
        self.calls.append(("zero_shot", model or ""))
        return [
            {"label": candidate_labels[0], "score": 0.84},
            {"label": candidate_labels[1], "score": 0.11},
            {"label": candidate_labels[2], "score": 0.03},
            {"label": candidate_labels[3], "score": 0.02},
        ]


class _FakeHubApi:
    def list_models(self, **_kwargs):
        return [
            SimpleNamespace(id="tabularisai/multilingual-sentiment-analysis", downloads=120000, pipeline_tag="text-classification"),
            SimpleNamespace(id="facebook/bart-large-mnli", downloads=950000, pipeline_tag="zero-shot-classification"),
        ]


def test_resolve_hf_token_reads_dotenv_and_ignores_placeholder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HF_TOKEN", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("HF_TOKEN=hf_your_token_here\n", encoding="utf-8")
    assert resolve_hf_token(env_path=env_file) is None

    monkeypatch.delenv("HF_TOKEN", raising=False)
    env_file.write_text("HF_TOKEN=hf_real_test_123456\n", encoding="utf-8")
    assert resolve_hf_token(env_path=env_file) == "hf_real_test_123456"


def test_live_inference_and_cache_roundtrip(tmp_path: Path) -> None:
    sdk = _FakeInferenceSDK()
    cache_file = tmp_path / "hf_cache.json"
    client = HFInferenceClient(
        token="hf_test_token",
        cache_path=cache_file,
        client_factory=lambda _t: sdk,
    )
    analyzer = HazardSentimentAnalyzer(client=client)

    res1 = analyzer.analyze("Đường Nguyễn Hữu Cảnh ngập sâu tới yên xe!", mode="live")
    assert res1.source == "huggingface_api"
    assert res1.sentiment_label == "Very Negative"
    assert res1.top_intent == HAZARD_INTENT_LABELS[0]
    assert res1.urgency_level == "CRITICAL"
    assert res1.actionable is True
    assert cache_file.is_file()
    assert len(sdk.calls) == 2

    # Second call should come from live_cache without hitting SDK again
    res2 = analyzer.analyze("Đường Nguyễn Hữu Cảnh ngập sâu tới yên xe!", mode="live")
    assert res2.source == "live_cache"
    assert len(sdk.calls) == 2


def test_retry_on_429_and_fail_fast_on_401(tmp_path: Path) -> None:
    sdk_retry = _FakeInferenceSDK(fail_times=2, fail_msg="HTTP 429 Too Many Requests")
    client_retry = HFInferenceClient(
        token="hf_test",
        cache_path=tmp_path / "c1.json",
        max_retries=2,
        backoff_s=0.0,
        client_factory=lambda _t: sdk_retry,
    )
    scores, src = client_retry.classify_sentiment("Ngập nặng", use_cache=False)
    assert src == "huggingface_api"
    assert scores[0].label == "Very Negative"
    assert len(sdk_retry.calls) == 3

    sdk_auth = _FakeInferenceSDK(fail_times=5, fail_msg="401 Unauthorized invalid token")
    client_auth = HFInferenceClient(
        token="hf_bad",
        cache_path=tmp_path / "c2.json",
        max_retries=2,
        backoff_s=0.0,
        client_factory=lambda _t: sdk_auth,
    )
    with pytest.raises(HFClientError, match="401 Unauthorized"):
        client_auth.classify_sentiment("Ngập nặng", use_cache=False)
    assert len(sdk_auth.calls) == 1
    assert not (tmp_path / "c2.json").exists()


def test_hub_discovery() -> None:
    client = HFInferenceClient(token=None, cache_path=None, hub_api_factory=_FakeHubApi)
    models = client.discover_models(limit=2)
    assert len(models) == 2
    assert models[0].model_id == "tabularisai/multilingual-sentiment-analysis"
    assert models[1].pipeline_tag == "zero-shot-classification"


def test_auto_fallback_without_token_and_spam_filtering(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HF_TOKEN", raising=False)
    client = HFInferenceClient(token="", cache_path=tmp_path / "empty_cache.json")
    analyzer = HazardSentimentAnalyzer(client=client)

    flood = analyzer.analyze("Ung Văn Khiêm ngập lút yên xe chết máy hết rồi!", mode="auto")
    assert flood.source == "offline_fallback"
    assert flood.urgency_level == "CRITICAL"
    assert flood.actionable is True

    spam = analyzer.analyze("Trời hôm nay mưa buồn quá chẳng muốn làm gì", mode="auto")
    assert spam.top_intent == "general weather complaint or spam"
    assert spam.actionable is False
    assert spam.urgency_level == "LOW"

    with pytest.raises(HFClientError):
        analyzer.analyze("Test strict live mode", mode="live")


def test_batch_analysis_metrics(tmp_path: Path) -> None:
    client = HFInferenceClient(token="", cache_path=tmp_path / "c.json")
    analyzer = HazardSentimentAnalyzer(client=client)
    summary = analyzer.analyze_batch([
        "Nguyễn Hữu Cảnh ngập sâu tới yên xe!",
        "Hàng Xanh kẹt xe nghiêm trọng",
        "Đoạn Điện Biên Phủ thông thoáng bình thường rồi",
        "Mưa hoài chán quá",
    ], mode="offline")
    assert summary.total_reports == 4
    assert summary.actionable_count == 3
    assert summary.critical_or_high_count == 2
    assert summary.negative_sentiment_rate == pytest.approx(0.5)


def test_compute_urgency_rules() -> None:
    assert compute_urgency("Very Negative", "urgent road flood hazard", "ngập quá") == ("CRITICAL", True)
    assert compute_urgency("Neutral", "road clear or safe update", "đường thông thoáng") == ("LOW", True)
    assert compute_urgency("Negative", "general weather complaint or spam", "mưa buồn") == ("LOW", False)


def test_cli_launcher_utf8_under_cp1252() -> None:
    root = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "cp1252"
    proc = subprocess.run(
        [sys.executable, str(root / "run_hf_analyzer.py"), "analyze", "Hầm chui Nguyễn Hữu Cảnh ngập sâu chết máy!", "--mode", "offline", "--json"],
        cwd=str(root),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=20,
        check=True,
    )
    payload = json.loads(proc.stdout)
    assert payload["urgency_level"] == "CRITICAL"
    assert payload["source"] == "offline_fallback"


def test_server_hf_analyze_and_parse_hazard_integration() -> None:
    import server as srv

    with ThreadingHTTPServer(("127.0.0.1", 0), srv.SmartRouteHandler) as httpd:
        worker = threading.Thread(target=httpd.serve_forever, daemon=True)
        worker.start()
        base = f"http://127.0.0.1:{httpd.server_port}"
        try:
            body = json.dumps({"text": "Ung Văn Khiêm ngập sâu 45cm chết máy rồi!", "mode": "offline"}).encode("utf-8")
            req = Request(f"{base}/api/hf_analyze", data=body, headers={"Content-Type": "application/json"})
            with urlopen(req, timeout=10) as resp:
                hf_data = json.load(resp)
            assert hf_data["status"] == "OK"
            assert hf_data["urgency_level"] == "CRITICAL"

            form = b"text=Ung+Van+Khiem+ngap+sau+35cm"
            req2 = Request(f"{base}/api/parse_hazard", data=form)
            with urlopen(req2, timeout=10) as resp2:
                parsed_data = json.load(resp2)
            assert "parsed" in parsed_data
            assert "hf_analysis" in parsed_data
            assert parsed_data["hf_analysis"]["actionable"] is True
        finally:
            httpd.shutdown()
            worker.join(timeout=5)
```

## `.env.example`

```text
# Hugging Face Access Token (Read permission)
# Create at: https://huggingface.co/settings/tokens
HF_TOKEN=hf_your_token_here
```

## Integration Diff (`server.py`, `build_ui.py`, `requirements.txt` vs `demo`)

```diff
diff --git a/build_ui.py b/build_ui.py
index 931a52b..945d0c9 100644
--- a/build_ui.py
+++ b/build_ui.py
@@ -1036,8 +1036,9 @@ html = """<!DOCTYPE html>
         </div>
 
         <!-- Text Input & Voice Transcript Area -->
-        <div style="display:flex;gap:8px;align-items:center;margin-top:8px">
+        <div style="display:flex;gap:8px;align-items:center;margin-top:8px;flex-wrap:wrap">
           <button type="button" class="chip" onclick="refreshGPS(true)">Dùng vị trí của tôi</button>
+          <button type="button" class="chip" onclick="previewHFAnalysis()" title="Phân tích mức độ khẩn cấp & ý định qua Hugging Face API">🤗 Phân tích HF AI</button>
           <span id="gpsStatus" role="status" style="font-size:12px"></span>
         </div>
         <div style="margin-top:10px;">
@@ -1048,6 +1049,7 @@ html = """<!DOCTYPE html>
         <div id="aiConsensusResult" style="display:none; margin-top:10px; padding:10px 12px; border-radius:10px; background:#f0fdf4; border:1px solid #86efac; font-size:0.8rem; color:#15803d; line-height:1.45;">
           <div id="aiParsedSummary"></div>
           <div id="p7DetailText" style="margin-top:4px; font-weight:600;"></div>
+          <div id="hfAnalysisBadge" style="display:none; margin-top:6px; padding-top:6px; border-top:1px dashed #86efac; font-size:0.75rem; color:#0f172a;"></div>
         </div>
       </div>
 
@@ -2353,6 +2355,7 @@ html = """<!DOCTYPE html>
           } else {
             p7Detail.innerHTML = `⏳ Đang chờ thêm tin báo xác thực đồng thuận tại khu vực này.`;
           }
+          renderHFAnalysisBadge(responseData.hf_analysis);
         }
       }
 
@@ -2403,7 +2406,78 @@ html = """<!DOCTYPE html>
       if (!silentQuickMode) {
         setTimeout(() => {
           closeHazardModal();
-        }, 1400);
+        }, 1800);
+      }
+    }
+
+    function renderHFAnalysisBadge(hf) {
+      const badge = document.getElementById('hfAnalysisBadge');
+      if (!badge) return;
+      if (!hf || !hf.sentiment) {
+        badge.style.display = 'none';
+        badge.textContent = '';
+        return;
+      }
+      badge.style.display = 'block';
+      badge.replaceChildren();
+
+      const header = document.createElement('div');
+      header.style.fontWeight = '700';
+      const urgColor = hf.urgency_level === 'CRITICAL' ? '#dc2626' : (hf.urgency_level === 'HIGH' ? '#d97706' : '#0f766e');
+      header.style.color = urgColor;
+      header.textContent = `🤗 Hugging Face AI: Mức độ ${hf.urgency_level} (${hf.actionable ? 'Tin có giá trị' : 'Tin nhiễu/than phiền'})`;
+
+      const detail = document.createElement('div');
+      detail.style.marginTop = '2px';
+      const sentPct = Math.round((hf.sentiment.score || 0) * 100);
+      const intentPct = Math.round(((hf.intent && hf.intent.score) || 0) * 100);
+      const intentLabel = (hf.intent && hf.intent.top_label) || 'n/a';
+      detail.textContent = `Cảm xúc: ${hf.sentiment.label} (${sentPct}%) • Ý định: ${intentLabel} (${intentPct}%) • Nguồn: ${hf.source}`;
+
+      badge.appendChild(header);
+      badge.appendChild(detail);
+    }
+
+    async function previewHFAnalysis() {
+      const input = document.getElementById('hazardReportInput');
+      const text = (input ? input.value : '').trim();
+      const resultCard = document.getElementById('aiConsensusResult');
+      const aiSummary = document.getElementById('aiParsedSummary');
+      const p7Detail = document.getElementById('p7DetailText');
+      if (!text) {
+        if (resultCard && aiSummary && p7Detail) {
+          resultCard.style.display = 'block';
+          aiSummary.textContent = 'Nhập nội dung báo cáo hoặc nhận xét để phân tích bằng Hugging Face API.';
+          p7Detail.textContent = '';
+          renderHFAnalysisBadge(null);
+        }
+        return;
+      }
+      if (resultCard && aiSummary && p7Detail) {
+        resultCard.style.display = 'block';
+        aiSummary.textContent = 'Đang phân tích văn bản qua Hugging Face Inference API...';
+        p7Detail.textContent = '';
+      }
+      try {
+        const resp = await fetch('/api/hf_analyze', {
+          method: 'POST',
+          headers: { 'Content-Type': 'application/json' },
+          body: JSON.stringify({ text })
+        });
+        const data = await resp.json();
+        if (data.status === 'OK') {
+          if (aiSummary && p7Detail) {
+            aiSummary.textContent = `Phân tích hoàn tất cho: "${data.text}"`;
+            p7Detail.textContent = data.notice ? `Ghi chú: ${data.notice}` : 'Kết nối Hugging Face Inference API thành công.';
+          }
+          renderHFAnalysisBadge(data);
+        } else if (aiSummary) {
+          aiSummary.textContent = `Lỗi phân tích HF: ${data.error || 'Unknown'}`;
+        }
+      } catch (e) {
+        if (aiSummary) {
+          aiSummary.textContent = 'Không kết nối được backend SmartRoute (hãy chạy python server.py).';
+        }
       }
     }
 
diff --git a/requirements.txt b/requirements.txt
index 266d178..fe7cbd9 100644
--- a/requirements.txt
+++ b/requirements.txt
@@ -18,3 +18,6 @@ types-PyYAML>=6.0
 types-networkx>=3.2
 earthengine-api>=1.5,<2
 utide>=0.3.1,<0.4
+huggingface_hub>=0.24
+python-dotenv>=1.0
+requests>=2.31
diff --git a/server.py b/server.py
index 589b81d..b4ec501 100644
--- a/server.py
+++ b/server.py
@@ -54,6 +54,15 @@ except Exception as e:
     print(f"[*] Note: LLMHazardParser fallback ({e})")
     PARSER = None
 
+# Import Dang Thanh Toan's Lab08 Hugging Face Hazard Sentiment & Intent Analyzer
+try:
+    from smartroute.hf_analyzer.analyzer import HazardSentimentAnalyzer
+    HF_ANALYZER = HazardSentimentAnalyzer()
+    print("[*] Hugging Face Hazard Analyzer loaded (token configured:", HF_ANALYZER.client.has_token, ")")
+except Exception as e:
+    print(f"[*] Note: HazardSentimentAnalyzer unavailable ({e})")
+    HF_ANALYZER = None
+
 # Optional router & flood calculation imports
 try:
     from smartroute.routing.api import default_graph, plan_route, Vehicle
@@ -167,6 +176,8 @@ class SmartRouteHandler(SimpleHTTPRequestHandler):
             self.handle_consensus_api(url.query)
         elif url.path == "/api/parse_hazard":
             self.handle_parse_hazard_api(url.query)
+        elif url.path == "/api/hf_analyze":
+            self.handle_hf_analyze_api(url.query)
         else:
             super().do_GET()
 
@@ -176,9 +187,41 @@ class SmartRouteHandler(SimpleHTTPRequestHandler):
         post_data = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else ""
         if url.path == "/api/parse_hazard":
             self.handle_parse_hazard_api(post_data)
+        elif url.path == "/api/hf_analyze":
+            self.handle_hf_analyze_api(post_data)
         else:
             self.send_error(404, "Endpoint not found")
 
+    def handle_hf_analyze_api(self, raw_payload: str):
+        """Analyze Vietnamese/English traffic or flood report via Hugging Face API."""
+        text = ""
+        mode = "auto"
+        stripped = (raw_payload or "").strip()
+        if stripped.startswith("{"):
+            try:
+                body = json.loads(stripped)
+                text = str(body.get("text", "")).strip()
+                mode = str(body.get("mode", "auto")).strip() or "auto"
+            except json.JSONDecodeError:
+                pass
+        else:
+            params = parse_qs(raw_payload)
+            text = params.get("text", [""])[0].strip()
+            mode = params.get("mode", ["auto"])[0].strip() or "auto"
+
+        if not text:
+            self.send_json_response({"status": "ERROR", "error": "Missing 'text' parameter"})
+            return
+        if HF_ANALYZER is None:
+            self.send_json_response({"status": "UNAVAILABLE", "error": "HF_ANALYZER not initialized"})
+            return
+        try:
+            res = HF_ANALYZER.analyze(text, mode=mode)
+            payload = {"status": "OK", **res.to_dict()}
+            self.send_json_response(payload)
+        except Exception as exc:
+            self.send_json_response({"status": "ERROR", "error": str(exc)})
+
     def handle_parse_hazard_api(self, query_string: str):
         params = parse_qs(query_string)
         text = params.get("text", [""])[0]
@@ -260,6 +303,13 @@ class SmartRouteHandler(SimpleHTTPRequestHandler):
         )
 
         committed, updated, pending_count, verified_count = ingest_report(rep)
+        hf_payload = None
+        if HF_ANALYZER is not None and (text or "").strip():
+            try:
+                hf_payload = HF_ANALYZER.analyze(text, mode="auto").to_dict()
+            except Exception:
+                hf_payload = None
+
         data = {
             "text": text,
             "parsed": {
@@ -276,6 +326,8 @@ class SmartRouteHandler(SimpleHTTPRequestHandler):
             "pending_count": pending_count,
             "verified_count": verified_count,
         }
+        if hf_payload is not None:
+            data["hf_analysis"] = hf_payload
         self.send_json_response(data)
 
     def handle_vehicles_api(self, query_string: str):
```
