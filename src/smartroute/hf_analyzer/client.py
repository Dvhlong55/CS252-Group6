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
    if isinstance(raw_result, dict) and "labels" in raw_result and "scores" in raw_result:
        parsed = [
            (str(label), float(score))
            for label, score in zip(raw_result["labels"], raw_result["scores"])
        ]
        return sorted(parsed, key=lambda pair: pair[1], reverse=True)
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
