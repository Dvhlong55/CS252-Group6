from __future__ import annotations

import logging
import os
import re
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from .street_resolver import BinhThanhStreetResolver, remove_accents

logger = logging.getLogger("smartroute.hazard_parser.query_parser")

DEFAULT_VEHICLE = "SCOOTER_AUTO"
DEFAULT_H_SAFE = 0.20
DEFAULT_ALPHA = 0.50

VEHICLE_CONFIGS: Dict[str, Tuple[str, float]] = {
    "SCOOTER_AUTO": ("SCOOTER_AUTO", 0.20),
    "MANUAL_MOTO": ("MANUAL_MOTO", 0.25),
    "SEDAN": ("SEDAN", 0.30),
    "SUV_PICKUP": ("SUV_PICKUP", 0.45),
}

VEHICLE_ALIASES: Dict[str, str] = {
    "tay ga": "SCOOTER_AUTO",
    "xe tay ga": "SCOOTER_AUTO",
    "vision": "SCOOTER_AUTO",
    "lead": "SCOOTER_AUTO",
    "air blade": "SCOOTER_AUTO",
    "ab": "SCOOTER_AUTO",
    "vario": "SCOOTER_AUTO",
    "sh": "SCOOTER_AUTO",
    "sh mode": "SCOOTER_AUTO",
    "grande": "SCOOTER_AUTO",
    "janus": "SCOOTER_AUTO",
    "vespa": "SCOOTER_AUTO",
    "nvx": "SCOOTER_AUTO",
    "klara": "SCOOTER_AUTO",
    
    "xe so": "MANUAL_MOTO",
    "xe số": "MANUAL_MOTO",
    "wave": "MANUAL_MOTO",
    "future": "MANUAL_MOTO",
    "sirius": "MANUAL_MOTO",
    "exciter": "MANUAL_MOTO",
    "winner": "MANUAL_MOTO",
    "dream": "MANUAL_MOTO",
    "cub": "MANUAL_MOTO",
    
    "o to": "SEDAN",
    "ô tô": "SEDAN",
    "xe hoi": "SEDAN",
    "xe hơi": "SEDAN",
    "sedan": "SEDAN",
    "vios": "SEDAN",
    "accent": "SEDAN",
    "city": "SEDAN",
    "mazda 3": "SEDAN",
    "morning": "SEDAN",
    "i10": "SEDAN",
    "vf5": "SEDAN",
    "vf3": "SEDAN",
    
    "suv": "SUV_PICKUP",
    "gam cao": "SUV_PICKUP",
    "gầm cao": "SUV_PICKUP",
    "ban tai": "SUV_PICKUP",
    "bán tải": "SUV_PICKUP",
    "fortuner": "SUV_PICKUP",
    "everest": "SUV_PICKUP",
    "ranger": "SUV_PICKUP",
    "cr-v": "SUV_PICKUP",
    "cx-5": "SUV_PICKUP",
    "santafe": "SUV_PICKUP",
    "xpander": "SUV_PICKUP",
    "innova": "SUV_PICKUP",
    "vf8": "SUV_PICKUP",
    "vf9": "SUV_PICKUP",
}

BINH_THANH_ALIASES: Dict[str, str] = {
    "ben xe mien dong": "Bến xe Miền Đông",
    "bx mien dong": "Bến xe Miền Đông",
    "bến xe miền đông": "Bến xe Miền Đông",
    "hutech": "HUTECH",
    "dai hoc ngoai thuong": "Đại học Ngoại Thương",
    "dh ngoai thuong": "Đại học Ngoại Thương",
    "ngoai thuong": "Đại học Ngoại Thương",
    "ftu2": "Đại học Ngoại Thương",
    "ftu": "Đại học Ngoại Thương",
    "nga tu hang xanh": "Ngã tư Hàng Xanh",
    "hang xanh": "Ngã tư Hàng Xanh",
    # City-wide HCMC landmarks & corridors (scalable beyond Binh Thanh)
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
    "cau sai gon": "Cầu Sài Gòn",
    "landmark 81": "Landmark 81",
    "lm81": "Landmark 81",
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
    "cau binh trieu": "Cầu Bình Triệu",
}

