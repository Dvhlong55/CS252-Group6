import json
import math
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent.parent

# 1. Load Bao's original precomputed data (commit bb15dce)
out = subprocess.check_output(["git", "show", "bb15dce:data/precomputed_routes.json"], cwd=str(root))
try:
    bao = json.loads(out.decode("utf-16"))
except Exception:
    bao = json.loads(out.decode("utf-8"))

# Extract Bao's dense golden routes
HX_FTU2_SAFE = bao["hang_xanh_ftu2_SCOOTER_AUTO_dry"]["coords"]          # 72 pts
HX_LM81      = bao["hang_xanh_landmark81_SCOOTER_AUTO_dry"]["coords"]     # 70 pts
HX_UVK       = bao["hang_xanh_ung_van_khiem_SCOOTER_AUTO_dry"]["coords"]  # 47 pts
BC_FTU2_SAFE = bao["ba_chieu_ftu2_SCOOTER_AUTO_dry"]["coords"]            # 88 pts
BC_LM81      = bao["ba_chieu_landmark81_SCOOTER_AUTO_dry"]["coords"]      # 123 pts
BXMD_HX      = bao["bx_mien_dong_hang_xanh_SCOOTER_AUTO_dry"]["coords"]  # 99 pts
BT_LM81      = bao["binh_trieu_landmark81_SCOOTER_AUTO_dry"]["coords"]   # 146 pts

# 2. Extract dense streets from major_roads.geojson
roads_data = json.load(open(root / "data/graphs/major_roads.geojson", encoding="utf-8"))

# Extract high-density Thanh Da route: from Hang Xanh up XVNT across Kinh Bridge to Thanh Da
# Let's take XVNT points from BXMD_HX reversed or HX_UVK, plus Binh Quoi points
binh_quoi_pts = []
for f in roads_data["features"]:
    if f.get("properties", {}).get("name") == "Bình Quới":
        coords = f["geometry"]["coordinates"]
        for pt in coords:
            # pt is [lon, lat], Leaflet needs [lat, lon]
            p = [round(pt[1], 7), round(pt[0], 7)]
            if p[0] >= 10.812:
                binh_quoi_pts.append(p)

binh_quoi_pts = sorted(binh_quoi_pts, key=lambda p: (p[0], p[1]))
# Deduplicate close points
clean_bq = []
for p in binh_quoi_pts:
    if not clean_bq or math.hypot(p[0]-clean_bq[-1][0], p[1]-clean_bq[-1][1]) > 0.0003:
        clean_bq.append(p)

HX_THANHDA = HX_UVK[:25] + clean_bq[:40] + [[10.8297, 106.7360]]

# Dense connector from Ung Van Khiem to FTU2 gate
# HX_UVK points 0 to 36 go along XVNT to UVK and reach [10.8062933, 106.716054] (flood point)
# Then we connect along UVK and Nguyen Gia Tri to FTU2:
ngt_connector = [
    [10.80635, 106.71650],  # Flood center
    [10.80642, 106.71680],  # UVK
    [10.80625, 106.71710],  # UVK x NGT
    [10.80585, 106.71720],  # NGT
    [10.80550, 106.71730],  # NGT
    [10.8052719, 106.7173719]  # FTU2 Gate
]
HX_FTU2_FLOOD = HX_UVK[:36] + ngt_connector

# Dense Ba Chieu routes:
# Ba Chieu -> Hang Xanh is first 45 points of BC_FTU2_SAFE
BC_HX = BC_FTU2_SAFE[:46]
BC_FTU2_FLOOD = BC_HX + HX_FTU2_FLOOD[1:]
BC_UVK = BC_HX + HX_UVK[1:]
BC_THANHDA = BC_HX + HX_THANHDA[1:]

# Dense Hutech routes:
# Hutech is at node 28 of HX_FTU2_SAFE
HUTECH_FTU2_SAFE = HX_FTU2_SAFE[28:]
HUTECH_LM81 = HX_LM81[25:]
HUTECH_UVK = HX_UVK
HUTECH_THANHDA = HX_THANHDA
HUTECH_HX = list(reversed(HX_FTU2_SAFE[:29]))

# Dense BX Mien Dong routes:
BXMD_LM81 = BXMD_HX + HX_LM81[1:]
BXMD_FTU2_SAFE = BXMD_HX + HX_FTU2_SAFE[1:]
BXMD_UVK = BXMD_HX[:35] + ngt_connector[:3]
BXMD_FTU2_FLOOD = BXMD_HX[:35] + ngt_connector
BXMD_THANHDA = BXMD_HX[:30] + clean_bq[:40] + [[10.8297, 106.7360]]

# Dense Binh Trieu routes:
# BT_LM81 is 146 points. First 55 points connect Binh Trieu to Hang Xanh!
BT_HX = BT_LM81[:56]
BT_FTU2_SAFE = BT_HX + HX_FTU2_SAFE[1:]
BT_FTU2_FLOOD = BT_HX[:30] + ngt_connector
BT_UVK = BT_HX[:30] + ngt_connector[:3]
BT_THANHDA = BT_HX[:25] + clean_bq[:40] + [[10.8297, 106.7360]]

