from __future__ import annotations

import logging
import os
import re
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from .offline_synonyms import (
    ALPHA_BALANCED_PHRASES,
    ALPHA_SAFE_PHRASES,
    ALPHA_URGENT_PHRASES,
    BINH_THANH_ALIASES,
    PROMPT_INJECTION_PATTERNS,
    VEHICLE_ALIASES,
    is_known_hcmc_area,
    match_location_alias,
    match_vehicle_alias,
    mentions_explicit_street_phrase,
    sanitize_prompt_injection,
)
from .street_resolver import BinhThanhStreetResolver, remove_accents

logger = logging.getLogger("smartroute.hazard_parser.query_parser")

DEFAULT_VEHICLE = "SCOOTER_AUTO"
DEFAULT_H_SAFE = 0.20

# QĐ5: alpha is the time-priority factor in [ALPHA_MIN, 1]; large alpha = faster.
ALPHA_MIN = 0.20
ALPHA_MODES: Dict[str, float] = {"SAFE": 0.30, "BALANCED": 0.60, "URGENT": 0.85}
DEFAULT_ALPHA = ALPHA_MODES["BALANCED"]

# QĐ3B: same four classes and H_safe (m) as routing_config.yaml / routing.types.Vehicle.
VEHICLE_CONFIGS: Dict[str, Tuple[str, float]] = {
    "SCOOTER_AUTO": ("SCOOTER_AUTO", 0.20),
    "SEDAN": ("SEDAN", 0.25),
    "MOTORBIKE_MANUAL": ("MOTORBIKE_MANUAL", 0.30),
    "SUV": ("SUV", 0.50),
}

# Legacy and report spellings of vehicle_class (2.1: scooter, sedan, manual_moto, suv).
VEHICLE_CLASS_ALIASES: Dict[str, str] = {
    "SCOOTER": "SCOOTER_AUTO",
    "SCOOTER_AUTO": "SCOOTER_AUTO",
    "SEDAN": "SEDAN",
    "MANUAL_MOTO": "MOTORBIKE_MANUAL",
    "MOTORBIKE_MANUAL": "MOTORBIKE_MANUAL",
    "SUV": "SUV",
    "SUV_PICKUP": "SUV",
}


def normalize_vehicle_class(value: Any) -> Optional[str]:
    """Map any accepted vehicle_class spelling to the routing enum name, else None."""
    if value is None:
        return None
    return VEHICLE_CLASS_ALIASES.get(str(value).strip().upper())


# VEHICLE_ALIASES and BINH_THANH_ALIASES are imported from offline_synonyms.py
# (preserving full module-level re-export compatibility).

LLM_QUERY_PROMPT = """Bạn trích xuất truy vấn tìm đường tại Bình Thạnh, TP.HCM. Chỉ trả về một JSON:
{{"origin": str|null, "destination": str|null, "departure_time": "HH:MM"|null,
 "vehicle_class": "SCOOTER_AUTO"|"SEDAN"|"MOTORBIKE_MANUAL"|"SUV",
 "alpha": số trong [0.20, 1]}}
alpha là mức ưu tiên thời gian: 0.30 = ưu tiên an toàn/né ngập, 0.60 = cân bằng (mặc định), 0.85 = đang gấp.
Không trả ngưỡng chịu ngập. Giờ hiện tại {now}. Câu: {text}"""


