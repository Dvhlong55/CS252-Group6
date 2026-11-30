import json
import math
from pathlib import Path

root = Path(__file__).resolve().parent.parent

# Base Landmarks
LANDMARKS = {
    "hang_xanh": [10.80160, 106.71155],
    "ba_chieu": [10.80050, 106.69740],
    "hutech": [10.80080, 106.71510],
    "ftu2": [10.80480, 106.71760],
    "landmark81": [10.79500, 106.72180],
    "ung_van_khiem": [10.80750, 106.71450],
    "bx_mien_dong": [10.81430, 106.71170],
    "binh_trieu": [10.81830, 106.71340],
    "thanh_da": [10.82970, 106.73600],
}

# 1. CORE AVENUE: Hàng Xanh -> FTU2 via Điện Biên Phủ & Nguyễn Gia Trí (Né ngập an toàn)
HX_FTU2_SAFE = [
    [10.80160, 106.71155], # Ngã tư Hàng Xanh (Điểm A)
    [10.80145, 106.71220], # Đại lộ Điện Biên Phủ
    [10.80130, 106.71320], # Đại lộ Điện Biên Phủ
    [10.80105, 106.71420], # Đại lộ Điện Biên Phủ
    [10.80080, 106.71510], # Trước cổng ĐH HUTECH
    [10.80055, 106.71590], # Đại lộ Điện Biên Phủ
    [10.80025, 106.71675], # Ngã tư Điện Biên Phủ x Nguyễn Gia Trí (D2)
    [10.80080, 106.71670], # Đường lớn Nguyễn Gia Trí (đường vàng)
    [10.80160, 106.71665], # Đường Nguyễn Gia Trí
    [10.80250, 106.71655], # Đường Nguyễn Gia Trí (qua cổng ĐH GTVT)
    [10.80340, 106.71648], # Đường Nguyễn Gia Trí
    [10.80420, 106.71640], # Ngã tư Nguyễn Gia Trí x Võ Oanh (chỗ đèn giao thông)
    [10.80425, 106.71690], # Rẽ phải vào đường Võ Oanh
    [10.80435, 106.71740], # Đường Võ Oanh
    [10.80480, 106.71760]  # Cổng trường ĐH Ngoại Thương CS2 (Điểm B)
]

# 2. CORE AVENUE: Hàng Xanh -> FTU2 via Xô Viết Nghệ Tĩnh & Ung Văn Khiêm (Đi qua vùng ngập 32 cm)
HX_FTU2_FLOOD = [
    [10.80160, 106.71155], # Ngã tư Hàng Xanh (Điểm A)
    [10.80280, 106.71150], # Đại lộ Xô Viết Nghệ Tĩnh
    [10.80400, 106.71152], # Xô Viết Nghệ Tĩnh
    [10.80550, 106.71160], # Xô Viết Nghệ Tĩnh
    [10.80680, 106.71170], # Xô Viết Nghệ Tĩnh (qua ngã ba D5)
    [10.80780, 106.71220], # Ngã năm Đài Liệt Sĩ
    [10.80790, 106.71300], # Rẽ vào đường Ung Văn Khiêm
    [10.80770, 106.71400], # Đường Ung Văn Khiêm
    [10.80730, 106.71500], # Đường Ung Văn Khiêm
    [10.80680, 106.71580], # Ung Văn Khiêm (bắt đầu vào vùng ngập)
    [10.80650, 106.71650], # Ung Văn Khiêm (TÂM NGẬP 32 CM)
    [10.80620, 106.71700], # Ung Văn Khiêm
    [10.80580, 106.71720], # Ngã ba Ung Văn Khiêm x Nguyễn Gia Trí
    [10.80520, 106.71735], # Nguyễn Gia Trí
    [10.80480, 106.71760]  # Cổng trường ĐH Ngoại Thương CS2 (Điểm B)
]

# 3. Ba Chieu -> Hang Xanh via Bạch Đằng:
BC_HX = [
    [10.80050, 106.69740], # Chợ Bà Chiểu
    [10.80100, 106.70100], # Bạch Đằng
    [10.80140, 106.70500], # Bạch Đằng
    [10.80180, 106.70900], # Bạch Đằng
    [10.80160, 106.71155]  # Ngã tư Hàng Xanh
]

# 4. Hang Xanh -> Landmark 81 via Điện Biên Phủ & Nguyễn Hữu Cảnh:
HX_LM81 = [
    [10.80160, 106.71155], # Hàng Xanh
    [10.80050, 106.71400], # Điện Biên Phủ
    [10.79900, 106.71700], # Điện Biên Phủ
    [10.79750, 106.71900], # Nguyễn Hữu Cảnh
    [10.79600, 106.72100], # Nguyễn Hữu Cảnh
    [10.79500, 106.72180]  # Landmark 81
]

# 5. Hang Xanh -> Ung Văn Khiêm:
HX_UVK = [
    [10.80160, 106.71155], # Hàng Xanh
    [10.80350, 106.71150], # Xô Viết Nghệ Tĩnh
    [10.80550, 106.71160], # Xô Viết Nghệ Tĩnh
    [10.80780, 106.71220], # Đài Liệt Sĩ
    [10.80790, 106.71300], # Ung Văn Khiêm
    [10.80750, 106.71450]  # Ung Văn Khiêm
]

# 6. Hang Xanh -> Thanh Đa (across Kinh Bridge):
HX_THANHDA = [
    [10.80160, 106.71155], # Hàng Xanh
    [10.80400, 106.71152], # Xô Viết Nghệ Tĩnh
    [10.80780, 106.71220], # Đài Liệt Sĩ
    [10.81150, 106.71600], # Xô Viết Nghệ Tĩnh
    [10.81600, 106.72050], # Xô Viết Nghệ Tĩnh
    [10.82100, 106.72650], # Cầu Kinh
    [10.82550, 106.73150], # Đường Bình Quới
    [10.82970, 106.73600]  # Bán đảo Thanh Đa
]

