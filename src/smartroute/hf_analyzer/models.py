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
