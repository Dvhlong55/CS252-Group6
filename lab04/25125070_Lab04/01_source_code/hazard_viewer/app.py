"""Hazard Viewer: Interactive CLI and Demonstration Tool for M4 and M6."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Add project root to path
ROOT = Path(__file__).resolve().parents[4]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from smartroute.hazard_parser.consensus_adapter import ConsensusBridge
from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
from smartroute.hazard_parser.llm_extractor import LLMHazardParser
from smartroute.hazard_parser.spatial_matcher import SpatialHazardMatcher
from smartroute.hazard_parser.street_resolver import BinhThanhStreetResolver

from render import format_overlay_status, format_report_summary


class HazardViewerPipeline:
    """Encapsulates the end-to-end M4-M6 hazard processing pipeline."""

    def __init__(self) -> None:
        self.extractor = LLMHazardParser()
        self.resolver = BinhThanhStreetResolver()
        self.matcher = SpatialHazardMatcher(resolver=self.resolver)
        self.overlay = InMemoryDeltaOverlay()
        self.bridge = ConsensusBridge(overlay=self.overlay)

    def process_raw_report(self, text: str, t_report: float | None = None) -> dict:
        """Parse raw text, evaluate consensus, and register into overlay if verified."""
        now = t_report if t_report is not None else time.time()
        parsed = self.extractor.parse(text, timestamp=now)

        # Geocode if coordinates are missing
        if parsed.latitude is None or parsed.longitude is None:
            resolved = self.resolver.resolve_street(parsed.street_name)
            if resolved:
                parsed.latitude = resolved.latitude
                parsed.longitude = resolved.longitude
                parsed.edge_ids = list(resolved.edge_candidates)

        # Ingest through consensus bridge
        verified, processed_report = self.bridge.ingest_report(parsed)

        return {
            "parsed": processed_report,
            "verified": verified,
            "summary": format_report_summary(processed_report),
            "overlay_count": len(self.overlay),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="SmartRoute Hazard Viewer")
    parser.add_argument("--text", type=str, help="Raw Vietnamese hazard text")
    parser.add_argument("--demo", action="store_true", help="Run preset demonstration")
    args = parser.parse_args()

    pipeline = HazardViewerPipeline()

    if args.demo or not args.text:
        sample_reports = [
            "Nguyễn Hữu Cảnh ngập lút bánh xe đoạn The Manor, xe máy chết hàng loạt!",
            "Đoạn NHC ngập sâu tầm 50 phân gần chung cư Manor, né gấp nhé anh em tài xế.",
            "Ung Văn Khiêm ngập nửa bánh xe, xe máy qua lại khó khăn.",
        ]
        print("=== SMARTROUTE HAZARD VIEWER DEMONSTRATION ===")
        for i, text in enumerate(sample_reports, 1):
            print(f"\n--- [Report #{i}] ---")
            print(f"Raw Input: \"{text}\"")
            result = pipeline.process_raw_report(text)
            print(result["summary"])
            print(f"Consensus Status : {'VERIFIED & COMMITTED' if result['verified'] else 'PENDING (N < 2)'}")

        print("\n=== CURRENT OVERLAY STATUS ===")
        print(format_overlay_status(pipeline.overlay.all_active_hazards()))
    else:
        result = pipeline.process_raw_report(args.text)
        print(result["summary"])
        print(f"Status: {'VERIFIED' if result['verified'] else 'PENDING'}")


if __name__ == "__main__":
    main()
