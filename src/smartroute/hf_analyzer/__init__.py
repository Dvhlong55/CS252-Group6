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
