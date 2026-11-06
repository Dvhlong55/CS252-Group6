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
from .street_resolver import BinhThanhStreetResolver, remove_accents

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Bạn là trợ lý AI chuyên bóc tách thông tin sự cố giao thông đô thị tại TP.HCM.
Nhiệm vụ: Phân tích đoạn tin báo tiếng Việt và xuất ra DUY NHẤT một chuỗi JSON hợp lệ:
{
  "street_name": "Tên đường chính xác",
  "hazard_type": "FLOOD" | "POTHOLE" | "CONSTRUCTION" | "ACCIDENT",
  "depth_m": 0.35,
  "severity": "LOW" | "MEDIUM" | "HIGH" | "CRITICAL",
  "location_desc": "Mô tả chi tiết vị trí hoặc mốc địa danh",
  "confidence": 0.95
}
Quy đổi ngầm định nếu nhắc đến tiếng lóng:
- 'xâm xấp', 'ngập mắt cá': 0.10m
- 'nửa bánh xe', 'nửa bánh': 0.30m
- 'lút bô', 'ngập ống xả': 0.35m
- 'tới đầu gối', 'ngập lút bánh': 0.45m - 0.50m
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
        self, text: str, timestamp: float | None = None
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

        extracted: dict[str, Any] | None = None

        # 1. Try Live LLM API if configured
        if self.api_key:
            try:
                extracted = self._extract_with_llm(clean_text)
            except Exception as e:
                logger.warning(
                    "LLM API call failed, falling back to local NLP extractor: %s",
                    e,
                )
                extracted = None

        # 2. Resilient Deterministic NLP Extractor (Offline / Fallback / Testing)
        if not extracted:
            extracted = self._extract_rule_based(clean_text)

        # 3. Geo-resolve with Binh Thanh Pilot database
        full_mention = (
            extracted.get("street_name", "") + " " + clean_text
        )
        resolved_loc = self.resolver.resolve(full_mention)
        canonical_street = (
            resolved_loc.canonical_name
            if resolved_loc
            else extracted.get("street_name", "Không rõ")
        )
        lat = resolved_loc.latitude if resolved_loc else None
        lon = resolved_loc.longitude if resolved_loc else None
        candidate_edges = (
            resolved_loc.candidate_edge_ids if resolved_loc else []
        )

        h_type = HazardType.from_string(
            str(extracted.get("hazard_type", "FLOOD"))
        )
        depth_val = float(extracted.get("depth_m", 0.0))

        # Evaluate severity using consolidated helper
        norm_content = remove_accents(clean_text)
        sev_val = calculate_severity(h_type, depth_val, norm_content)

        return ParsedHazardReport(
            street_name=canonical_street,
            hazard_type=h_type,
            depth_m=round(depth_val, 2),
            severity=sev_val,
            location_desc=extracted.get("location_desc", clean_text[:60]),
            latitude=lat,
            longitude=lon,
            timestamp=ts,
            confidence=float(extracted.get("confidence", 0.95)),
            raw_text=clean_text,
            verified=False,  # Needs Duy's consensus filter
            edge_ids=candidate_edges,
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
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-1.5-flash:generateContent?key={key}"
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
        res = requests.post(url, json=payload, timeout=8)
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
        res = requests.post(url, headers=headers, json=payload, timeout=8)
        res.raise_for_status()
        data = res.json()
        raw_out = data["choices"][0]["message"]["content"]
        parsed = json.loads(raw_out)
        return LLMExtractionResult(**parsed).model_dump()

    def _extract_rule_based(self, text: str) -> dict[str, Any]:
        """Deterministic rule-based Vietnamese parser with depth extraction."""
        norm = remove_accents(text)

        # 1. Detect Hazard Type
        h_type = "FLOOD"
        if any(w in norm for w in ("o ga", "o voi", "sut lun", "ho sau")):
            h_type = "POTHOLE"
        elif any(
            w in norm
            for w in ("lo cot", "rao chan", "thi cong", "dao duong", "chan duong")
        ):
            h_type = "CONSTRUCTION"
        elif any(w in norm for w in ("tai nan", "va cham", "lat xe", "nga xe")):
            h_type = "ACCIDENT"
        elif any(
            w in norm
            for w in ("ngap", "trieu cuong", "nuoc dang", "lut", "lut bo")
        ):
            h_type = "FLOOD"

        # 2. Detect Water Depth (in metres)
        depth_m = 0.0
        if h_type == "FLOOD":
            cm_match = re.search(
                r"(\d+(?:\.\d+)?)\s*(?:cm|xang\s*ti|centimet)", norm
            )
            m_match = re.search(
                r"(\d+(?:\.\d+)?)\s*(?:m|met|meter)(?:\s|$)", norm
            )

            if cm_match:
                depth_m = float(cm_match.group(1)) / 100.0
            elif m_match and float(m_match.group(1)) < 2.0:
                depth_m = float(m_match.group(1))
            else:
                if any(
                    w in norm
                    for w in ("lut banh", "lut ca banh", "ngang dui", "toi yen xe")
                ):
                    depth_m = 0.50
                elif any(
                    w in norm for w in ("dau goi", "toi dau goi", "ngang goi")
                ):
                    depth_m = 0.45
                elif any(
                    w in norm
                    for w in ("lut bo", "ngap ong xa", "lut ong po", "ngap po")
                ):
                    depth_m = 0.35
                elif any(
                    w in norm
                    for w in ("nua banh", "nua banh xe", "ngap nua banh")
                ):
                    depth_m = 0.30
                elif any(
                    w in norm for w in ("mat ca", "xam xap", "vung nuoc")
                ):
                    depth_m = 0.10
                else:
                    depth_m = 0.25

        resolved = self.resolver.resolve(text)
        street = resolved.canonical_name if resolved else "Bình Thạnh"
        severity = calculate_severity(
            HazardType.from_string(h_type), depth_m, norm
        )

        return {
            "street_name": street,
            "hazard_type": h_type,
            "depth_m": depth_m,
            "severity": severity.value,
            "location_desc": text[:80],
            "confidence": 0.95,
        }


# Compatibility alias
LLMReportExtractor = LLMHazardParser
