"""Interactive terminal demo for Crowd Probability Filter & Vehicle Clearance Profiler.

Usage:
    py -3 -m smartroute.crowd_consensus.demo
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

# Ensure src in sys.path
_SRC = str(Path(__file__).resolve().parent.parent.parent)
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from smartroute.crowd_consensus.clearance import (
    VehicleDatabase,
    get_vehicle_clearance,
    load_user_vehicle_profile,
    save_user_vehicle_profile,
    sync_unlisted_queue,
)
from smartroute.crowd_consensus.filter import CrowdConsensusFilter, HazardReport


def demo_clearance() -> None:
    print("=" * 65)
    print("DEMO 1: VEHICLE CLEARANCE PROFILER & USER PERSISTENCE")
    print("=" * 65)
    db = VehicleDatabase()
    print(f"[*] Loaded catalog with {db.count} vehicle models across 5 categories.")

    # 1. Exact & Fuzzy Searches
    test_queries = ["Honda Vision", "vios", "sh 150", "cx5", "Ford Ranger", "VinFast VF 3"]
    for q in test_queries:
        prof = get_vehicle_clearance(q)
        print(f" -> Query '{q}': {prof.display_name} | Tier: {prof.tier} | H_safe: {prof.h_safe_m * 100:.0f} cm")

    # 2. Unlisted vehicle handling
    print("\n[*] Simulating unlisted vehicle handling:")
    unknown = "Xe Tai Thaco Towner"
    prof_unknown = get_vehicle_clearance(unknown, fallback_tier="SUV", queue_path="demo_unlisted_queue.json")
    print(f" -> Unlisted '{unknown}': Assigned fallback tier '{prof_unknown.tier}' | H_safe: {prof_unknown.h_safe_m * 100:.0f} cm")
    print(" -> Vehicle queued into 'demo_unlisted_queue.json' for server dataset self-learning.")

    sync_res = sync_unlisted_queue(queue_path="demo_unlisted_queue.json")
    print(f" -> Outbox sync result: {sync_res['status']} ({sync_res.get('synced_count', 0)} vehicles sent to server).")
    if Path("demo_unlisted_queue.json").exists():
        Path("demo_unlisted_queue.json").unlink()

    # 3. User profile persistence
    print("\n[*] Simulating user profile persistence:")
    user_veh = get_vehicle_clearance("Honda Lead 125")
    save_user_vehicle_profile(user_veh, filepath="demo_user_profile.json")
    print(f" -> User vehicle saved: {user_veh.display_name}")

    loaded = load_user_vehicle_profile(filepath="demo_user_profile.json")
    if loaded:
        print(f" -> Re-opened app: default vehicle auto-loaded: {loaded.display_name} (H_safe = {loaded.h_safe_m * 100:.0f} cm)")
    if Path("demo_user_profile.json").exists():
        Path("demo_user_profile.json").unlink()


def demo_consensus() -> None:
    print("\n" + "=" * 65)
    print("DEMO 2: P7 CROWD SPATIOTEMPORAL CONSENSUS NOISE FILTER")
    print("=" * 65)

    cf = CrowdConsensusFilter(quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0)
    pending_pool: list[HazardReport] = []
    verified_pool: list[HazardReport] = []

    print("[*] Scenario: Citizen flood report arrives on Ung Văn Khiêm...")
    rep1 = {
        "street": "Ung Văn Khiêm",
        "depth_cm": 25.0,  # 25cm
        "coordinates": [10.80620, 106.71650],
        "timestamp": 1000.0,
        "confidence": 0.80,
    }
    committed1, res1 = cf.ingest_report(rep1, pending_pool, verified_pool)
    print(f" -> Report 1 (Citizen): Verified={committed1} | Conf={res1.consensus_probability:.2f} | Status={'[COMMITTED]' if committed1 else '[PENDING - AWAITING QUORUM]'}")

    print("\n[*] Report 2 arrives 60s later, ~25m away (corroborating)...")
    rep2 = {
        "street": "Ung Văn Khiêm",
        "depth_cm": 30.0,  # 30cm
        "coordinates": [10.80630, 106.71660],
        "timestamp": 1060.0,
        "confidence": 0.85,
    }
    committed2, res2 = cf.ingest_report(rep2, pending_pool, verified_pool)
    print(f" -> Report 2 (Citizen): Verified={committed2} | Joint Prob={res2.consensus_probability:.2f} | Agg Depth={res2.depth_m * 100:.0f} cm | Status={'[COMMITTED TO ROUTING OVERLAY]' if committed2 else '[PENDING]'}")

    print("\n[*] Report 3 arrives on same street name, but > 1 km away (separate incident)...")
    rep3 = {
        "street": "Ung Văn Khiêm",
        "depth_cm": 20.0,
        "coordinates": [10.79500, 106.70500],
        "timestamp": 1100.0,
        "confidence": 0.75,
    }
    committed3, res3 = cf.ingest_report(rep3, pending_pool, verified_pool)
    print(f" -> Report 3 (Distant): Verified={committed3} | Conf={res3.consensus_probability:.2f} | Status={'[COMMITTED]' if committed3 else '[PENDING - DISTANCE > 50M]'}")

    print("\n[*] Official broadcast bulletin arrives from Traffic Police / CSGT...")
    rep_official = {
        "street": "Nguyễn Hữu Cảnh",
        "depth_cm": 45.0,
        "is_official_bulletin": True,
        "timestamp": 1120.0,
    }
    committed_off, res_off = cf.ingest_report(rep_official, pending_pool, verified_pool)
    print(f" -> Official Bulletin: Verified={committed_off} | Prob={res_off.consensus_probability:.2f} | Status={'[BYPASS QUORUM - COMMITTED]' if committed_off else '[PENDING]'}")


if __name__ == "__main__":
    demo_clearance()
    demo_consensus()
