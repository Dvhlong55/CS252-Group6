"""LLM-Powered Hazard Extractor with Resilient Deterministic Fallback.

Extracts structured hazard parameters from raw Vietnamese traffic feeds, social
media reports, and municipal logs into standardized `ParsedHazardReport` objects.

Features:
- Multi-provider Cloud LLM: Gemini REST API + OpenAI Chat Completions endpoint.
- High-precision deterministic NLP parser for 100% offline testing and zero-crash.
- Idiomatic Vietnamese depth detection ('ngập nửa bánh xe', 'lút bô', 'xâm xấp').
- Automated severity mapping and confidence attribution.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any

from .models import (
    HazardType,
    LLMExtractionResult,
    ParsedHazardReport,
    SeverityLevel,
)
from .offline_synonyms import (
    FLOOD_DEPTH_SLANG_RULES,
    HAZARD_TYPE_REGEXES,
    MAX_PHYSICAL_FLOOD_DEPTH_M,
    classify_hazard_noise,
    has_deictic_here,
    mentions_explicit_street_phrase,
    sanitize_prompt_injection,
)
from .street_resolver import BinhThanhStreetResolver, remove_accents

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Bạn là trợ lý AI chuyên bóc tách thông tin sự cố giao thông đô thị tại Quận Bình Thạnh, TP.HCM.
Nhiệm vụ: Phân tích đoạn tin báo tiếng Việt và xuất ra DUY NHẤT một chuỗi JSON hợp lệ:
{
  "street_name": "Tên đường chính xác hoặc rỗng nếu là tin rác",
  "hazard_type": "FLOOD" | "POTHOLE" | "CONSTRUCTION" | "ACCIDENT" | "NONE",
  "depth_m": 0.35,
  "severity": "LOW" | "MEDIUM" | "HIGH" | "CRITICAL",
  "location_desc": "Mô tả chi tiết vị trí hoặc mốc địa danh",
  "confidence": 0.95
}
Quy đổi ngầm định nếu nhắc đến tiếng lóng:
- 'xâm xấp', 'ngập mắt cá': 0.10m
- 'nửa bánh xe', 'gần nửa bánh xe', 'nửa bánh': 0.30m
- 'lút bô', 'ngập ống xả': 0.35m
- 'tới đầu gối', 'ngập lút bánh': 0.45m - 0.50m
Quy tắc chống tin rác / dự báo mơ hồ / thiếu địa chỉ:
- Nếu câu nhập chỉ than phiền thời tiết chung chung (VD: 'Trời mưa to quá'), chỉ là dự báo/nguy cơ chưa xảy ra (VD: 'dự báo mưa lớn', 'nguy cơ ngập'), đường đã hết ngập/khô ráo, không nêu rõ tên đường/địa danh cụ thể, hoặc không mô tả sự cố giao thông đang xảy ra -> trả về:
  {"street_name": "", "hazard_type": "NONE", "depth_m": 0.0, "severity": "LOW", "location_desc": "", "confidence": 0.0}.
Chỉ trả về JSON thuần túy, không có markdown codeblock hay lời giải thích."""


def calculate_severity(
    hazard_type: HazardType,
    depth_m: float,
    norm_text: str = "",
) -> SeverityLevel:
    """Consolidated helper evaluating hazard severity without duplicate branches."""
    if hazard_type == HazardType.FLOOD:
        if depth_m >= 0.40 or any(
            w in norm_text
            for w in ("chet may", "nguy hiem", "te liet", "khong the di")
        ):
            return SeverityLevel.CRITICAL
        if depth_m >= 0.25 or any(
            w in norm_text for w in ("ngap sau", "ket xe nang", "un tac")
        ):
            return SeverityLevel.HIGH
        if depth_m >= 0.10:
            return SeverityLevel.MEDIUM
        return SeverityLevel.LOW

    if any(w in norm_text for w in ("nguy hiem", "te liet", "chan duong")):
        return SeverityLevel.CRITICAL
    return SeverityLevel.MEDIUM