class UserQueryGuardrails:
    PROMPT_INJECTION_PATTERNS = [
        re.compile(r"ignore\s+(previous|all)\s+instructions", re.IGNORECASE),
        re.compile(r"system\s+prompt", re.IGNORECASE),
        re.compile(r"<script.*?>.*?</script.*?>", re.IGNORECASE | re.DOTALL),
        re.compile(r"you\s+are\s+now\s+a", re.IGNORECASE),
        re.compile(r"show\s+me\s+your\s+instructions", re.IGNORECASE),
    ]

    TIME_REGEX = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

    @classmethod
    def sanitize_text(cls, text: str) -> Tuple[str, bool]:
        """Strip prompt-injection payloads and report whether any pattern matched."""
        sanitized = text or ""
        matched = False
        for pattern in cls.PROMPT_INJECTION_PATTERNS:
            if pattern.search(sanitized):
                matched = True
                sanitized = pattern.sub(" ", sanitized)
        return re.sub(r"\s+", " ", sanitized).strip(), matched

    @classmethod
    def validate_and_clamp_query(
        cls, parsed_data: Dict[str, Any], reference_time: Optional[datetime] = None
    ) -> Tuple[Dict[str, Any], bool, List[str]]:
        warnings: list[str] = []
        guardrails_passed = True
        raw_query = str(parsed_data.get("raw_query", ""))

        sanitized_query, injection_found = cls.sanitize_text(raw_query)
        if injection_found:
            warnings.append("Potential prompt injection detected and neutralized.")
            guardrails_passed = False
            parsed_data["raw_query"] = sanitized_query

        h_safe = parsed_data.get("H_safe")
        try:
            h_safe_float = float(h_safe) if h_safe is not None else DEFAULT_H_SAFE
        except (ValueError, TypeError):
            warnings.append(f"Invalid H_safe type '{h_safe}', defaulting to {DEFAULT_H_SAFE}")
            h_safe_float = DEFAULT_H_SAFE
            guardrails_passed = False

        if h_safe_float < 0.05:
            warnings.append(f"H_safe {h_safe_float} below minimum 0.05m. Clamped.")
            h_safe_float = 0.05
            guardrails_passed = False
        elif h_safe_float > 1.0:
            warnings.append(f"H_safe {h_safe_float} above maximum 1.0m. Clamped.")
            h_safe_float = 1.0
            guardrails_passed = False

        alpha = parsed_data.get("alpha")
        try:
            alpha_float = float(alpha) if alpha is not None else DEFAULT_ALPHA
        except (ValueError, TypeError):
            warnings.append(f"Invalid alpha type '{alpha}', defaulting to {DEFAULT_ALPHA}")
            alpha_float = DEFAULT_ALPHA
            guardrails_passed = False

        if alpha_float < 0.0:
            warnings.append(f"Alpha {alpha_float} below 0.0. Clamped.")
            alpha_float = 0.0
            guardrails_passed = False
        elif alpha_float > 1.0:
            warnings.append(f"Alpha {alpha_float} above 1.0. Clamped.")
            alpha_float = 1.0
            guardrails_passed = False

        dep_time = parsed_data.get("departure_time")
        if not isinstance(dep_time, str) or not cls.TIME_REGEX.match(dep_time):
            ref = reference_time or datetime.now()
            default_time_str = ref.strftime("%H:%M")
            warnings.append(f"Invalid departure_time format '{dep_time}', defaulting to '{default_time_str}'")
            dep_time = default_time_str
            guardrails_passed = False

        vehicle = parsed_data.get("vehicle")
        if vehicle not in VEHICLE_CONFIGS:
            warnings.append(f"Unknown vehicle tier '{vehicle}', defaulting to {DEFAULT_VEHICLE}")
            vehicle = DEFAULT_VEHICLE
            guardrails_passed = False

        validated = {
            "origin": parsed_data.get("origin"),
            "destination": parsed_data.get("destination"),
            "departure_time": dep_time,
            "vehicle": vehicle,
            "vehicle_raw": parsed_data.get("vehicle_raw"),
            "H_safe": round(h_safe_float, 3),
            "alpha": round(alpha_float, 3),
            "parser_mode": parsed_data.get("parser_mode", "regex_fallback"),
            "detected_lang": parsed_data.get("detected_lang", "vi"),
            "translated_query": parsed_data.get("translated_query"),
            "guardrails_passed": guardrails_passed,
            "warnings": warnings + list(parsed_data.get("warnings", [])),
            "latency_ms": float(parsed_data.get("latency_ms", 0.0)),
            "raw_query": raw_query,
        }

        return validated, guardrails_passed, warnings


