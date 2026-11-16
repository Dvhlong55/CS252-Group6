"""Fill gaps in data/precomputed_routes.json for every origin/destination on the UI.

The OSRM matrix is the second layer of the routing fallback chain
(src/smartroute/routing/fallback.py). The original build covered destinations
ftu2 / landmark81 / ung_van_khiem / thanh_da / hang_xanh but not HUTECH, which the
UI offers, so those pairs used to collapse to a straight origin-destination line.

Only missing keys are fetched and added; existing entries are left untouched.
Needs network access to router.project-osrm.org once, at build time.

    python scripts/complete_osrm_matrix.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MATRIX = ROOT / "data" / "precomputed_routes.json"

UI_ORIGINS = ["hang_xanh", "ba_chieu", "bx_mien_dong", "binh_trieu"]
UI_DESTS = ["ftu2", "hutech", "landmark81", "ung_van_khiem", "thanh_da"]


def _builder():
    spec = importlib.util.spec_from_file_location(
        "generate_all_routes", ROOT / "scripts" / "generate_all_routes.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _entries(gen, orig: str, dest: str) -> dict[str, dict]:
    c1, c2 = gen.LANDMARKS[orig], gen.LANDMARKS[dest]
    direct, d_dir, t_dir = gen.fetch_osrm(c1, c2)
    if not direct:
        raise RuntimeError(f"OSRM failed for {orig}->{dest}")
    safe, d_safe, t_safe = direct, d_dir, t_dir
    if gen.passes_flood_zone(direct):
        for start, via in (
            (gen.ORIGIN_SNAPPED.get(f"{orig}_dbp", c1), (10.8010, 106.7160)),
            (c1, (10.8115, 106.7095)),
        ):
            cand, d_c, t_c = gen.fetch_osrm(start, c2, via=via)
            if cand and not gen.passes_flood_zone(cand):
                safe, d_safe, t_safe = cand, d_c, t_c
                break
    has_detour = safe is not direct
    out = {}
    for tier in gen.TIERS:
        out[f"{orig}_{dest}_{tier}_dry"] = {
            "status": "OK",
            "distance_m": d_dir,
            "total_time_s": t_dir,
            "breakdown": {"drive_s": t_dir, "signal_s": 0.0, "hazard_s": 0.0},
            "coords": direct,
            "explanation": ["Tuyến đường tối ưu theo mạng lưới giao thông thực tế OpenStreetMap."],
            "max_depth_m": 0.0,
            "margin_m": None,
        }
        wade = tier == "SUV" and gen.passes_flood_zone(direct)
        if tier == "SUV" or not has_detour:
            out[f"{orig}_{dest}_{tier}_flood"] = {
                "status": "OK",
                "distance_m": d_dir,
                "total_time_s": t_dir,
                "breakdown": {"drive_s": t_dir, "signal_s": 0.0, "hazard_s": 0.0},
                "coords": direct,
                "explanation": [
                    "Phương tiện gầm cao (SUV) đủ điều kiện qua điểm ngập an toàn."
                    if wade
                    else "Tuyến đường thông thoáng, không bị ngập nước."
                ],
                "max_depth_m": 0.32 if wade else 0.0,
                "margin_m": 0.18 if wade else None,
            }
        else:
            out[f"{orig}_{dest}_{tier}_flood"] = {
                "status": "REROUTED",
                "distance_m": d_safe,
                "total_time_s": t_safe,
                "breakdown": {"drive_s": t_safe, "signal_s": 0.0, "hazard_s": 0.0},
                "coords": safe,
                "explanation": [
                    "Đã tự động chuyển hướng né ngập tại trục Ung Văn Khiêm / Nguyễn Gia Trí."
                ],
                "max_depth_m": 0.0,
                "margin_m": None,
            }
    return out


def main() -> None:
    gen = _builder()
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    added = 0
    for orig in UI_ORIGINS:
        for dest in UI_DESTS:
            keys = [f"{orig}_{dest}_{t}_{s}" for t in gen.TIERS for s in ("dry", "flood")]
            if all(k in matrix for k in keys):
                continue
            for key, value in _entries(gen, orig, dest).items():
                if key not in matrix:
                    matrix[key] = value
                    added += 1
            print(f"filled {orig} -> {dest}")
    MATRIX.write_text(json.dumps(matrix, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"added {added} entries; matrix now has {len(matrix)}")


if __name__ == "__main__":
    main()
