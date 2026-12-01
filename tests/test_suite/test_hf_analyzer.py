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
