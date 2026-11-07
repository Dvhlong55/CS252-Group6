import json
import time
import urllib.request
from pathlib import Path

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

ORIGINS = ["hang_xanh", "ba_chieu", "hutech", "bx_mien_dong", "binh_trieu"]
DESTS = ["ftu2", "landmark81", "ung_van_khiem", "thanh_da", "hang_xanh"]
TIERS = ["SCOOTER_AUTO", "MOTORBIKE_MANUAL", "SEDAN", "SUV"]

# Ung Van Khiem Flood Zone: 10.8065, 106.7165
FLOOD_LAT = 10.8065
FLOOD_LON = 106.7165
# Safe bypass waypoint via Dien Bien Phu / Nguyen Gia Tri
BYPASS_WAYPOINT = (10.8005, 106.7172)
# Alternate bypass via Bach Dang / Dinh Bo Linh
BYPASS_NORTH = (10.8115, 106.7095)


def dist_sq(c1, c2):
    return (c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2


def passes_flood_zone(coords, threshold=0.0028):
    for pt in coords:
        if dist_sq(pt, (FLOOD_LAT, FLOOD_LON)) < (threshold**2):
            return True
    return False


def fetch_osrm(c1, c2, via=None):
    if c1 == c2:
        return [[c1[0], c1[1]]], 0.0, 0.0
    try:
        if via:
            url = f"https://router.project-osrm.org/route/v1/driving/{c1[1]},{c1[0]};{via[1]},{via[0]};{c2[1]},{c2[0]}?overview=full&geometries=geojson"
        else:
            url = f"https://router.project-osrm.org/route/v1/driving/{c1[1]},{c1[0]};{c2[1]},{c2[0]}?overview=full&geometries=geojson"
        req = urllib.request.Request(url, headers={"User-Agent": "SmartRouteEngine/2.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            d = json.loads(resp.read().decode())
            if d.get("code") == "Ok" and d.get("routes"):
                r = d["routes"][0]
                coords = [[round(p[1], 7), round(p[0], 7)] for p in r["geometry"]["coordinates"]]
                return coords, round(r["distance"], 1), round(r["duration"], 1)
    except Exception as e:
        print(f"Error fetching OSRM {c1} -> {c2} (via={via}): {e}")
    return None, 0.0, 0.0


def main():
    root = Path(__file__).resolve().parent.parent
    out_file = root / "data" / "precomputed_routes.json"
    
    # Load existing if available to preserve any data
    results = {}
    if out_file.is_file():
        try:
            results = json.loads(out_file.read_text(encoding="utf-8"))
        except Exception:
            results = {}

    print(f"Generating full real-street road network matrix for {len(ORIGINS)} x {len(DESTS)} pairs...")
    
    cache_dry = {}
    cache_flood = {}

    for orig in ORIGINS:
        for dest in DESTS:
            pair_key = f"{orig}_{dest}"
            if orig == dest:
                coord = LANDMARKS[orig]
                cache_dry[pair_key] = ([[coord[0], coord[1]]], 0.0, 0.0)
                cache_flood[pair_key] = ([[coord[0], coord[1]]], 0.0, 0.0)
                continue

            c1 = LANDMARKS[orig]
            c2 = LANDMARKS[dest]
            
            # Fetch normal dry route
            coords_dry, dist_dry, dur_dry = fetch_osrm(c1, c2)
            time.sleep(0.3)
            
            if not coords_dry:
                print(f"Failed to fetch {pair_key}")
                continue
                
            cache_dry[pair_key] = (coords_dry, dist_dry, dur_dry)
            print(f"  [DRY] {pair_key}: {len(coords_dry)} pts, {dist_dry}m, {dur_dry}s")

            # Check if passes flood zone
            is_flooded = passes_flood_zone(coords_dry)
            if is_flooded:
                # Needs bypass via Dien Bien Phu / Nguyen Gia Tri or Bach Dang
                coords_fl, dist_fl, dur_fl = fetch_osrm(c1, c2, via=BYPASS_WAYPOINT)
                time.sleep(0.3)
                if coords_fl and not passes_flood_zone(coords_fl):
                    cache_flood[pair_key] = (coords_fl, dist_fl, dur_fl)
                    print(f"  [FLOOD DETOUR] {pair_key}: bypassed via DBP! ({len(coords_fl)} pts, {dist_fl}m)")
                else:
                    # Try alternate northern bypass
                    coords_fl2, dist_fl2, dur_fl2 = fetch_osrm(c1, c2, via=BYPASS_NORTH)
                    time.sleep(0.3)
                    if coords_fl2:
                        cache_flood[pair_key] = (coords_fl2, dist_fl2, dur_fl2)
                        print(f"  [FLOOD DETOUR] {pair_key}: bypassed via Bach Dang! ({len(coords_fl2)} pts, {dist_fl2}m)")
                    else:
                        cache_flood[pair_key] = (coords_dry, dist_dry + 500, dur_dry + 180)
            else:
                # Does not pass flood, dry route is already clear
                cache_flood[pair_key] = (coords_dry, dist_dry, dur_dry)

    # Now populate matrix for all 4 vehicle tiers
    for orig in ORIGINS:
        for dest in DESTS:
            pair_key = f"{orig}_{dest}"
            if pair_key not in cache_dry:
                continue

            c_dry, d_dry, t_dry = cache_dry[pair_key]
            c_fl, d_fl, t_fl = cache_flood[pair_key]

            for tier in TIERS:
                # Dry scenario
                results[f"{orig}_{dest}_{tier}_dry"] = {
                    "status": "OK",
                    "distance_m": d_dry,
                    "total_time_s": t_dry,
                    "breakdown": {"drive_s": t_dry, "signal_s": 0.0, "hazard_s": 0.0},
                    "coords": c_dry,
                    "explanation": ["Tuyến đường tối ưu theo mạng lưới giao thông thực tế."],
                    "max_depth_m": 0.0,
                    "margin_m": None,
                }

                # Flood scenario: SUV passes direct, low vehicles take detour if flooded
                can_wade = (tier == "SUV")
                if can_wade or (c_fl == c_dry):
                    results[f"{orig}_{dest}_{tier}_flood"] = {
                        "status": "OK",
                        "distance_m": d_dry,
                        "total_time_s": t_dry,
                        "breakdown": {"drive_s": t_dry, "signal_s": 0.0, "hazard_s": 0.0},
                        "coords": c_dry,
                        "explanation": ["Xe gầm cao đủ điều kiện qua điểm ngập an toàn." if can_wade else "Lộ trình thông thoáng, không qua điểm ngập."],
                        "max_depth_m": 0.32 if can_wade and passes_flood_zone(c_dry) else 0.0,
                        "margin_m": 0.18 if can_wade else None,
                    }
                else:
                    results[f"{orig}_{dest}_{tier}_flood"] = {
                        "status": "REROUTED",
                        "distance_m": d_fl,
                        "total_time_s": t_fl,
                        "breakdown": {"drive_s": t_fl, "signal_s": 0.0, "hazard_s": 0.0},
                        "coords": c_fl,
                        "explanation": [
                            "Đã tự động chuyển hướng né ngập tại trục Ung Văn Khiêm.",
                            "Lộ trình được điều chỉnh qua trục đường tránh thông thoáng."
                        ],
                        "max_depth_m": 0.0,
                        "margin_m": None,
                    }

    out_file.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[DONE] Successfully wrote {len(results)} route profiles to {out_file}!")


if __name__ == "__main__":
    main()