class LLMHazardParser:
    """Robust dual-mode parser for unstructured Vietnamese hazard texts."""

    def __init__(
        self,
        api_key: str | None = None,
        provider: str = "auto",
        resolver: BinhThanhStreetResolver | None = None,
    ) -> None:
        self.api_key = (
            api_key
            or os.getenv("GEMINI_API_KEY")
            or os.getenv("OPENAI_API_KEY")
            or os.getenv("LLM_API_KEY")
        )
        self.provider = provider
        self.resolver = (
            resolver if resolver is not None else BinhThanhStreetResolver()
        )

    def parse(
        self,
        text: str,
        timestamp: float | None = None,
        offline_only: bool = False,
        *,
        lat: float | None = None,
        lon: float | None = None,
        use_geocoder: bool = False,
    ) -> ParsedHazardReport:
        """Parse raw text report into verified/standardized ParsedHazardReport."""
        ts = timestamp if timestamp is not None else time.time()
        clean_text = (text or "").strip()

        if not clean_text:
            return ParsedHazardReport(
                street_name="Không rõ",
                hazard_type=HazardType.OTHER,
                timestamp=ts,
                confidence=0.0,
                raw_text="",
            )

        sanitized_text, _, _ = sanitize_prompt_injection(clean_text)
        noise_reason = classify_hazard_noise(sanitized_text)
        if noise_reason is not None or not sanitized_text:
            return ParsedHazardReport(
                street_name="Không rõ",
                hazard_type=HazardType.OTHER,
                depth_m=0.0,
                severity=SeverityLevel.LOW,
                location_desc=noise_reason or "prompt_injection",
                latitude=None,
                longitude=None,
                timestamp=ts,
                confidence=0.0,
                raw_text=clean_text,
                verified=False,
                edge_ids=[],
            )

        extracted: dict[str, Any] | None = None
        pin_loc = (
            self.resolver.resolve_from_coords(lat, lon)
            if (lat is not None and lon is not None)
            else None
        )
        allow_pin_fallback = (
            not mentions_explicit_street_phrase(sanitized_text)
            or has_deictic_here(sanitized_text)
        )
        effective_pin = pin_loc if allow_pin_fallback else None

        # 1. Try Live LLM API if configured and not bypassed for offline fallback
        if self.api_key and not offline_only:
            try:
                extracted = self._extract_with_llm(sanitized_text)
            except Exception as e:
                logger.warning(
                    "LLM API call failed, falling back to local NLP extractor: %s",
                    e,
                )
                extracted = None

        # 2. Resilient Deterministic NLP Extractor (Offline / Fallback / Testing)
        if not extracted:
            extracted = self._extract_rule_based(
                sanitized_text, resolved_override=effective_pin, use_geocoder=use_geocoder
            )

        # 3. Geo-resolve with local DB, optional teammate geocoder, or GPS pin reverse OSM
        h_type_raw = str(extracted.get("hazard_type", "NONE")).strip().upper()
        conf_val = float(extracted.get("confidence", 0.0))
        full_mention = f"{extracted.get('street_name', '')} {sanitized_text}".strip()
        resolved_loc = (
            self.resolver.resolve(full_mention, use_geocoder=use_geocoder)
            or effective_pin
        )

        if h_type_raw in ("NONE", "OTHER", "") or not resolved_loc or conf_val <= 0.0:
            reject_tag = (
                "unknown_street"
                if (h_type_raw not in ("NONE", "OTHER", "") and not resolved_loc)
                else "no_hazard_detected"
            )
            return ParsedHazardReport(
                street_name="Không rõ",
                hazard_type=HazardType.OTHER,
                depth_m=0.0,
                severity=SeverityLevel.LOW,
                location_desc=reject_tag,
                latitude=None,
                longitude=None,
                timestamp=ts,
                confidence=0.0,
                raw_text=clean_text,
                verified=False,
                edge_ids=[],
            )

        h_type = HazardType.from_string(h_type_raw)
        depth_val = min(
            MAX_PHYSICAL_FLOOD_DEPTH_M,
            max(0.0, float(extracted.get("depth_m", 0.0))),
        )

        # Evaluate severity using consolidated helper
        norm_content = remove_accents(clean_text)
        sev_val = calculate_severity(h_type, depth_val, norm_content)

        return ParsedHazardReport(
            street_name=resolved_loc.canonical_name,
            hazard_type=h_type,
            depth_m=round(depth_val, 2),
            severity=sev_val,
            location_desc=extracted.get("location_desc", clean_text[:60]),
            latitude=resolved_loc.latitude,
            longitude=resolved_loc.longitude,
            timestamp=ts,
            confidence=conf_val,
            raw_text=clean_text,
            verified=False,  # Needs Duy's consensus filter
            edge_ids=list(resolved_loc.candidate_edge_ids),
        )

    def parse_batch(
        self, reports: list[str | dict[str, Any]]
    ) -> list[ParsedHazardReport]:
        """Parse multiple incident reports in batch."""
        results: list[ParsedHazardReport] = []
        for item in reports:
            if isinstance(item, str):
                results.append(self.parse(item))
            elif isinstance(item, dict):
                text = item.get("text") or item.get("content") or ""
                t = float(item.get("timestamp", time.time()))
                results.append(self.parse(text, timestamp=t))
        return results

    def _extract_with_llm(self, text: str) -> dict[str, Any]:
        """Dispatch structured completion to Gemini or OpenAI compatible endpoints."""
        is_openai = (
            self.provider == "openai"
            or os.getenv("OPENAI_API_KEY")
            or (self.api_key and self.api_key.startswith("sk-"))
        )

        if is_openai:
            return self._extract_with_openai(text)
        return self._extract_with_gemini(text)

    def _extract_with_gemini(self, text: str) -> dict[str, Any]:
        """Call Gemini REST API with JSON schema enforcement."""
        import requests

        key = self.api_key or os.getenv("GEMINI_API_KEY")
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={key}"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": (
                                f"{SYSTEM_PROMPT}\n\nTin báo giao thông: {text}"
                            )
                        }
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        res = requests.post(url, json=payload, timeout=2.0)
        res.raise_for_status()
        data = res.json()
        raw_out = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_out)
        return LLMExtractionResult(**parsed).model_dump()

    def _extract_with_openai(self, text: str) -> dict[str, Any]:
        """Call OpenAI compatible Chat Completions API with json_object response format."""
        import requests

        key = self.api_key or os.getenv("OPENAI_API_KEY")
        base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        url = f"{base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Tin báo giao thông: {text}"},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.1,
        }
        res = requests.post(url, headers=headers, json=payload, timeout=2.0)
        res.raise_for_status()
        data = res.json()
        raw_out = data["choices"][0]["message"]["content"]
        parsed = json.loads(raw_out)
        return LLMExtractionResult(**parsed).model_dump()

    def _extract_rule_based(
        self,
        text: str,
        *,
        resolved_override: Any | None = None,
        use_geocoder: bool = False,
    ) -> dict[str, Any]:
        """Deterministic rule-based Vietnamese parser with spam rejection."""
        norm = remove_accents(text)
        resolved = (
            self.resolver.resolve(text, use_geocoder=use_geocoder)
            or resolved_override
        )

        # 1. Detect Hazard Type strictly (no blind flood default)
        h_type = "NONE"
        if HAZARD_TYPE_REGEXES["POTHOLE"].search(norm):
            h_type = "POTHOLE"
        elif HAZARD_TYPE_REGEXES["CONSTRUCTION"].search(norm):
            h_type = "CONSTRUCTION"
        elif HAZARD_TYPE_REGEXES["ACCIDENT"].search(norm):
            h_type = "ACCIDENT"
        elif re.search(r"\b(?:lụt|lũ)\b", text, re.IGNORECASE) or HAZARD_TYPE_REGEXES["FLOOD"].search(norm):
            h_type = "FLOOD"

        # Reject noise / spam / general weather chat lacking street or hazard
        if resolved is None or h_type == "NONE":
            return {
                "street_name": "",
                "hazard_type": "NONE" if h_type == "NONE" else h_type,
                "depth_m": 0.0,
                "severity": "LOW",
                "location_desc": "",
                "confidence": 0.0,
            }

        # 2. Detect Water Depth (in metres) with comma-decimal & Vietnamese slang support
        depth_m = 0.0
        if h_type == "FLOOD":
            cm_match = re.search(
                r"(\d+(?:[.,]\d+)?)\s*(?:cm|xang\s*ti|centimet|phan)\b", norm
            )
            tac_match = re.search(r"(\d+(?:[.,]\d+)?)\s*tac\b", norm)
            m_match = re.search(
                r"(\d+(?:[.,]\d+)?)\s*(?:m|met|meter)(?![a-z0-9])", norm
            )
            raw_num_match = re.search(
                r"(?:ngap|lut|sau)\s*(\d+(?:[.,]\d+)?)(?!\s*(?:doan|tuyen|duong|xe|diem|gio|phut|ngay|thang))",
                norm,
            )

            if cm_match:
                depth_m = float(cm_match.group(1).replace(",", ".")) / 100.0
            elif tac_match:
                depth_m = float(tac_match.group(1).replace(",", ".")) * 0.10
            elif m_match:
                val = float(m_match.group(1).replace(",", "."))
                depth_m = val if val <= MAX_PHYSICAL_FLOOD_DEPTH_M else val / 100.0
            elif raw_num_match:
                val = float(raw_num_match.group(1).replace(",", "."))
                depth_m = val if val <= MAX_PHYSICAL_FLOOD_DEPTH_M else val / 100.0
            else:
                depth_m = 0.25
                for slang_depth, phrases in FLOOD_DEPTH_SLANG_RULES:
                    if any(w in norm for w in phrases):
                        depth_m = slang_depth
                        break
            depth_m = min(MAX_PHYSICAL_FLOOD_DEPTH_M, max(0.0, depth_m))

        severity = calculate_severity(
            HazardType.from_string(h_type), depth_m, norm
        )

        return {
            "street_name": resolved.canonical_name,
            "hazard_type": h_type,
            "depth_m": depth_m,
            "severity": severity.value,
            "location_desc": text[:80],
            "confidence": 0.95,
        }


