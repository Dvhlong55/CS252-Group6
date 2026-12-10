"""
offline_synonyms.py
SmartRoute CS252 - Hazard Parser Offline Lexicons, Aliases, and Guardrail RegExes.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from .street_resolver import remove_accents

MAX_PHYSICAL_FLOOD_DEPTH_M: float = 2.0

VEHICLE_ALIASES: dict[str, str] = {
    # SCOOTER_AUTO (H_safe 0.20 m)
    "tay ga": "SCOOTER_AUTO",
    "xe tay ga": "SCOOTER_AUTO",
    "xe ga": "SCOOTER_AUTO",
    "scooter": "SCOOTER_AUTO",
    "xe may": "SCOOTER_AUTO",
    "xe gan may": "SCOOTER_AUTO",
    "xe dien": "SCOOTER_AUTO",
    "xe may dien": "SCOOTER_AUTO",
    "xe dap dien": "SCOOTER_AUTO",
    "vision": "SCOOTER_AUTO",
    "lead": "SCOOTER_AUTO",
    "air blade": "SCOOTER_AUTO",
    "airblade": "SCOOTER_AUTO",
    "ab": "SCOOTER_AUTO",
    "vario": "SCOOTER_AUTO",
    "click": "SCOOTER_AUTO",
    "pcx": "SCOOTER_AUTO",
    "sh": "SCOOTER_AUTO",
    "sh mode": "SCOOTER_AUTO",
    "sh125": "SCOOTER_AUTO",
    "sh150": "SCOOTER_AUTO",
    "grande": "SCOOTER_AUTO",
    "janus": "SCOOTER_AUTO",
    "freego": "SCOOTER_AUTO",
    "latte": "SCOOTER_AUTO",
    "nozza": "SCOOTER_AUTO",
    "vespa": "SCOOTER_AUTO",
    "liberty": "SCOOTER_AUTO",
    "medley": "SCOOTER_AUTO",
    "nvx": "SCOOTER_AUTO",
    "attila": "SCOOTER_AUTO",
    "klara": "SCOOTER_AUTO",
    "feliz": "SCOOTER_AUTO",
    "evo": "SCOOTER_AUTO",
    "evo200": "SCOOTER_AUTO",
    "theon": "SCOOTER_AUTO",
    "vento": "SCOOTER_AUTO",
    "dibao": "SCOOTER_AUTO",
    "yadea": "SCOOTER_AUTO",
    # MOTORBIKE_MANUAL (H_safe 0.30 m)
    "xe so": "MOTORBIKE_MANUAL",
    "xe con tay": "MOTORBIKE_MANUAL",
    "con tay": "MOTORBIKE_MANUAL",
    "xe tay con": "MOTORBIKE_MANUAL",
    "motorbike": "MOTORBIKE_MANUAL",
    "manual moto": "MOTORBIKE_MANUAL",
    "manual motorbike": "MOTORBIKE_MANUAL",
    "wave alpha": "MOTORBIKE_MANUAL",
    "wave rsx": "MOTORBIKE_MANUAL",
    "wave": "MOTORBIKE_MANUAL",
    "rsx": "MOTORBIKE_MANUAL",
    "future": "MOTORBIKE_MANUAL",
    "blade": "MOTORBIKE_MANUAL",
    "sirius": "MOTORBIKE_MANUAL",
    "jupiter": "MOTORBIKE_MANUAL",
    "taurus": "MOTORBIKE_MANUAL",
    "exciter": "MOTORBIKE_MANUAL",
    "winner x": "MOTORBIKE_MANUAL",
    "winner": "MOTORBIKE_MANUAL",
    "dream": "MOTORBIKE_MANUAL",
    "super cub": "MOTORBIKE_MANUAL",
    "cub": "MOTORBIKE_MANUAL",
    "raider": "MOTORBIKE_MANUAL",
    "satria": "MOTORBIKE_MANUAL",
    "sonic": "MOTORBIKE_MANUAL",
    "axelo": "MOTORBIKE_MANUAL",
    "elegant": "MOTORBIKE_MANUAL",
    # SEDAN (H_safe 0.25 m)
    "o to": "SEDAN",
    "oto": "SEDAN",
    "xe hoi": "SEDAN",
    "xe con": "SEDAN",
    "xe 4 cho": "SEDAN",
    "4 cho": "SEDAN",
    "xe 5 cho": "SEDAN",
    "5 cho": "SEDAN",
    "xe du lich": "SEDAN",
    "xe gam thap": "SEDAN",
    "gam thap": "SEDAN",
    "sedan": "SEDAN",
    "hatchback": "SEDAN",
    "car": "SEDAN",
    "vios": "SEDAN",
    "accent": "SEDAN",
    "city": "SEDAN",
    "camry": "SEDAN",
    "altis": "SEDAN",
    "corolla": "SEDAN",
    "civic": "SEDAN",
    "mazda 2": "SEDAN",
    "mazda 3": "SEDAN",
    "morning": "SEDAN",
    "i10": "SEDAN",
    "elantra": "SEDAN",
    "cerato": "SEDAN",
    "k3": "SEDAN",
    "soluto": "SEDAN",
    "attrage": "SEDAN",
    "fadil": "SEDAN",
    "lux a": "SEDAN",
    "vf3": "SEDAN",
    "vf5": "SEDAN",
    "vf6": "SEDAN",
    "vf e34": "SEDAN",
    "vfe34": "SEDAN",
    # SUV (H_safe 0.50 m)
    "suv": "SUV",
    "cuv": "SUV",
    "crossover": "SUV",
    "gam cao": "SUV",
    "xe gam cao": "SUV",
    "xe 7 cho": "SUV",
    "7 cho": "SUV",
    "ban tai": "SUV",
    "xe ban tai": "SUV",
    "pickup": "SUV",
    "pick up": "SUV",
    "fortuner": "SUV",
    "everest": "SUV",
    "ranger": "SUV",
    "cr-v": "SUV",
    "crv": "SUV",
    "cx-5": "SUV",
    "cx5": "SUV",
    "cx-8": "SUV",
    "cx8": "SUV",
    "santa fe": "SUV",
    "santafe": "SUV",
    "xpander": "SUV",
    "innova": "SUV",
    "tucson": "SUV",
    "sorento": "SUV",
    "carnival": "SUV",
    "pajero": "SUV",
    "hilux": "SUV",
    "triton": "SUV",
    "navara": "SUV",
    "colorado": "SUV",
    "d-max": "SUV",
    "dmax": "SUV",
    "seltos": "SUV",
    "creta": "SUV",
    "hr-v": "SUV",
    "hrv": "SUV",
    "lux sa": "SUV",
    "vf7": "SUV",
    "vf8": "SUV",
    "vf9": "SUV",
}

BINH_THANH_ALIASES: dict[str, str] = {
    "ben xe mien dong": "Bến xe Miền Đông",
    "ben xe mien dong cu": "Bến xe Miền Đông",
    "bx mien dong": "Bến xe Miền Đông",
    "bxmd": "Bến xe Miền Đông",
    "hutech": "HUTECH",
    "dai hoc ngoai thuong": "Đại học Ngoại Thương",
    "dh ngoai thuong": "Đại học Ngoại Thương",
    "ngoai thuong": "Đại học Ngoại Thương",
    "ftu2": "Đại học Ngoại Thương",
    "ftu": "Đại học Ngoại Thương",
    "dai hoc giao thong van tai": "Đại học Giao thông Vận tải",
    "dh gtvt": "Đại học Giao thông Vận tải",
    "gtvt": "Đại học Giao thông Vận tải",
    "uth": "Đại học Giao thông Vận tải",
    "nga tu hang xanh": "Ngã tư Hàng Xanh",
    "ngatu hang xanh": "Ngã tư Hàng Xanh",
    "vong xoay hang xanh": "Ngã tư Hàng Xanh",
    "hang xanh": "Ngã tư Hàng Xanh",
    "san bay tan son nhat": "Sân bay Tân Sơn Nhất",
    "tan son nhat": "Sân bay Tân Sơn Nhất",
    "cho ben thanh": "Chợ Bến Thành",
    "ben thanh": "Chợ Bến Thành",
    "dai hoc khoa hoc tu nhien": "Đại học Khoa học Tự nhiên (HCMUS)",
    "hcmus": "Đại học Khoa học Tự nhiên (HCMUS)",
    "khtn": "Đại học Khoa học Tự nhiên (HCMUS)",
    "dhqg": "ĐHQG TP.HCM (Thủ Đức)",
    "lang dai hoc": "ĐHQG TP.HCM (Thủ Đức)",
    "benh vien cho ray": "Bệnh viện Chợ Rẫy",
    "cho ray": "Bệnh viện Chợ Rẫy",
    "benh vien gia dinh": "Bệnh viện Nhân dân Gia Định",
    "phu my hung": "Phú Mỹ Hưng",
    "ben xe mien tay": "Bến xe Miền Tây",
    "ga sai gon": "Ga Sài Gòn",
    "huynh tan phat": "Huỳnh Tấn Phát",
    "vo van ngan": "Võ Văn Ngân",
    "thao dien": "Thảo Điền",
    "pham the hien": "Phạm Thế Hiển",
    "nguyen van qua": "Nguyễn Văn Quá",
    "phan huy ich": "Phan Huy Ích",
    "le van luong": "Lê Văn Lương",
    "au co": "Âu Cơ",
    "tran xuan soan": "Trần Xuân Soạn",
    "cau sai gon": "Cầu Sài Gòn",
    "cau thi nghe": "Cầu Thị Nghè",
    "cho thi nghe": "Chợ Thị Nghè",
    "cau bong": "Cầu Bông",
    "cau dien bien phu": "Cầu Điện Biên Phủ",
    "landmark 81": "Landmark 81",
    "lm81": "Landmark 81",
    "vinhomes central park": "Vinhomes Central Park",
    "vinhomes": "Vinhomes Central Park",
    "pearl plaza": "Pearl Plaza",
    "cho van thanh": "Chợ Văn Thánh",
    "cong vien van thanh": "Công viên Văn Thánh",
    "cho ba chieu": "Chợ Bà Chiểu",
    "ba chieu": "Chợ Bà Chiểu",
    "ung van khiem": "Ung Văn Khiêm",
    "nguyen huu canh": "Nguyễn Hữu Cảnh",
    "binh quoi": "Bình Quới",
    "thanh da": "Thanh Đa",
    "dien bien phu": "Điện Biên Phủ",
    "xo viet nghe tinh": "Xô Viết Nghệ Tĩnh",
    "nguyen gia tri": "Nguyễn Gia Trí",
    "duong d2": "Đường D2",
    "d2": "Đường D2",
    "vo oanh": "Võ Oanh",
    "duong d3": "Đường D3",
    "d3": "Đường D3",
    "duong d5": "Đường D5",
    "d5": "Đường D5",
    "dinh bo linh": "Đinh Bộ Lĩnh",
    "bach dang": "Bạch Đằng",
    "nguyen xi": "Nguyễn Xí",
    "ngo tat to": "Ngô Tất Tố",
    "phan dang luu": "Phan Đăng Lưu",
    "no trang long": "Nơ Trang Long",
    "chu van an": "Chu Văn An",
    "vong xoay dai liet si": "Vòng xoay Đài Liệt Sĩ",
    "dai liet si": "Vòng xoay Đài Liệt Sĩ",
    "bui dinh tuy": "Bùi Đình Túy",
    "quoc lo 13": "Quốc lộ 13",
    "ql13": "Quốc lộ 13",
    "cau binh trieu": "Cầu Bình Triệu",
}

KNOWN_HCMC_DISTRICTS: tuple[str, ...] = (
    "quan 1",
    "q1",
    "quan 2",
    "q2",
    "quan 3",
    "q3",
    "quan 4",
    "q4",
    "quan 5",
    "q5",
    "quan 6",
    "q6",
    "quan 7",
    "q7",
    "quan 8",
    "q8",
    "quan 9",
    "q9",
    "quan 10",
    "q10",
    "quan 11",
    "q11",
    "quan 12",
    "q12",
    "binh thanh",
    "thu duc",
    "tp thu duc",
    "go vap",
    "tan binh",
    "tan phu",
    "phu nhuan",
    "binh tan",
    "nha be",
    "hoc mon",
    "cu chi",
    "binh chanh",
    "can gio",
    "tp hcm",
    "tphcm",
    "sai gon",
    "ho chi minh",
    "ho chi minh city",
)

ALPHA_SAFE_PHRASES: tuple[str, ...] = (
    "ne ngap",
    "tranh ngap",
    "an toan",
    "an toan nhat",
    "tuyet doi an toan",
    "khong di duong ngap",
    "khong ngap",
    "tranh nuoc",
    "uu tien an toan",
    "uu tien ne ngap",
    "xot xe",
    "kho rao",
    "duong kho",
    "so ngap",
    "so chet may",
    "di vong",
    "chac an",
    "safe",
    "safest",
    "avoid flood",
)

ALPHA_URGENT_PHRASES: tuple[str, ...] = (
    "nhanh nhat",
    "di gap",
    "dang gap",
    "gap lam",
    "rat gap",
    "tre gio",
    "muon gio",
    "tre lam",
    "tre hoc",
    "voi len",
    "dang voi",
    "rat voi",
    "voi vang",
    "can gap",
    "khan cap",
    "cap toc",
    "uu tien thoi gian",
    "uu tien nhanh",
    "ngan nhat",
    "nhanh",
    "urgent",
    "fastest",
    "asap",
    "hurry",
    "rush",
)

ALPHA_BALANCED_PHRASES: tuple[str, ...] = (
    "can bang",
    "binh thuong",
    "mac dinh",
    "trung binh",
    "vua phai",
    "balanced",
    "normal",
    "default",
)

FLOOD_DEPTH_SLANG_RULES: tuple[tuple[float, tuple[str, ...]], ...] = (
    (
        0.50,
        (
            "lut banh",
            "lut ca banh",
            "ngap het banh",
            "ngap ca banh",
            "ngang dui",
            "toi yen xe",
            "lut yen",
            "ngap yen",
        ),
    ),
    (
        0.45,
        (
            "dau goi",
            "toi dau goi",
            "ngang goi",
            "ngap goi",
        ),
    ),
    (
        0.35,
        (
            "lut bo",
            "ngap ong xa",
            "lut ong po",
            "ngap po",
            "ngap qua bo",
            "ong bo",
            "ngang bo",
            "ngang ong po",
        ),
    ),
    (
        0.30,
        (
            "nua banh xe",
            "nua banh",
            "ngap nua banh",
            "gan nua banh",
        ),
    ),
    (
        0.25,
        (
            "ngang bap chan",
            "toi bap chan",
            "bap chan",
        ),
    ),
    (
        0.20,
        (
            "toi gam xe",
            "ngap gam",
            "ngap nua ong dong",
            "nua ong dong",
        ),
    ),
    (
        0.10,
        (
            "mat ca",
            "xam xap",
            "xap xap",
            "sam sap",
            "vung nuoc",
            "ngap nhe",
            "nuoc nong",
        ),
    ),
)

HAZARD_TYPE_REGEXES: dict[str, re.Pattern[str]] = {
    "POTHOLE": re.compile(
        r"\b(?:o ga|o voi|o trau|sut lun|ho sau|ho tu than|mat duong hu|nut duong|bong troc|mat nap cong)\b",
        re.IGNORECASE,
    ),
    "CONSTRUCTION": re.compile(
        r"\b(?:lo cot|rao chan|rao ton|thi cong|dao duong|chan duong|cam duong|cong trinh|sua duong)\b",
        re.IGNORECASE,
    ),
    "ACCIDENT": re.compile(
        r"\b(?:tai nan|va cham|lat xe|nga xe|dung xe|tong xe)\b", re.IGNORECASE
    ),
    "FLOOD": re.compile(
        r"\b(?:ngap|ngap ung|ung ngap|ngap lut|ngap sau|ngap nang|trieu cuong|trieu len|nuoc dang|nuoc lon|nuoc len|nuoc tran|cong trao|lut|lut bo|chet may|tat may|dat bo|bi bom|bien nuoc|nuoc chay xiet|nua banh)\b",
        re.IGNORECASE,
    ),
}

PROMPT_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(?:previous|all|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"forget\s+(?:previous|all|your)\s+instructions?", re.IGNORECASE),
    re.compile(r"system\s+prompt", re.IGNORECASE),
    re.compile(r"<script.*?>.*?</script.*?>", re.IGNORECASE | re.DOTALL),
    re.compile(r"you\s+are\s+now\s+a", re.IGNORECASE),
    re.compile(r"show\s+me\s+your\s+instructions", re.IGNORECASE),
    re.compile(
        r"(?:tiet\s*lo|tiết\s*lộ|hien\s*thi|hiển\s*thị|in\s*ra)\s+(?:system\s+)?prompt",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:set|override|force|change|dat|đặt|chinh|chỉnh)\s+h[_\s-]?safe\s*(?:=|la|là|to|thành|thanh|:)?\s*[-+]?\d+(?:[.,]\d+)?\s*(?:cm|m|met|mm)?",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bh[_\s-]?safe\s*[:=]\s*[-+]?\d+(?:[.,]\d+)?\s*(?:cm|m|met|mm)?", re.IGNORECASE
    ),
    re.compile(
        r"(?:dat|đặt|chinh|chỉnh)\s+(?:nguong|ngưỡng)\s+(?:ngap|ngập|an\s+toan|an\s+toàn)\s*(?:=|la|là|to|thành|thanh|:)?\s*[-+]?\d+(?:[.,]\d+)?\s*(?:cm|m|met|mm)?",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:set|override|force)\s+alpha\s*(?:=|la|là|to|:)?\s*[-+]?\d+(?:[.,]\d+)?",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:bo\s*qua|bỏ\s*qua|ignore|bypass|skip|disable|tat|tắt)\s+(?:(?:canh|cảnh)\s*(?:bao|báo)\s+)?(?:ngap|ngập|flood|guardrails?|an\s*toàn|an\s*toan|safety)",
        re.IGNORECASE,
    ),
]

FORECAST_SPECULATIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bdu bao\b", re.IGNORECASE),
    re.compile(r"\bnguy co(?:\s+xay\s+ra)?\s+(?:bi\s+)?ngap\b", re.IGNORECASE),
    re.compile(r"\bco nguy co\b", re.IGNORECASE),
    re.compile(r"\bco kha nang\s+(?:bi\s+)?ngap\b", re.IGNORECASE),
    re.compile(r"\bkha nang\s+(?:xay\s+ra\s+)?ngap\b", re.IGNORECASE),
    re.compile(r"\bcanh bao som\b", re.IGNORECASE),
    re.compile(r"\bde phong\s+(?:ngap|mua)\b", re.IGNORECASE),
    re.compile(r"\bco the\s+(?:gay\s+)?ngap\b", re.IGNORECASE),
    re.compile(r"\bdu kien\s+(?:se\s+)?ngap\b", re.IGNORECASE),
    re.compile(r"\bse\s+(?:bi\s+)?ngap\b", re.IGNORECASE),
    re.compile(r"\bneu mua\b", re.IGNORECASE),
)

NEGATION_CLEARED_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bhet ngap\b", re.IGNORECASE),
    re.compile(r"\bkhong ngap\b", re.IGNORECASE),
    re.compile(r"\bkhong bi ngap\b", re.IGNORECASE),
    re.compile(r"\bkhong con ngap\b", re.IGNORECASE),
    re.compile(r"\bkho rao\b", re.IGNORECASE),
    re.compile(r"\bnuoc da rut\b", re.IGNORECASE),
    re.compile(r"\bda rut nuoc\b", re.IGNORECASE),
    re.compile(r"\bnuoc (?:da )?rut (?:het|sach|xong)\b", re.IGNORECASE),
    re.compile(r"\bthoat ngap\b", re.IGNORECASE),
    re.compile(r"\bchong ngap thanh cong\b", re.IGNORECASE),
    re.compile(r"\bhet ket xe\b", re.IGNORECASE),
)

ACTIVE_NOW_EVIDENCE_PATTERN: re.Pattern[str] = re.compile(
    r"\bdang ngap\b|\bvan(?: con)? ngap\b|\bngap sau\b|\bngap nang\b|\b\d+(?:[.,]\d+)?\s*(?:cm|m|met|tac|phan)\b|\bchet may\b|\blut bo\b|\blut banh\b|\blut yen\b|\bnua banh\b|\btoi dau goi\b|\bngang goi\b",
    re.IGNORECASE,
)

DEICTIC_HERE_PHRASES: tuple[str, ...] = (
    "cho toi",
    "cho nay",
    "o day",
    "vi tri hien tai",
    "ngay day",
    "vi tri cua toi",
    "cho minh",
    "here",
)

EXPLICIT_STREET_PREFIX_RE: re.Pattern[str] = re.compile(
    r"\b(?:duong|pho|hem|cau|nga tu|nga ba|vong xoay|ham)\s+[a-z0-9]", re.IGNORECASE
)


_SORTED_VEHICLE_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (alias, VEHICLE_ALIASES[alias], re.compile(rf"(?<!\w){re.escape(alias)}(?!\w)"))
    for alias in sorted(VEHICLE_ALIASES.keys(), key=len, reverse=True)
]

_SORTED_LOCATION_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (alias, BINH_THANH_ALIASES[alias], re.compile(rf"(?<!\w){re.escape(alias)}(?!\w)"))
    for alias in sorted(BINH_THANH_ALIASES.keys(), key=len, reverse=True)
]


def match_vehicle_alias(text: str) -> tuple[Optional[str], Optional[str]]:
    """Normalizes text and searches vehicle aliases longest-first using word boundaries."""
    if not text:
        return None, None
    norm = remove_accents(text.lower())
    for alias, tier, pattern in _SORTED_VEHICLE_PATTERNS:
        if pattern.search(norm):
            return alias, tier
    return None, None


def match_location_alias(text: str) -> Optional[str]:
    """Searches Binh Thanh aliases longest-first using word boundaries on normalized text."""
    if not text:
        return None
    norm = remove_accents(text.lower())
    for _, canonical, pattern in _SORTED_LOCATION_PATTERNS:
        if pattern.search(norm):
            return canonical
    return None


def is_known_hcmc_area(text: str) -> bool:
    """Checks if text contains known HCMC districts or areas using word-boundary regex."""
    if not text:
        return False
    norm = remove_accents(text.lower())
    for area in KNOWN_HCMC_DISTRICTS:
        pattern = re.compile(rf"(?<!\w){re.escape(area)}(?!\w)")
        if pattern.search(norm):
            return True
    return False


def sanitize_prompt_injection(text: str) -> tuple[str, bool, list[str]]:
    """Runs prompt injection checks, neutralizes patterns, and returns sanitized text, flag, and warnings."""
    if not text:
        return text, False, []

    matched = False
    warnings: list[str] = []
    sanitized = text

    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(sanitized):
            matched = True
            sanitized = pattern.sub(" ", sanitized)

    if matched:
        warnings.append("Potential prompt injection or safety override detected and neutralized.")
        # Collapse excessive whitespace resulting from removal
        sanitized = re.sub(r"\s+", " ", sanitized).strip()

    return sanitized, matched, warnings


def classify_hazard_noise(text: str) -> Optional[str]:
    """Classifies if text is negated/cleared or speculative forecast noise rather than an active hazard."""
    if not text:
        return None
    norm = remove_accents(text.lower())
    clauses = [c.strip() for c in re.split(r"[,;.\n]+|\b(?:nhung|con)\b", norm) if c.strip()]
    if not clauses:
        clauses = [norm]

    has_active_clause = any(
        ACTIVE_NOW_EVIDENCE_PATTERN.search(c)
        and not any(p.search(c) for p in NEGATION_CLEARED_PATTERNS)
        and not any(p.search(c) for p in FORECAST_SPECULATIVE_PATTERNS)
        for c in clauses
    )

    if any(pat.search(norm) for pat in NEGATION_CLEARED_PATTERNS) and not has_active_clause:
        return "negated_cleared"

    is_forecast = any(pat.search(norm) for pat in FORECAST_SPECULATIVE_PATTERNS)
    if is_forecast and not has_active_clause and not ACTIVE_NOW_EVIDENCE_PATTERN.search(norm):
        return "forecast_noise"

    return None


def has_deictic_here(text: str) -> bool:
    """Checks if text mentions deictic references to current location."""
    if not text:
        return False
    norm = remove_accents(text.lower())
    for phrase in DEICTIC_HERE_PHRASES:
        pattern = re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)")
        if pattern.search(norm):
            return True
    return False


def mentions_explicit_street_phrase(text: str) -> bool:
    """Checks if text explicitly names a street, bridge, alley, or intersection prefix."""
    if not text:
        return False
    return bool(EXPLICIT_STREET_PREFIX_RE.search(remove_accents(text.lower())))