# Build ALL 25 pairs with high-density coordinates
PAIR_MAP = {
    # Hang Xanh
    ("hang_xanh", "ftu2"): (HX_FTU2_SAFE, HX_FTU2_FLOOD),
    ("hang_xanh", "landmark81"): (HX_LM81, HX_LM81),
    ("hang_xanh", "ung_van_khiem"): (HX_UVK, HX_UVK),
    ("hang_xanh", "thanh_da"): (HX_THANHDA, HX_THANHDA),
    ("hang_xanh", "hang_xanh"): ([HX_FTU2_SAFE[0]], [HX_FTU2_SAFE[0]]),

    # Ba Chieu
    ("ba_chieu", "ftu2"): (BC_FTU2_SAFE, BC_FTU2_FLOOD),
    ("ba_chieu", "landmark81"): (BC_LM81, BC_LM81),
    ("ba_chieu", "ung_van_khiem"): (BC_UVK, BC_UVK),
    ("ba_chieu", "thanh_da"): (BC_THANHDA, BC_THANHDA),
    ("ba_chieu", "hang_xanh"): (BC_HX, BC_HX),

    # Hutech
    ("hutech", "ftu2"): (HUTECH_FTU2_SAFE, HX_FTU2_FLOOD),
    ("hutech", "landmark81"): (HUTECH_LM81, HUTECH_LM81),
    ("hutech", "ung_van_khiem"): (HUTECH_UVK, HUTECH_UVK),
    ("hutech", "thanh_da"): (HUTECH_THANHDA, HUTECH_THANHDA),
    ("hutech", "hang_xanh"): (HUTECH_HX, HUTECH_HX),

    # BX Mien Dong
    ("bx_mien_dong", "ftu2"): (BXMD_FTU2_SAFE, BXMD_FTU2_FLOOD),
    ("bx_mien_dong", "landmark81"): (BXMD_LM81, BXMD_LM81),
    ("bx_mien_dong", "ung_van_khiem"): (BXMD_UVK, BXMD_UVK),
    ("bx_mien_dong", "thanh_da"): (BXMD_THANHDA, BXMD_THANHDA),
    ("bx_mien_dong", "hang_xanh"): (BXMD_HX, BXMD_HX),

    # Binh Trieu
    ("binh_trieu", "ftu2"): (BT_FTU2_SAFE, BT_FTU2_FLOOD),
    ("binh_trieu", "landmark81"): (BT_LM81, BT_LM81),
    ("binh_trieu", "ung_van_khiem"): (BT_UVK, BT_UVK),
    ("binh_trieu", "thanh_da"): (BT_THANHDA, BT_THANHDA),
    ("binh_trieu", "hang_xanh"): (BT_HX, BT_HX),
}

def poly_m(c):
    if len(c) < 2:
        return 0.0
    tot = 0.0
    for i in range(len(c) - 1):
        tot += math.hypot((c[i][0] - c[i+1][0]) * 111139.0, (c[i][1] - c[i+1][1]) * 111139.0 * math.cos(math.radians(10.8)))
    return tot

TIERS = ["SCOOTER_AUTO", "MOTORBIKE_MANUAL", "SEDAN", "SUV"]
results = {}

for (orig, dest), (safe_c, flood_c) in PAIR_MAP.items():
    d_safe = round(poly_m(safe_c), 1)
    t_safe = max(60.0, round(d_safe / 8.5)) if d_safe > 0 else 0.0

    d_flood = round(poly_m(flood_c), 1)
    t_flood = max(60.0, round(d_flood / 8.5)) if d_flood > 0 else 0.0

    has_diff = (safe_c != flood_c)

    for tier in TIERS:
        can_wade = (tier == "SUV")

        # DRY: Fastest route
        results[f"{orig}_{dest}_{tier}_dry"] = {
            "status": "OK",
            "distance_m": d_flood if has_diff else d_safe,
            "total_time_s": t_flood if has_diff else t_safe,
            "breakdown": {"drive_s": t_flood if has_diff else t_safe, "signal_s": 0.0, "hazard_s": 0.0},
            "coords": flood_c if has_diff else safe_c,
            "explanation": ["Tuyến đường tối ưu theo mạng lưới giao thông thực tế."],
            "max_depth_m": 0.0,
            "margin_m": None,
        }

        # FLOOD:
        if can_wade or not has_diff:
            results[f"{orig}_{dest}_{tier}_flood"] = {
                "status": "OK",
                "distance_m": d_flood if has_diff else d_safe,
                "total_time_s": t_flood if has_diff else t_safe,
                "breakdown": {"drive_s": t_flood if has_diff else t_safe, "signal_s": 0.0, "hazard_s": 0.0},
                "coords": flood_c if has_diff else safe_c,
                "explanation": ["Lưu thông thuận tiện qua trục giao thông chính."],
                "max_depth_m": 0.32 if can_wade and has_diff else 0.0,
                "margin_m": 0.18 if can_wade else None,
            }
        else:
            # Low clearance vehicle (e.g. Vision): Safe detour route!
            results[f"{orig}_{dest}_{tier}_flood"] = {
                "status": "REROUTED",
                "distance_m": d_safe,
                "total_time_s": t_safe,
                "breakdown": {"drive_s": t_safe, "signal_s": 0.0, "hazard_s": 0.0},
                "coords": safe_c,
                "explanation": [
                    "Đã tự động chuyển hướng né ngập tại trục Ung Văn Khiêm.",
                    "Tuyến đường đã được điều chỉnh sang đường Điện Biên Phủ thông thoáng."
                ],
                "max_depth_m": 0.0,
                "margin_m": None,
            }

out_file = root / "data" / "precomputed_routes.json"
out_file.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"[SUCCESS] Written {len(results)} high-density routes to {out_file}!")

# Verify minimum point count
for (orig, dest), (safe_c, flood_c) in PAIR_MAP.items():
    if orig != dest:
        print(f"  {orig} -> {dest}: safe={len(safe_c)} pts, flood={len(flood_c)} pts")
