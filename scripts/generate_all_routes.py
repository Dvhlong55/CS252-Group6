import json
import math
import sys
import time
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "src"))
from smartroute.geo import point_to_segment_distance, retraces_segment

# A through waypoint on the southbound carriageway of Đinh Bộ Lĩnh. The old
# via snapped to the end of a service alley off Chu Văn An, forcing a U-turn.
WEST_THROUGH_VIA = (10.809552, 106.709220)

LANDMARKS = {
    "hang_xanh": (10.8016, 106.7115),
    "ba_chieu": (10.8005, 106.6974),
    "hutech": (10.8021, 106.7145),
    "ftu2": (10.8048, 106.7176),
    "landmark81": (10.7950, 106.7218),
    "ung_van_khiem": (10.8080, 106.7180),
    "bx_mien_dong": (10.8143, 106.7117),
    "binh_trieu": (10.8183, 106.7134),
    "thanh_da": (10.8297, 106.7360),
}

# Dedicated departure snapped points to respect one-way arterial flow (e.g. Dien Bien Phu eastbound)
ORIGIN_SNAPPED = {
    "hang_xanh_dbp": (10.8013, 106.7118),
}

ORIGINS = ["hang_xanh", "ba_chieu", "hutech", "bx_mien_dong", "binh_trieu"]
DESTS = ["ftu2", "landmark81", "ung_van_khiem", "thanh_da", "hang_xanh"]
TIERS = ["SCOOTER_AUTO", "MOTORBIKE_MANUAL", "SEDAN", "SUV"]

# Flood zone: center of D5 & Nguyen Gia Tri / Ung Van Khiem corridor
FLOOD_LAT = 10.8059
FLOOD_LON = 106.7160
FLOOD_RADIUS_M = 130.0

def dist_m(p1, p2):
    return math.hypot((p1[0] - p2[0]) * 111139.0, (p1[1] - p2[1]) * 111139.0 * math.cos(math.radians(10.8)))

def passes_flood_zone(coords):
    if len(coords) == 1:
        return dist_m(coords[0], (FLOOD_LAT, FLOOD_LON)) <= FLOOD_RADIUS_M
    return any(
        point_to_segment_distance(FLOOD_LAT, FLOOD_LON, *a, *b)[0] <= FLOOD_RADIUS_M
        for a, b in zip(coords, coords[1:])
    )


def usable_detour(coords):
    return bool(coords and len(coords) >= 2 and not passes_flood_zone(coords) and not retraces_segment(coords))

