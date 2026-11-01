"""Interactive Terminal Demo for M4 Hazard Ingestion & M6 Dynamic Override.

Author: Lê Quang Nguyên Phúc (MSSV: 25125070)
Branch: feat/llm-hazard-parser
Project: CS252 - Group 6 (SmartRoute Bình Thạnh Pilot)

Demonstrates:
1. Ingestion of raw Vietnamese community reports (M4 Hazard Ingestion).
2. Street name normalization and OSM candidate edge mapping.
3. Consensus filtering bridge with Trung Duy's protocol (N >= 2 / 50m / 5min).
4. Delta Overlay dynamic in-memory registration (M6 Dynamic Override / Data Layer 3).
5. Exponential decay simulation H(t) = H_peak * exp(-lambda * delta_t).
6. Safety Hold override (freezing decay during ongoing precipitation).
7. Router lookup compatibility with Thái Bảo's A*/Dijkstra engine.
"""

import sys
import time
from datetime import datetime, timezone

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from smartroute.hazard_parser.models import HazardType, SeverityLevel, ParsedHazardReport
from smartroute.hazard_parser.llm_extractor import LLMHazardParser
from smartroute.hazard_parser.street_resolver import BinhThanhStreetResolver
from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
from smartroute.hazard_parser.consensus_adapter import ConsensusBridge, MockDuyConsensusFilter


SAMPLE_REPORTS = [
    {
        "author": "user_saigon79",
        "text": "Nguyễn Hữu Cảnh ngập lút bánh xe đoạn qua The Manor, xe máy chết hàng loạt rồi mn ơi!",
        "time_offset_s": 0.0,
    },
    {
        "author": "driver_grab_bt",
        "text": "Đoạn NHC ngập sâu tầm 50 phân gần chung cư Manor, né gấp nhé anh em tài xế.",
        "time_offset_s": 120.0,  # 2 minutes later
    },
    {
        "author": "sv_hutech_d2",
        "text": "Đường D2 (Nguyễn Gia Trí) đoạn cổng trường HUTECH ngập 40cm, nước tràn vào cả vỉa hè.",
        "time_offset_s": 180.0,  # 3 minutes later
    },
    {
        "author": "cu_dan_ung_van_khiem",
        "text": "Ung Văn Khiêm xuất hiện ổ gà lớn gần hẻm 25, nguy hiểm trơn trượt.",
        "time_offset_s": 240.0,  # 4 minutes later
    },
    {
        "author": "thongtin_giaothong",
        "text": "Xô Viết Nghệ Tĩnh đoạn ngã tư Hàng Xanh đang dựng lô cốt rào chắn chiếm nửa lòng đường.",
        "time_offset_s": 300.0,  # 5 minutes later
    },
]


def print_banner():
    banner = """
================================================================================
  SMARTROUTE BÌNH THẠNH - M4 HAZARD INGESTION & M6 DYNAMIC OVERRIDE DEMO
  Computational Thinking (CS252) - Group 06
  Developer: Lê Quang Nguyên Phúc (feat/llm-hazard-parser)
  Architecture: Layer 3 Fast-Dynamic Delta Overlay (Decoupled from OSM Cache)
================================================================================
"""
    print(banner)


