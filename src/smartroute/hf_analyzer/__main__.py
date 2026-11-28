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