_DEFAULT_PARSER = LLMHazardParser()


def parse_hazard_input(
    text: str,
    *,
    use_llm: bool = False,
    parser: LLMHazardParser | None = None,
    lat: float | None = None,
    lon: float | None = None,
    use_geocoder: bool = False,
) -> dict[str, Any]:
    """Lightweight intermediate API for Week 08 UI & P7 Consensus integration.

    Accepts raw Vietnamese text from UI Textbox and returns a standardized dict:
        {street, depth_cm, hazard_type, lat, lon, ...}
    Supports optional GPS pin (lat, lon) via OpenStreetMap Nominatim Reverse API
    and optional forward geocoding via teammate's Photon/OSM geocoder.
    Automatically ignores spam/noise reports lacking a valid address or hazard
    keyword (e.g., 'Trời mưa to quá') within < 0.2 seconds.
    """
    active_parser = parser if parser is not None else _DEFAULT_PARSER
    if parser is not None:
        report = active_parser.parse(
            text, lat=lat, lon=lon, use_geocoder=use_geocoder
        )
    else:
        report = active_parser.parse(
            text,
            offline_only=not use_llm,
            lat=lat,
            lon=lon,
            use_geocoder=use_geocoder,
        )

    if (
        report.confidence <= 0.0
        or report.latitude is None
        or report.longitude is None
        or report.hazard_type == HazardType.OTHER
    ):
        return {
            "street": None,
            "depth_cm": 0,
            "hazard_type": "NONE",
            "lat": None,
            "lon": None,
            "street_name": None,
            "depth_m": 0.0,
            "latitude": None,
            "longitude": None,
            "severity": "NONE",
            "confidence": 0.0,
            "timestamp": report.timestamp,
            "edge_ids": [],
            "is_valid": False,
            "ignored": True,
            "rejection_reason": report.location_desc or "no_hazard_detected",
            "raw_text": (text or "").strip(),
        }

    depth_cm_val = int(round(report.depth_m * 100))
    return {
        "street": report.street_name,
        "depth_cm": depth_cm_val,
        "hazard_type": report.hazard_type.value,
        "lat": report.latitude,
        "lon": report.longitude,
        "street_name": report.street_name,
        "depth_m": report.depth_m,
        "latitude": report.latitude,
        "longitude": report.longitude,
        "coordinates": [report.latitude, report.longitude],
        "severity": report.severity.value,
        "confidence": report.confidence,
        "timestamp": report.timestamp,
        "edge_ids": report.edge_ids,
        "is_valid": True,
        "ignored": False,
        "raw_text": report.raw_text,
    }


# Compatibility alias
LLMReportExtractor = LLMHazardParser