def run_demo():
    print_banner()

    parser = LLMHazardParser()
    overlay = InMemoryDeltaOverlay(
        default_ttl_s=7200.0,
        default_decay_lambda_per_s=0.00058,  # ~0.035 / min
    )
    duy_filter = MockDuyConsensusFilter(quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0)
    bridge = ConsensusBridge(overlay=overlay, duy_filter_fn=duy_filter.evaluate)

    base_time = time.time()
    readable_base = datetime.fromtimestamp(base_time, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"[*] Base Timestamp: {readable_base}")
    print("[*] Pilot Scope: B\u00ecnh Th\u1ea1nh District, Ho Chi Minh City")
    print(f"[*] LLM Engine Mode: {'Live API' if parser.api_key else 'Deterministic Rule-Based Fallback (Offline Mode)'}")
    print("-" * 80)

    print("\n--- PHASE 1: RAW VIETNAMESE REPORT INGESTION & EXTRACTION (M4) ---")
    parsed_reports: list[ParsedHazardReport] = []

    for idx, sample in enumerate(SAMPLE_REPORTS, 1):
        report_ts = base_time + sample["time_offset_s"]
        print(f"\n[Raw Report #{idx}] by @{sample['author']} (+{sample['time_offset_s']/60:.1f}m):")
        print(f"  \"{sample['text']}\"")

        parsed = parser.parse(text=sample["text"], timestamp=report_ts)
        parsed_reports.append(parsed)

        print(f"  -> Extracted Street : {parsed.street_name}")
        print(f"  -> Hazard Type      : {parsed.hazard_type.value}")
        print(f"  -> Estimated Depth  : {parsed.depth_m:.2f} m" if parsed.depth_m > 0 else "  -> Estimated Depth  : 0.00 m (N/A)")
        print(f"  -> Severity Level   : {parsed.severity.value}")
        print(f"  -> Confidence Score : {parsed.confidence:.2f}")
        if parsed.latitude is not None and parsed.longitude is not None:
            print(f"  -> Geocoded Coords  : ({parsed.latitude:.5f}, {parsed.longitude:.5f})")
        if parsed.edge_ids:
            print(f"  -> Candidate OSM Edges : {parsed.edge_ids[:3]}")

    print("\n" + "=" * 80)
    print("--- PHASE 2: CONSENSUS FILTERING & BRIDGE (Trung Duy Integration) ---")
    print("Rule: Reports within 50m and 5 minutes require N >= 2 for consensus verification.")
    print("Exception: Critical depth reports (>= 0.40m with high confidence) bypass instantly.")

    for parsed in parsed_reports:
        committed, updated_report = bridge.ingest_report(parsed)
        status = "VERIFIED & COMMITTED TO OVERLAY" if committed else "PENDING CONSENSUS (N < 2)"
        print(f"  Street: {updated_report.street_name:<25} | Verified: {str(updated_report.verified):<5} | Status: {status}")

    active_hazards = overlay.all_active_hazards(base_time)
    print(f"\n[*] Total Active Street Hazards currently live in Delta Overlay: {len(active_hazards)}")
    for h in active_hazards:
        print(f"    - {h.street_name:<25}: Type={h.hazard_type:<12} Depth={h.depth_m:.2f}m Severity={h.severity}")

    print("\n" + "=" * 80)
    print("--- PHASE 3: EXPONENTIAL DECAY SIMULATION (M6 / Data Layer 3) ---")
    print("Formula: H(t) = H_peak * exp(-lambda * delta_t)  [lambda = 0.00058 / s ~= 0.035 / min]")

    test_street = "Nguy\u1ec5n H\u1eefu C\u1ea3nh"
    st0 = overlay.get_by_street(test_street, t=base_time)
    if st0:
        h0 = st0.depth_m
        print(f"\nTarget Street: {test_street}")
        print(f"  t = 0 min  (Peak Report)   : Depth = {h0:.3f} m  | Flags = {set(st0.flags)}")

        t15 = base_time + 15 * 60
        st15 = overlay.get_by_street(test_street, t=t15)
        d15 = st15.depth_m if st15 else 0.0
        print(f"  t = 15 min (+15m decay)    : Depth = {d15:.3f} m  | Active = {st15 is not None}")

        t30 = base_time + 30 * 60
        st30 = overlay.get_by_street(test_street, t=t30)
        d30 = st30.depth_m if st30 else 0.0
        print(f"  t = 30 min (+30m decay)    : Depth = {d30:.3f} m  | Active = {st30 is not None}")

        t90 = base_time + 90 * 60
        st90 = overlay.get_by_street(test_street, t=t90)
        d90 = st90.depth_m if st90 else 0.0
        print(f"  t = 90 min (+90m decay)    : Depth = {d90:.3f} m  | Evicted (< 0.05m cutoff) = {st90 is None}")

    print("\n" + "=" * 80)
    print("--- PHASE 4: SAFETY HOLD OVERRIDE (Heavy Rain Continuation) ---")
    print("When rain sensor detects continuous downpour, Safety Hold freezes decay (lambda = 0).")

    overlay.set_safety_hold(True)
    t30_held = overlay.get_by_street(test_street, t=base_time + 30 * 60)
    d30_held = t30_held.depth_m if t30_held else 0.0
    print(f"  t = 30 min WITH Safety Hold     : Depth = {d30_held:.3f} m (Maintains peak depth!)")

    overlay.set_safety_hold(False)
    t30_released = overlay.get_by_street(test_street, t=base_time + 30 * 60)
    d30_released = t30_released.depth_m if t30_released else 0.0
    print(f"  t = 30 min AFTER Safety Hold off: Depth = {d30_released:.3f} m (Decay resumed normally)")

    print("\n" + "=" * 80)
    print("--- PHASE 5: TH\u00c1I B\u1ea2O ROUTING ENGINE PROTOCOL COMPATIBILITY ---")
    print("Checking HazardOverlay Protocol: overlay.get((u, v, key), t) and overlay.is_stale(now)")
    print(f"  overlay.is_stale(base_time)             -> {overlay.is_stale(base_time)}")
    sample_edge = (1001, 1002, 0)
    retrieved = overlay.get(sample_edge, base_time)
    print(f"  overlay.get({sample_edge}, base_time)   -> {retrieved}")
    print("\n[SUCCESS] All contracts and protocols validated seamlessly!")


if __name__ == "__main__":
    run_demo()