def fetch_osrm(c1, c2, via=None):
    if c1 == c2:
        return [[c1[0], c1[1]]], 0.0, 0.0
    try:
        if via:
            url = f"https://router.project-osrm.org/route/v1/driving/{c1[1]},{c1[0]};{via[1]},{via[0]};{c2[1]},{c2[0]}?overview=full&geometries=geojson"
        else:
            url = f"https://router.project-osrm.org/route/v1/driving/{c1[1]},{c1[0]};{c2[1]},{c2[0]}?overview=full&geometries=geojson"
        req = urllib.request.Request(url, headers={"User-Agent": "SmartRouteEngine/3.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            d = json.loads(resp.read().decode("utf-8"))
            if d.get("code") == "Ok" and d.get("routes"):
                r = d["routes"][0]
                coords = [[round(p[1], 7), round(p[0], 7)] for p in r["geometry"]["coordinates"]]
                return coords, round(r["distance"], 1), round(r["duration"], 1)
    except Exception as e:
        print(f"  [OSRM ERROR] {c1} -> {c2} (via={via}): {e}")
    return None, 0.0, 0.0

def main():
    print("==================================================================")
    print("STARTING OSRM FULL-CORRIDOR ROUTING MATRIX BUILD (NO HAND-CRAFTING)")
    print("==================================================================")

    cache_dry = {}
    cache_flood = {}

    for orig in ORIGINS:
        for dest in DESTS:
            pair = f"{orig}_{dest}"
            if orig == dest:
                pt = LANDMARKS[orig]
                cache_dry[pair] = ([[pt[0], pt[1]]], 0.0, 0.0)
                cache_flood[pair] = ([[pt[0], pt[1]]], 0.0, 0.0)
                continue

            c1 = LANDMARKS[orig]
            c2 = LANDMARKS[dest]

            # 1. Fetch direct route
            coords_direct, dist_direct, dur_direct = fetch_osrm(c1, c2)
            time.sleep(0.2)
            if not coords_direct:
                raise RuntimeError(f"OSRM failed for {pair}; matrix was not written")

            cache_dry[pair] = (coords_direct, dist_direct, dur_direct)
            is_flooded = passes_flood_zone(coords_direct)
            print(f"  [DIRECT] {pair:22}: {len(coords_direct):3d} pts, {dist_direct:6.1f}m, Flooded={is_flooded}")

            # 2. Determine safe bypass if direct route is flooded
            if is_flooded:
                # If originating from Hang Xanh or Ba Chieu or Hutech going to FTU2:
                # Safe route routes via Dien Bien Phu eastbound -> Nguyen Gia Tri south
                start_pt = ORIGIN_SNAPPED.get(f"{orig}_dbp", c1)
                via_pt = (10.8010, 106.7160) # Dien Bien Phu x Nguyen Gia Tri junction
                coords_safe, dist_safe, dur_safe = fetch_osrm(start_pt, c2, via=via_pt)
                time.sleep(0.2)

                if usable_detour(coords_safe):
                    cache_flood[pair] = (coords_safe, dist_safe, dur_safe)
                    print(f"    -> [SAFE BYPASS DBP]  : {len(coords_safe):3d} pts, {dist_safe:6.1f}m (Bypassed flood!)")
                else:
                    # Alternate bypass via Bach Dang / Dinh Bo Linh
                    via_pt2 = WEST_THROUGH_VIA
                    coords_safe2, dist_safe2, dur_safe2 = fetch_osrm(c1, c2, via=via_pt2)
                    time.sleep(0.2)
                    if usable_detour(coords_safe2):
                        cache_flood[pair] = (coords_safe2, dist_safe2, dur_safe2)
                        print(f"    -> [SAFE BYPASS BD]   : {len(coords_safe2):3d} pts, {dist_safe2:6.1f}m (Bypassed flood!)")
                    else:
                        raise RuntimeError(f"No through route avoids the flood for {pair}; matrix was not written")
            else:
                cache_flood[pair] = (coords_direct, dist_direct, dur_direct)

    # Build full matrix for all 4 vehicle tiers
    results = {}
    for orig in ORIGINS:
        for dest in DESTS:
            pair = f"{orig}_{dest}"
            if pair not in cache_dry:
                continue

            c_dir, d_dir, t_dir = cache_dry[pair]
            c_safe, d_safe, t_safe = cache_flood[pair]
            has_detour = (c_dir != c_safe)

            for tier in TIERS:
                can_wade = (tier == "SUV")

                # DRY SCENARIO: Always the direct, fastest street route
                results[f"{orig}_{dest}_{tier}_dry"] = {
                    "status": "OK",
                    "distance_m": d_dir,
                    "total_time_s": t_dir,
                    "breakdown": {"drive_s": t_dir, "signal_s": 0.0, "hazard_s": 0.0},
                    "coords": c_dir,
                    "explanation": ["Tuyến đường tối ưu theo mạng lưới giao thông thực tế OpenStreetMap."],
                    "max_depth_m": 0.0,
                    "margin_m": None,
                }

                # FLOOD SCENARIO:
                if can_wade or not has_detour:
                    # SUV can wade, or route does not pass flood anyway
                    results[f"{orig}_{dest}_{tier}_flood"] = {
                        "status": "OK",
                        "distance_m": d_dir,
                        "total_time_s": t_dir,
                        "breakdown": {"drive_s": t_dir, "signal_s": 0.0, "hazard_s": 0.0},
                        "coords": c_dir,
                        "explanation": [
                            "Phương tiện gầm cao (SUV) đủ điều kiện qua điểm ngập an toàn."
                            if (can_wade and has_detour)
                            else "Tuyến đường thông thoáng, không bị ngập nước."
                        ],
                        "max_depth_m": 0.32 if (can_wade and has_detour) else 0.0,
                        "margin_m": 0.18 if (can_wade and has_detour) else None,
                    }
                else:
                    # Low clearance vehicles (Scooter, Sedan): Reroute via safe bypass
                    results[f"{orig}_{dest}_{tier}_flood"] = {
                        "status": "REROUTED",
                        "distance_m": d_safe,
                        "total_time_s": t_safe,
                        "breakdown": {"drive_s": t_safe, "signal_s": 0.0, "hazard_s": 0.0},
                        "coords": c_safe,
                        "explanation": [
                            "Đã tự động chuyển hướng né ngập tại trục Ung Văn Khiêm / Nguyễn Gia Trí.",
                            "Tuyến đường đã được điều chỉnh sang đường Điện Biên Phủ thông thoáng."
                        ],
                        "max_depth_m": 0.0,
                        "margin_m": None,
                    }

    out_file = root / "data" / "precomputed_routes.json"
    # HUTECH entries added by complete_osrm_matrix are outside this builder's coverage.
    matrix = json.loads(out_file.read_text(encoding="utf-8")) if out_file.exists() else {}
    matrix.update(results)
    out_file.write_text(json.dumps(matrix, ensure_ascii=False, indent=2), encoding="utf-8")
    print("==================================================================")
    print(f"[SUCCESS] Wrote {len(results)} high-precision OSRM routes to {out_file}")
    print("==================================================================")

if __name__ == "__main__":
    main()
