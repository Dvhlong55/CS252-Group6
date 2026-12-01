"""Urgency, Sentiment & Intent Analyzer for SmartRoute citizen hazard reports."""

from __future__ import annotations

import re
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
    flood_kw = ("ngap", "lut", "trieu cuong", "nuoc dang", "lut bo", "lut yen", "nua banh", "flood")
    traffic_kw = ("ket xe", "ket cung", "un tac", "un u", "nhich tung chut", "tac duong", "tai nan", "va cham", "o ga", "lo cot", "cong trinh", "accident", "traffic")
    clear_kw = ("thong thoang", "rut nuoc", "het ngap", "di binh thuong", "an toan", "clear", "safe")

    has_clear = any(k in norm for k in clear_kw)
    has_flood = any(k in norm for k in flood_kw) or bool(re.search(r"\blu\b", norm))
    has_traffic = any(k in norm for k in traffic_kw)

    if has_clear:
        scores = [0.05, 0.07, 0.80, 0.08]
    elif has_flood:
        scores = [0.78, 0.14, 0.03, 0.05]
    elif has_traffic:
        scores = [0.16, 0.72, 0.04, 0.08]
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