class UserQueryParser:
    def __init__(self) -> None:
        self.street_resolver = BinhThanhStreetResolver()

    def parse(
        self,
        text: str,
        *,
        use_llm: bool = False,
        reference_time: Optional[datetime] = None,
        auto_translate: bool = False,
    ) -> Dict[str, Any]:
        start_time = time.perf_counter()
        ref_time = reference_time or datetime.now()
        detected_lang = "vi"
        translated_query: Optional[str] = None
        working_text = text or ""

        if auto_translate and working_text.strip():
            from .translator import detect_and_translate_to_vi
            tr = detect_and_translate_to_vi(working_text)
            detected_lang = tr.get("detected_lang", "vi")
            if tr.get("was_translated"):
                translated_query = tr.get("translated_text")
                working_text = translated_query or working_text

        parser_mode = "regex_fallback"
        parsed_interim: Dict[str, Any] = {}

        if use_llm and (os.environ.get("GEMINI_API_KEY") or os.environ.get("OPENAI_API_KEY")):
            try:
                llm_result = self._try_llm_parse(working_text, ref_time)
                if llm_result:
                    parsed_interim = llm_result
                    parser_mode = "llm_guarded"
            except Exception as e:
                logger.warning(f"LLM parsing failed, falling back to regex: {e}")

        if not parsed_interim:
            parsed_interim = self._regex_fallback_parse(working_text, ref_time)
            parser_mode = "regex_fallback"

        parsed_interim["parser_mode"] = parser_mode
        parsed_interim["detected_lang"] = detected_lang
        parsed_interim["translated_query"] = translated_query
        parsed_interim["raw_query"] = text or ""

        end_time = time.perf_counter()
        parsed_interim["latency_ms"] = round((end_time - start_time) * 1000.0, 2)

        final_dict, _, _ = UserQueryGuardrails.validate_and_clamp_query(parsed_interim, ref_time)
        return final_dict

    def _try_llm_parse(self, text: str, reference_time: datetime) -> Optional[Dict[str, Any]]:
        return None

    def _regex_fallback_parse(self, text: str, reference_time: datetime) -> Dict[str, Any]:
        cleaned_text, _ = UserQueryGuardrails.sanitize_text(text or "")
        warnings: list[str] = []

        departure_time = self._extract_departure_time(cleaned_text, reference_time)
        vehicle, vehicle_raw, h_safe_override = self._extract_vehicle_and_clearance(cleaned_text)
        
        default_h_safe = VEHICLE_CONFIGS[vehicle][1]
        h_safe = h_safe_override if h_safe_override is not None else default_h_safe
        alpha = self._extract_alpha(cleaned_text)
        
        origin, destination = self._extract_origins_and_destinations(cleaned_text)

        resolved_origin = self._resolve_location(origin)
        resolved_destination = self._resolve_location(destination)

        return {
            "origin": resolved_origin,
            "destination": resolved_destination,
            "departure_time": departure_time,
            "vehicle": vehicle,
            "vehicle_raw": vehicle_raw,
            "H_safe": h_safe,
            "alpha": alpha,
            "warnings": warnings,
        }

    def _extract_departure_time(self, text: str, ref_time: datetime) -> str:
        lower_text = text.lower()

        if "bây giờ" in lower_text or "ngay bây giờ" in lower_text or "bay gio" in lower_text:
            return ref_time.strftime("%H:%M")

        match_delta = re.search(r"(\d+)\s*(phút|p|tiếng|h|giờ)\s*(nữa|sau)", lower_text)
        if match_delta:
            val = int(match_delta.group(1))
            unit = match_delta.group(2)
            if unit in ["phút", "p"]:
                delta = timedelta(minutes=val)
            else:
                delta = timedelta(hours=val)
            new_time = ref_time + delta
            return new_time.strftime("%H:%M")

        if "nửa tiếng nữa" in lower_text or "nua tieng nua" in lower_text:
            new_time = ref_time + timedelta(minutes=30)
            return new_time.strftime("%H:%M")

        match_time_vn = re.search(
            r"(?<!\d)(\d{1,2})(?:h(\d{2})?|:(\d{2})|\s*giờ(?:\s*(\d{2}))?)\s*(sáng|trưa|chiều|tối)?",
            lower_text,
        )
        if match_time_vn:
            hour_str = match_time_vn.group(1)
            minute_str = match_time_vn.group(2) or match_time_vn.group(3) or match_time_vn.group(4) or "00"
            period = match_time_vn.group(5)

            try:
                hour = int(hour_str)
                minute = int(minute_str)

                if period in ["chiều", "tối"] and hour < 12:
                    hour += 12
                elif period == "trưa" and hour == 12:
                    pass
                elif period == "sáng" and hour == 12:
                    hour = 0

                if 0 <= hour <= 23 and 0 <= minute <= 59:
                    return f"{hour:02d}:{minute:02d}"
            except ValueError:
                pass

        return ref_time.strftime("%H:%M")

    def _extract_vehicle_and_clearance(self, text: str) -> Tuple[str, Optional[str], Optional[float]]:
        lower_text = text.lower()
        norm_text = remove_accents(lower_text)

        found_tier = DEFAULT_VEHICLE
        vehicle_raw = None
        h_safe_override = None

        match_clearance = re.search(r"(?:gam cao|chiu ngap|ngap)\s*(\d+(?:\.\d+)?)\s*(cm|m|met|phan)", norm_text)
        if match_clearance:
            val = float(match_clearance.group(1))
            unit = match_clearance.group(2)
            if unit in ["cm", "phan"]:
                h_safe_override = val / 100.0
            else:
                h_safe_override = val

        for alias, tier in VEHICLE_ALIASES.items():
            if re.search(rf"\b{re.escape(alias)}\b", norm_text):
                found_tier = tier
                vehicle_raw = alias
                break

        return found_tier, vehicle_raw, h_safe_override

    def _extract_alpha(self, text: str) -> float:
        lower_text = text.lower()
        norm_text = remove_accents(lower_text)

        match_explicit = re.search(r"alpha\s*(?:=|la)?\s*([-+]?\d+(?:\.\d+)?)", norm_text)
        if match_explicit:
            try:
                return float(match_explicit.group(1))
            except ValueError:
                pass

        max_avoid_phrases = [
            "ne ngập tuyệt đối", "tranh ngập toi đa", "an toan nhat",
            "không đi đường ngập", "khong đi đưong ngập", "tranh ngap", "né ngập"
        ]
        for p in max_avoid_phrases:
            if remove_accents(p) in norm_text:
                return 0.95

        fast_phrases = [
            "nhanh nhất", "di gấp", "trễ giờ", "vội", "nhanh nhat", "tre gio", "voi"
        ]
        for p in fast_phrases:
            if remove_accents(p) in norm_text:
                return 0.20

        return DEFAULT_ALPHA

    def _extract_origins_and_destinations(self, text: str) -> Tuple[Optional[str], Optional[str]]:
        origin: Optional[str] = None
        destination: Optional[str] = None

        patterns = [
            r"từ\s+(?P<orig>.+?)\s+(?:đến|tới|qua|đi|về|sang)\s+(?P<dest>.+)",
            r"đi từ\s+(?P<orig>.+?)\s+(?:đến|tới|qua|đi|về|sang)\s+(?P<dest>.+)",
            r"(?P<orig>.+?)\s*->\s*(?P<dest>.+)",
            r"đi\s+(?P<dest>.+?)\s+từ\s+(?P<orig>.+)",
        ]

        cleaned = re.sub(r"(?:lúc|vao luc|bay giờ|hôm nay|ngày mai|\d{1,2}h(\d{2})?|\d{1,2}:\d{2}).*", "", text, flags=re.IGNORECASE)

        for pat in patterns:
            match = re.search(pat, cleaned, re.IGNORECASE)
            if match:
                groups = match.groupdict()
                origin = groups.get("orig")
                destination = groups.get("dest")
                break

        if not destination and not origin:
            single_dest_patterns = [
                r"(?:đến|tới|đi)\s+(?P<dest>.+)",
            ]
            for pat in single_dest_patterns:
                match = re.search(pat, cleaned, re.IGNORECASE)
                if match:
                    destination = match.groupdict().get("dest")
                    break

        if not destination and not origin:
            destination = cleaned

        origin = self._clean_location_string(origin)
        destination = self._clean_location_string(destination)

        return origin, destination

    def _clean_location_string(self, loc: Optional[str]) -> Optional[str]:
        if not loc:
            return None
        loc_clean = re.sub(
            r"(?:,|\s+)(?:lúc|vào lúc|bằng xe|đi xe|xe tay ga|xe máy|xe số|tay ga|ô tô|alpha|né ngập|tránh ngập|nhanh nhất|giúp|nhé).*$",
            "",
            loc,
            flags=re.IGNORECASE,
        )
        loc_clean = loc_clean.strip(" ,.-")
        return loc_clean if loc_clean else None

    def _resolve_location(self, loc_str: Optional[str]) -> Optional[str]:
        if not loc_str:
            return None

        norm = remove_accents(loc_str.lower())
        for alias_key, canonical in BINH_THANH_ALIASES.items():
            if alias_key in norm:
                return canonical

        resolved_street = self.street_resolver.resolve(loc_str)
        if resolved_street:
            return resolved_street

        return loc_str.strip()


def parse_user_query(
    text: str,
    *,
    use_llm: bool = False,
    reference_time: Optional[datetime] = None,
    auto_translate: bool = False,
) -> Dict[str, Any]:
    parser = UserQueryParser()
    return parser.parse(
        text,
        use_llm=use_llm,
        reference_time=reference_time,
        auto_translate=auto_translate,
    )