class UserQueryGuardrails:
    PROMPT_INJECTION_PATTERNS = PROMPT_INJECTION_PATTERNS

    TIME_REGEX = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

    @classmethod
    def sanitize_text(cls, text: str) -> Tuple[str, bool]:
        """Strip prompt-injection and safety-override payloads."""
        sanitized, matched, _ = sanitize_prompt_injection(text or "")
        return sanitized, matched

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

        if not alpha_float == alpha_float:  # NaN
            warnings.append(f"Alpha is NaN, defaulting to {DEFAULT_ALPHA}")
            alpha_float = DEFAULT_ALPHA
            guardrails_passed = False
        elif alpha_float < ALPHA_MIN:
            warnings.append(f"Alpha {alpha_float} below alpha_min {ALPHA_MIN}. Clamped.")
            alpha_float = ALPHA_MIN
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

        raw_vehicle = parsed_data.get("vehicle_class", parsed_data.get("vehicle"))
        vehicle = normalize_vehicle_class(raw_vehicle)
        if vehicle is None:
            warnings.append(f"Unknown vehicle tier '{raw_vehicle}', defaulting to {DEFAULT_VEHICLE}")
            vehicle = DEFAULT_VEHICLE
            guardrails_passed = False
        # H_safe is never taken from the LLM or prompt injection: deterministic lookup (QĐ3B, QĐ16).
        if (
            injection_found
            or parsed_data.get("parser_mode") == "llm_guarded"
            or parsed_data.get("H_safe") is None
        ):
            h_safe_float = VEHICLE_CONFIGS[vehicle][1]

        origin_val = parsed_data.get("origin")
        dest_val = parsed_data.get("destination")
        origin_verified = parsed_data.get("origin_verified", True)
        dest_verified = parsed_data.get("destination_verified", True)
        if origin_val and origin_verified is False:
            warnings.append(f"Unrecognized origin '{origin_val}': street not verified on OpenStreetMap.")
            guardrails_passed = False
        if dest_val and dest_verified is False:
            warnings.append(f"Unrecognized destination '{dest_val}': street not verified on OpenStreetMap.")
            guardrails_passed = False

        validated = {
            "origin": origin_val,
            "destination": dest_val,
            "origin_verified": bool(origin_verified) if origin_val else True,
            "destination_verified": bool(dest_verified) if dest_val else True,
            "departure_time": dep_time,
            "vehicle": vehicle,
            "vehicle_class": vehicle,
            "vehicle_raw": parsed_data.get("vehicle_raw"),
            "H_safe": round(h_safe_float, 3),
            "alpha": round(alpha_float, 3),
            "alpha_mode": next(
                (name for name, value in ALPHA_MODES.items() if abs(value - alpha_float) < 1e-9),
                "CUSTOM",
            ),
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
        """QĐ16 step 1: LLM semantic parser returning strict JSON, or None.

        Gemini (responseMimeType=application/json) or an OpenAI-compatible
        endpoint, with a short timeout so the regex fallback takes over on
        network loss. The LLM never sets H_safe; guardrails clamp everything.
        """
        import json

        import requests

        cleaned, _ = UserQueryGuardrails.sanitize_text(text or "")
        prompt = LLM_QUERY_PROMPT.format(now=reference_time.strftime("%H:%M"), text=cleaned)
        timeout = float(os.environ.get("SMARTROUTE_LLM_TIMEOUT_S", "2.0"))
        if os.environ.get("OPENAI_API_KEY"):
            res = requests.post(
                os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1") + "/chat/completions",
                headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                json={
                    "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=timeout,
            )
            res.raise_for_status()
            raw = res.json()["choices"][0]["message"]["content"]
        else:
            model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
            res = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                params={"key": os.environ.get("GEMINI_API_KEY", "")},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
                },
                timeout=timeout,
            )
            res.raise_for_status()
            raw = res.json()["candidates"][0]["content"]["parts"][0]["text"]
        data = json.loads(raw)
        if not isinstance(data, dict):
            return None
        raw_vc = data.get("vehicle_class")
        vehicle = (
            DEFAULT_VEHICLE
            if raw_vc is None or str(raw_vc).strip() == ""
            else (normalize_vehicle_class(raw_vc) or str(raw_vc))
        )
        dep_time = data.get("departure_time")
        if dep_time is None or str(dep_time).strip() == "":
            dep_time = reference_time.strftime("%H:%M")
        resolved_origin, origin_verified = self._resolve_location_with_status(data.get("origin"))
        resolved_destination, dest_verified = self._resolve_location_with_status(data.get("destination"))
        return {
            "origin": resolved_origin,
            "destination": resolved_destination,
            "origin_verified": origin_verified,
            "destination_verified": dest_verified,
            "departure_time": dep_time,
            "vehicle": vehicle,
            "vehicle_raw": raw_vc,
            "H_safe": None,
            "alpha": data.get("alpha", DEFAULT_ALPHA),
            "warnings": [],
        }

    def _regex_fallback_parse(self, text: str, reference_time: datetime) -> Dict[str, Any]:
        cleaned_text, _ = UserQueryGuardrails.sanitize_text(text or "")
        warnings: list[str] = []

        departure_time = self._extract_departure_time(cleaned_text, reference_time)
        vehicle, vehicle_raw, h_safe_override = self._extract_vehicle_and_clearance(cleaned_text)
        
        default_h_safe = VEHICLE_CONFIGS[vehicle][1]
        h_safe = h_safe_override if h_safe_override is not None else default_h_safe
        alpha = self._extract_alpha(cleaned_text)
        
        origin, destination = self._extract_origins_and_destinations(cleaned_text)

        resolved_origin, origin_verified = self._resolve_location_with_status(origin)
        resolved_destination, dest_verified = self._resolve_location_with_status(destination)

        return {
            "origin": resolved_origin,
            "destination": resolved_destination,
            "origin_verified": origin_verified,
            "destination_verified": dest_verified,
            "departure_time": departure_time,
            "vehicle": vehicle,
            "vehicle_raw": vehicle_raw,
            "H_safe": h_safe,
            "alpha": alpha,
            "warnings": warnings,
        }

    def _extract_departure_time(self, text: str, ref_time: datetime) -> str:
        norm_text = remove_accents((text or "").lower())

        if any(
            re.search(rf"(?<!\w){re.escape(p)}(?!\w)", norm_text)
            for p in ("bay gio", "ngay bay gio", "hien tai", "luc nay", "tuc thi", "ngay lap tuc", "bh")
        ):
            return ref_time.strftime("%H:%M")

        match_delta = re.search(r"(\d+)\s*(phut|p|tieng|h|gio)\s*(nua|sau)\b", norm_text)
        if match_delta:
            val = int(match_delta.group(1))
            unit = match_delta.group(2)
            delta = timedelta(minutes=val) if unit in ("phut", "p") else timedelta(hours=val)
            return (ref_time + delta).strftime("%H:%M")

        if re.search(r"\b(?:nua\s+(?:tieng|gio)\s+nua)\b", norm_text):
            return (ref_time + timedelta(minutes=30)).strftime("%H:%M")
        if re.search(r"\bmot\s+(?:tieng|gio)\s+nua\b", norm_text):
            return (ref_time + timedelta(hours=1)).strftime("%H:%M")

        # Handle "6h kém 15" / "6 giờ kém 15 chiều"
        match_kem = re.search(
            r"(?<!\d)(\d{1,2})\s*(?:h|g|gio)\s*kem\s*(\d{1,2})(?:\s*(sang|trua|chieu|toi|dem|khuya))?\b",
            norm_text,
        )
        if match_kem:
            hour, minus_min = int(match_kem.group(1)), int(match_kem.group(2))
            period = match_kem.group(3)
            if period in ("chieu", "toi", "dem") and hour < 12:
                hour += 12
            elif period in ("sang", "khuya") and hour == 12:
                hour = 0
            total_min = (hour * 60 - minus_min) % (24 * 60)
            return f"{total_min // 60:02d}:{total_min % 60:02d}"

        # Handle "5h rưỡi" / "17 giờ rưỡi" / "5h30 chiều" / "5:30pm" / "17g30"
        match_time = re.search(
            r"(?<!\d)(\d{1,2})(?:(?:h|g)(\d{2})?|:(\d{2})|\s*gio(?:\s*(\d{2}))?|\s*(am|pm)\b)(?:\s*(ruoi)\b)?(?:\s*(am|pm|sang|trua|chieu|toi|dem|khuya)\b)?",
            norm_text,
        )
        if match_time:
            hour = int(match_time.group(1))
            if match_time.group(6) == "ruoi":
                minute = 30
            else:
                minute = int(match_time.group(2) or match_time.group(3) or match_time.group(4) or 0)
            period = match_time.group(5) or match_time.group(7)
            if period in ("pm", "chieu", "toi", "dem") and hour < 12:
                hour += 12
            elif period in ("am", "sang", "khuya") and hour == 12:
                hour = 0
            if 0 <= hour <= 23 and 0 <= minute <= 59:
                return f"{hour:02d}:{minute:02d}"

        return ref_time.strftime("%H:%M")

    def _extract_vehicle_and_clearance(self, text: str) -> Tuple[str, Optional[str], Optional[float]]:
        norm_text = remove_accents((text or "").lower())
        h_safe_override: Optional[float] = None

        match_clearance = re.search(
            r"(?:gam cao|chiu ngap)\s*(\d+(?:[.,]\d+)?)\s*(cm|m|met|phan)\b", norm_text
        )
        if match_clearance:
            val = float(match_clearance.group(1).replace(",", "."))
            unit = match_clearance.group(2)
            h_safe_override = val / 100.0 if unit in ("cm", "phan") else val

        # Strip explicit clearance clause before alias lookup so "gầm cao 35cm" doesn't override "Vios" to SUV
        alias_text = re.sub(
            r"(?:gam cao|chiu ngap)\s*\d+(?:[.,]\d+)?\s*(?:cm|m|met|phan)\b", " ", norm_text
        )
        vehicle_raw, matched_tier = match_vehicle_alias(alias_text)
        found_tier = matched_tier or DEFAULT_VEHICLE
        return found_tier, vehicle_raw, h_safe_override

    def _extract_alpha(self, text: str) -> float:
        """QĐ5 modes: Safe 0.30 (avoid water), Balanced 0.60 (default), Urgent 0.85."""
        norm_text = remove_accents((text or "").lower())

        match_explicit = re.search(r"\balpha\s*(?:=|la)?\s*([-+]?\d+(?:\.\d+)?)", norm_text)
        if match_explicit:
            try:
                return float(match_explicit.group(1))
            except ValueError:
                pass

        if any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", norm_text) for p in ALPHA_SAFE_PHRASES):
            return ALPHA_MODES["SAFE"]
        if any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", norm_text) for p in ALPHA_URGENT_PHRASES):
            return ALPHA_MODES["URGENT"]
        if any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", norm_text) for p in ALPHA_BALANCED_PHRASES):
            return ALPHA_MODES["BALANCED"]
        return DEFAULT_ALPHA

    def _extract_origins_and_destinations(self, text: str) -> Tuple[Optional[str], Optional[str]]:
        origin: Optional[str] = None
        destination: Optional[str] = None

        patterns = [
            r"(?:đi|di)\s+(?:từ|tu)\s+(?P<orig>.+?)\s+(?:đến|den|tới|toi|qua|đi|di|về|ve|sang)\s+(?P<dest>.+)",
            r"(?:^|[\s,])(?:từ|tu)\s+(?P<orig>.+?)\s+(?:đến|den|tới|toi|qua|đi|di|về|ve|sang)\s+(?P<dest>.+)",
            r"(?:^|[\s,])(?:ở|o)\s+(?P<orig>.+?)\s+(?:(?:muốn|muon)\s+)?(?:đến|den|tới|toi|qua|đi|di|về|ve|sang)\s+(?P<dest>.+)",
            r"(?P<orig>.+?)\s*->\s*(?P<dest>.+)",
            r"(?:đi|di)\s+(?P<dest>.+?)\s+(?:từ|tu)\s+(?P<orig>.+)",
            r"(?:from\s+)?(?P<orig>.+?)\s+\bto\b\s+(?P<dest>.+)",
        ]

        # Drop time/parameter clauses so "Tầm 17h00 chạy Vision từ A qua B" keeps A and B cleanly.
        cleaned = re.sub(
            r"(?:\b(?:vào lúc|vao luc|lúc|luc|tầm|tam|khoảng|khoang|hôm nay|hom nay|ngày mai|ngay mai)\s*)?"
            r"\d{1,2}\s*(?:h|g|:|giờ|gio)\s*(?:\d{2}|rưỡi|ruoi|kém\s*\d{1,2}|kem\s*\d{1,2})?(?:\s*(?:am|pm|sáng|sang|trưa|trua|chiều|chieu|tối|toi|đêm|dem|khuya))?",
            " ",
            text,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"\b(?:\d+\s*(?:phút|phut|p|tiếng|tieng|giờ|gio|h)\s*(?:nữa|nua|sau)|(?:nửa|nua|một|mot)\s*(?:tiếng|tieng|giờ|gio)\s*(?:nữa|nua)|ngay\s+bây\s+giờ|bây\s+giờ|bay\s+gio|hiện\s+tại|hien\s+tai|lúc\s+này|luc\s+nay|hôm\s+nay|hom\s+nay|ngày\s+mai|ngay\s+mai)\b",
            " ",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"\b(?:alpha\s*(?:=|là|la)?\s*[-+]?\d+(?:\.\d+)?|(?:gầm cao|gam cao|chịu ngập|chiu ngap)\s*\d+(?:[.,]\d+)?\s*(?:cm|m|met|mét|phân|phan))\b",
            " ",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.-")

        for pat in patterns:
            match = re.search(pat, cleaned, re.IGNORECASE)
            if match:
                groups = match.groupdict()
                origin = groups.get("orig")
                destination = groups.get("dest")
                break

        if not destination and not origin:
            single_dest_patterns = [
                r"(?:đến|den|tới|toi|đi|di)\s+(?P<dest>.+)",
            ]
            for pat in single_dest_patterns:
                match = re.search(pat, cleaned, re.IGNORECASE)
                if match:
                    destination = match.groupdict().get("dest")
                    break

        if not destination and not origin and cleaned:
            if (
                match_location_alias(cleaned)
                or self.street_resolver.resolve(cleaned)
                or is_known_hcmc_area(cleaned)
                or mentions_explicit_street_phrase(cleaned)
            ):
                destination = cleaned

        origin = self._clean_location_string(origin)
        destination = self._clean_location_string(destination)

        return origin, destination

    def _clean_location_string(self, loc: Optional[str]) -> Optional[str]:
        if not loc:
            return None
        loc_clean = re.sub(
            r"(?:,|\s+)(?:lúc|luc|vào lúc|vao luc|bằng xe|bang xe|bằng|bang|đi xe|di xe|chạy xe|chay xe|xe tay ga|xe máy|xe may|xe số|xe so|tay ga|ô tô|o to|alpha|né ngập|ne ngap|tránh ngập|tranh ngap|nhanh nhất|nhanh nhat|ưu tiên|uu tien|an toàn|an toan|cân bằng|can bang|đang gấp|dang gap|đi gấp|di gap|gầm cao|gam cao|chịu ngập|chiu ngap|nhưng|nhung|giúp|giup|nhé|nhe)\b.*$",
            "",
            loc,
            flags=re.IGNORECASE,
        )
        loc_clean = loc_clean.strip(" ,.-")
        return loc_clean if loc_clean else None

    def _resolve_location_with_status(self, loc_str: Optional[str]) -> Tuple[Optional[str], bool]:
        if not loc_str:
            return None, True

        canonical_alias = match_location_alias(loc_str)
        if canonical_alias:
            return canonical_alias, True

        resolved_street = self.street_resolver.resolve(loc_str)
        if resolved_street:
            return resolved_street.canonical_name, True

        if is_known_hcmc_area(loc_str):
            return loc_str.strip(), True

        return loc_str.strip(), False

    def _resolve_location(self, loc_str: Optional[str]) -> Optional[str]:
        resolved, _ = self._resolve_location_with_status(loc_str)
        return resolved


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