# 7. BX Miền Đông -> Hang Xanh via Đinh Bộ Lĩnh:
BXMD_HX = [
    [10.81430, 106.71170], # Bến xe Miền Đông
    [10.81100, 106.71150], # Đinh Bộ Lĩnh
    [10.80700, 106.71100], # Đinh Bộ Lĩnh
    [10.80300, 106.71080], # Đinh Bộ Lĩnh
    [10.80180, 106.70900], # Bạch Đằng
    [10.80160, 106.71155]  # Hàng Xanh
]

# 8. BX Miền Đông -> FTU2 via Ung Văn Khiêm (Flooded):
BXMD_FTU2_FLOOD = [
    [10.81430, 106.71170], # Bến xe Miền Đông
    [10.81100, 106.71150], # Đinh Bộ Lĩnh
    [10.80800, 106.71250], # Rẽ vào Ung Văn Khiêm
    [10.80770, 106.71400], # Ung Văn Khiêm
    [10.80730, 106.71500], # Ung Văn Khiêm
    [10.80680, 106.71580], # Ung Văn Khiêm ngập
    [10.80650, 106.71650], # TÂM NGẬP 32 CM
    [10.80620, 106.71700], # Ung Văn Khiêm
    [10.80580, 106.71720], # Nguyễn Gia Trí
    [10.80480, 106.71760]  # FTU2
]

# 9. Binh Trieu -> Hang Xanh via QL13:
BT_HX = [
    [10.81830, 106.71340], # Cầu Bình Triệu
    [10.81600, 106.71250], # QL13
] + BXMD_HX

TIERS = ["SCOOTER_AUTO", "MOTORBIKE_MANUAL", "SEDAN", "SUV"]

PAIR_MAP = {
    # Hang Xanh
    ("hang_xanh", "ftu2"): (HX_FTU2_SAFE, HX_FTU2_FLOOD),
    ("hang_xanh", "landmark81"): (HX_LM81, HX_LM81),
    ("hang_xanh", "ung_van_khiem"): (HX_UVK, HX_UVK),
    ("hang_xanh", "thanh_da"): (HX_THANHDA, HX_THANHDA),
    ("hang_xanh", "hang_xanh"): ([LANDMARKS["hang_xanh"]], [LANDMARKS["hang_xanh"]]),

    # Ba Chieu
    ("ba_chieu", "ftu2"): (BC_HX + HX_FTU2_SAFE[1:], BC_HX + HX_FTU2_FLOOD[1:]),
    ("ba_chieu", "landmark81"): (BC_HX + HX_LM81[1:], BC_HX + HX_LM81[1:]),
    ("ba_chieu", "ung_van_khiem"): (BC_HX + HX_UVK[1:], BC_HX + HX_UVK[1:]),
    ("ba_chieu", "thanh_da"): (BC_HX + HX_THANHDA[1:], BC_HX + HX_THANHDA[1:]),
    ("ba_chieu", "hang_xanh"): (BC_HX, BC_HX),

    # Hutech
    ("hutech", "ftu2"): (HX_FTU2_SAFE[4:], HX_FTU2_FLOOD),
    ("hutech", "landmark81"): (HX_LM81, HX_LM81),
    ("hutech", "ung_van_khiem"): (HX_UVK, HX_UVK),
    ("hutech", "thanh_da"): (HX_THANHDA, HX_THANHDA),
    ("hutech", "hang_xanh"): ([[10.80080, 106.71510], [10.80120, 106.71300], [10.80160, 106.71155]], [[10.80080, 106.71510], [10.80120, 106.71300], [10.80160, 106.71155]]),

    # BX Mien Dong
    ("bx_mien_dong", "ftu2"): (BXMD_HX + HX_FTU2_SAFE[1:], BXMD_FTU2_FLOOD),
    ("bx_mien_dong", "landmark81"): (BXMD_HX + HX_LM81[1:], BXMD_HX + HX_LM81[1:]),
    ("bx_mien_dong", "ung_van_khiem"): (BXMD_FTU2_FLOOD[:7], BXMD_FTU2_FLOOD[:7]),
    ("bx_mien_dong", "thanh_da"): (HX_THANHDA[3:], HX_THANHDA[3:]),
    ("bx_mien_dong", "hang_xanh"): (BXMD_HX, BXMD_HX),

    # Binh Trieu
    ("binh_trieu", "ftu2"): (BT_HX + HX_FTU2_SAFE[1:], [[10.8183, 106.7134]] + BXMD_FTU2_FLOOD),
    ("binh_trieu", "landmark81"): (BT_HX + HX_LM81[1:], BT_HX + HX_LM81[1:]),
    ("binh_trieu", "ung_van_khiem"): (BT_HX[:3] + HX_UVK[3:], BT_HX[:3] + HX_UVK[3:]),
    ("binh_trieu", "thanh_da"): (HX_THANHDA[3:], HX_THANHDA[3:]),
    ("binh_trieu", "hang_xanh"): (BT_HX, BT_HX),
}

def poly_m(c):
    if len(c) < 2:
        return 0.0
    tot = 0.0
    for i in range(len(c) - 1):
        tot += math.hypot((c[i][0] - c[i+1][0]) * 111139.0, (c[i][1] - c[i+1][1]) * 111139.0 * math.cos(math.radians(10.8)))
    return tot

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
            "explanation": ["Tuyến đường nhanh nhất theo trục đường chính."],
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
print(f"[SUCCESS] Written {len(results)} perfect arterial routes to {out_file}!")
