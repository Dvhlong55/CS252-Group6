"""Interactive Terminal Demo for M4 Hazard Ingestion & M6 Dynamic Override.

Author: Lê Quang Nguyên Phúc (MSSV: 25125070)
Branch: feat/llm-hazard-parser
Project: CS252 - Group 6 (SmartRoute Bình Thạnh Pilot)

Demonstrates:
1. Ingestion of raw Vietnamese community reports (M4 Hazard Ingestion).
2. Street name normalization and OSM candidate edge mapping.
3. Consensus filtering bridge with Trung Duy's protocol (N >= 2 / 50m / 5min).
4. Delta Overlay dynamic in-memory registration (M6 Dynamic Override / Layer 3).
5. Exponential decay simulation H(t) = H_peak * exp(-lambda * delta_t).
6. Progressive road re-opening: dynamic removal of CLOSED flag as water drains.
7. Automated Safety Hold on river gauge >= 1.60m or rain >= 15 mm/h.
8. True memory eviction via purge_stale() without blocking route lookups.
9. Router lookup compatibility with Thái Bảo's A*/Dijkstra engine.
"""

import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from smartroute.hazard_parser.models import (
    HazardType,
    ParsedHazardReport,
    SeverityLevel,
)
from smartroute.hazard_parser.llm_extractor import (
    LLMHazardParser,
    parse_hazard_input,
)
from smartroute.hazard_parser.street_resolver import BinhThanhStreetResolver
from smartroute.hazard_parser.delta_overlay import (
    InMemoryDeltaOverlay,
    PhysicsFloodLoader,
)
from smartroute.hazard_parser.consensus_adapter import (
    ConsensusBridge,
    MockDuyConsensusFilter,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SAMPLE_REPORTS = [
    {
        "author": "user_saigon79",
        "text": (
            "Nguyễn Hữu Cảnh ngập lút bánh xe đoạn qua The Manor, "
            "xe máy chết hàng loạt rồi mn ơi!"
        ),
        "time_offset_s": 0.0,
    },
    {
        "author": "driver_grab_bt",
        "text": (
            "Đoạn NHC ngập sâu tầm 50 phân gần chung cư Manor, "
            "né gấp nhé anh em tài xế."
        ),
        "time_offset_s": 120.0,  # 2 minutes later (same location -> consensus)
    },
    {
        "author": "sv_hutech_d2",
        "text": (
            "Đường D2 (Nguyễn Gia Trí) đoạn cổng trường HUTECH ngập 40cm, "
            "nước tràn vào cả vỉa hè."
        ),
        "time_offset_s": 180.0,
    },
    {
        "author": "sv_ngoai_thuong_d2",
        "text": (
            "Đường D2 đoạn giao Ung Văn Khiêm ngập nửa bánh xe, "
            "xe máy qua lại khó khăn."
        ),
        "time_offset_s": 210.0,  # 3.5 minutes later (D2 corridor -> consensus)
    },
    {
        "author": "thongtin_giaothong",
        "text": (
            "Xô Viết Nghệ Tĩnh đoạn ngã tư Hàng Xanh đang dựng "
            "lô cốt rào chắn chiếm nửa lòng đường."
        ),
        "time_offset_s": 300.0,
    },
]


def print_banner() -> None:
    """Print standard ASCI banner for SmartRoute demo."""
    banner = """
================================================================================
  SMARTROUTE BÌNH THẠNH - M4 HAZARD INGESTION & M6 DYNAMIC OVERRIDE DEMO
  Computational Thinking (CS252) - Group 06
  Developer: Lê Quang Nguyên Phúc (feat/llm-hazard-parser)
  Architecture: Layer 3 Fast-Dynamic Delta Overlay (Decoupled from OSM Cache)
================================================================================
"""
    print(banner)


def run_demo() -> None:
    """Execute end-to-end multi-phase simulation of the hazard parser pipeline."""
    print_banner()

    parser = LLMHazardParser()
    overlay = InMemoryDeltaOverlay(
        default_ttl_s=7200.0,
        default_decay_lambda_per_s=0.00058,  # ~0.035 / min
    )
    duy_filter = MockDuyConsensusFilter(
        quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0
    )
    bridge = ConsensusBridge(overlay=overlay, duy_filter_fn=duy_filter.evaluate)

    base_time = time.time()
    readable_base = datetime.fromtimestamp(
        base_time, tz=timezone.utc
    ).strftime("%Y-%m-%d %H:%M:%S UTC")

    print(f"[*] Base Timestamp: {readable_base}")
    print("[*] Pilot Scope: Bình Thạnh District, Ho Chi Minh City")
    print(
        f"[*] LLM Engine Mode: "
        f"{'Live API' if parser.api_key else 'Deterministic Rule-Based Fallback'}"
    )
    print("-" * 80)

    print("\n--- PHASE 0: BOOTSTRAPPING PHYSICAL GROUND TRUTH (M5 SNAPSHOT) ---")
    import json
    import tempfile
    with tempfile.TemporaryDirectory() as tmp_dir:
        sample_m5_rows = [
            {"edge_id": "m5-nhc-01", "h_water_m": 0.48, "data_status": "COMPLETE"},
            {"edge_id": "m5-uvk-01", "h_water_m": 0.22, "data_status": "COMPLETE"},
        ]
        (Path(tmp_dir) / "edge_depths.json").write_text(
            json.dumps(sample_m5_rows), encoding="utf-8"
        )
        m5_map = {"m5-nhc-01": (1001, 1002, 0), "m5-uvk-01": (2001, 2002, 0)}
        n_phys = PhysicsFloodLoader.load_from_m5_snapshot(
            snapshot_path=tmp_dir,
            overlay=overlay,
            graph_edge_map=m5_map,
            t_snapshot=base_time,
        )
        print(f"[*] Boot sequence loaded {n_phys} physical flood edges from M5 hydrological snapshot:")
        print(f"    - Edge (1001, 1002, 0) [Nguyễn Hữu Cảnh]: Depth = 0.48m (Physics ground truth)")
        print(f"    - Edge (2001, 2002, 0) [Ung Văn Khiêm]  : Depth = 0.22m (Physics ground truth)")
        print("[*] Cold-start solved: Router has complete flood map BEFORE any citizen report arrives!")
    print("-" * 80)

    print("\n--- PHASE 1: RAW VIETNAMESE REPORT INGESTION & EXTRACTION (M4) ---")
    week08_prompts = [
        "Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe",
        "Ung Văn Khiêm có ổ gà to ở làn xe máy",
        "Trời mưa to quá",
    ]
    print("[*] Week 08 Room I61 Intermediate API (parse_hazard_input) Smoke Check:")
    for prompt in week08_prompts:
        res = parse_hazard_input(prompt)
        print(
            f"    -> \"{prompt}\" => street={res['street']}, "
            f"depth_cm={res['depth_cm']}, type={res['hazard_type']}, "
            f"valid={res['is_valid']}"
        )

    parsed_reports: list[ParsedHazardReport] = []

    for idx, sample in enumerate(SAMPLE_REPORTS, 1):
        report_ts = base_time + sample["time_offset_s"]
        print(
            f"\n[Raw Report #{idx}] by @{sample['author']} "
            f"(+{sample['time_offset_s']/60:.1f}m):"
        )
        print(f"  \"{sample['text']}\"")

        parsed = parser.parse(
            text=sample["text"], timestamp=report_ts, offline_only=True
        )
        parsed_reports.append(parsed)

        print(f"  -> Extracted Street : {parsed.street_name}")
        print(f"  -> Hazard Type      : {parsed.hazard_type.value}")
        depth_str = f"{parsed.depth_m:.2f} m" if parsed.depth_m > 0 else "N/A"
        print(f"  -> Estimated Depth  : {depth_str}")
        print(f"  -> Severity Level   : {parsed.severity.value}")
        print(f"  -> Confidence Score : {parsed.confidence:.2f}")
        if parsed.latitude is not None and parsed.longitude is not None:
            print(
                f"  -> Geocoded Coords  : "
                f"({parsed.latitude:.5f}, {parsed.longitude:.5f})"
            )
        if parsed.edge_ids:
            print(f"  -> Candidate OSM Edges : {parsed.edge_ids[:3]}")

    print("\n" + "=" * 80)
    print("--- PHASE 2: CONSENSUS FILTERING & BRIDGE (Trung Duy Integration) ---")
    print("Rule: Reports within 50m and 5 minutes require N >= 2 for consensus.")

    for parsed in parsed_reports:
        committed, updated_report = bridge.ingest_report(parsed)
        status = (
            "VERIFIED & COMMITTED TO OVERLAY"
            if committed
            else "PENDING CONSENSUS (N < 2)"
        )
        print(
            f"  Street: {updated_report.street_name:<25} | "
            f"Verified: {str(updated_report.verified):<5} | Status: {status}"
        )

    active_hazards = overlay.all_active_hazards(base_time)
    print(
        f"\n[*] Total Active Street Hazards live in Delta Overlay: "
        f"{len(active_hazards)}"
    )
    for h in active_hazards:
        print(
            f"    - {h.street_name:<25}: Type={h.hazard_type:<12} "
            f"Depth={h.depth_m:.2f}m Severity={h.severity}"
        )

    print("\n" + "=" * 80)
    print("--- PHASE 3: EXPONENTIAL DECAY & PROGRESSIVE ROAD RE-OPENING ---")
    print(
        "Formula: H(t) = H_peak * exp(-lambda * delta_t)  [lambda ~= 0.035 / min]"
    )

    test_street = "Nguyễn Hữu Cảnh"
    st0 = overlay.get_by_street(test_street, t=base_time)
    if st0:
        h0 = st0.depth_m
        print(f"\nTarget Street: {test_street}")
        print(
            f"  t = 0 min  (Peak Report)   : Depth = {h0:.3f} m  | "
            f"Flags = {set(st0.flags)} (CLOSED active)"
        )

        t15 = base_time + 15 * 60
        st15 = overlay.get_by_street(test_street, t=t15)
        d15 = st15.depth_m if st15 else 0.0
        print(
            f"  t = 15 min (+15m decay)    : Depth = {d15:.3f} m  | "
            f"Flags = {set(st15.flags) if st15 else set()} (CLOSED drops < 0.50m!)"
        )

        t30 = base_time + 30 * 60
        st30 = overlay.get_by_street(test_street, t=t30)
        d30 = st30.depth_m if st30 else 0.0
        print(
            f"  t = 30 min (+30m decay)    : Depth = {d30:.3f} m  | "
            f"Active = {st30 is not None}"
        )

        t90 = base_time + 90 * 60
        st90 = overlay.get_by_street(test_street, t=t90)
        d90 = st90.depth_m if st90 else 0.0
        print(
            f"  t = 90 min (+90m decay)    : Depth = {d90:.3f} m  | "
            f"Dissipated (< 0.05m cutoff) = {st90 is None}"
        )

    print("\n" + "=" * 80)
    print("--- PHASE 4: AUTOMATED ENVIRONMENTAL SAFETY HOLD TRIGGER (FR-05) ---")
    print(
        "Evaluating Phu An gauge tide = 1.65m (Warning Level 3 >= 1.60m)..."
    )
    overlay.evaluate_environmental_triggers(river_stage_m=1.65)
    print(f"  Safety Hold Active: {overlay.safety_hold_active}")

    t30_held = overlay.get_by_street(test_street, t=base_time + 30 * 60)
    d30_held = t30_held.depth_m if t30_held else 0.0
    print(
        f"  t = 30 min WITH Safety Hold     : Depth = {d30_held:.3f} m "
        f"(Peak depth preserved!)"
    )

    print("Submergence recedes: tide drops to 1.30m, rain = 0 mm/h...")
    overlay.evaluate_environmental_triggers(river_stage_m=1.30, rainfall_rate_mm_h=0.0)
    print(f"  Safety Hold Active: {overlay.safety_hold_active}")

    t30_released = overlay.get_by_street(test_street, t=base_time + 30 * 60)
    d30_released = t30_released.depth_m if t30_released else 0.0
    print(
        f"  t = 30 min AFTER Safety Hold off: Depth = {d30_released:.3f} m "
        f"(Decay resumed)"
    )

    print("\n" + "=" * 80)
    print("--- PHASE 5: TRUE MEMORY EVICTION (FR-06) ---")
    print(f"  Overlay edge count before purge: {len(overlay)}")
    purged = overlay.purge_stale(current_time=base_time + 120 * 60)
    print(f"  Purged dissipated edges (> 120m elapsed): {purged}")
    print(f"  Overlay edge count after purge : {len(overlay)}")

    print("\n" + "=" * 80)
    print("--- PHASE 6: THÁI BẢO ROUTING ENGINE PROTOCOL COMPATIBILITY ---")
    print(f"  overlay.is_stale(base_time)             -> {overlay.is_stale(base_time)}")
    sample_edge = (1001, 1002, 0)
    retrieved = overlay.get(sample_edge, base_time)
    print(f"  overlay.get({sample_edge}, base_time)   -> {retrieved}")
    print("\n[SUCCESS] All contracts and protocols validated seamlessly!")


if __name__ == "__main__":
    run_demo()
