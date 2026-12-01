# Group 06 - CS252 Computational Thinking, Lab 07 Google Translate API integration
# Author: Le Quang Nguyen Phuc, MSSV 25125070

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from functools import lru_cache
from typing import Any

try:
    from googletrans import LANGUAGES as _GOOGLE_LANGUAGES  # type: ignore
except (ImportError, Exception):
    _GOOGLE_LANGUAGES = {
        "en": "english",
        "vi": "vietnamese",
        "fr": "french",
        "ja": "japanese",
        "zh-cn": "chinese (simplified)",
    }

SUPPORTED_LANGUAGES: dict[str, str] = dict(_GOOGLE_LANGUAGES)

_VIETNAMESE_DIACRITICS_REGEX = re.compile(
    r"[ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]",
    re.IGNORECASE,
)

_ENGLISH_PREPOSITIONS = re.compile(r"\b(?:from|to|at|avoid|by|in|take|go)\b", re.IGNORECASE)

_VIETNAMESE_ASCII_PHRASES = [
    r"\btu\b",
    r"\bden\b",
    r"\btoi\b",
    r"\bdi\b",
    r"\bxe\b",
    r"\bngap\b",
    r"\bluc\b",
    r"\bchieu\b",
    r"\bsang\b",
]

_VIETNAMESE_ASCII_REGEX = re.compile(
    "|".join(_VIETNAMESE_ASCII_PHRASES), re.IGNORECASE
)


def has_vietnamese_diacritics(text: str) -> bool:
    if not text:
        return False
    return bool(_VIETNAMESE_DIACRITICS_REGEX.search(text))


def looks_vietnamese_ascii(text: str) -> bool:
    if not text:
        return False
    return bool(_VIETNAMESE_ASCII_REGEX.search(text))


_TRANSLATE_CACHE: dict[tuple[str, str, str], tuple[str, str]] = {}
_TRANSLATE_CACHE_MAX = 256


def _cached_google_translate(
    text: str, dest: str, src: str, timeout_s: float
) -> tuple[str, str, str | None]:
    cache_key = (text, dest, src)
    cached = _TRANSLATE_CACHE.get(cache_key)
    if cached is not None:
        return cached[0], cached[1], None

    encoded_text = urllib.parse.quote(text)
    url = (
        f"https://translate.googleapis.com/translate_a/single"
        f"?client=gtx&sl={src}&tl={dest}&dt=t&q={encoded_text}"
    )

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as response:
            raw_data = response.read(512_000).decode("utf-8")
            parsed = json.loads(raw_data)

            translated_sentences = []
            if isinstance(parsed, list) and len(parsed) > 0 and isinstance(parsed[0], list):
                for item in parsed[0]:
                    if isinstance(item, list) and len(item) > 0 and isinstance(item[0], str):
                        translated_sentences.append(item[0])

            translated_text = "".join(translated_sentences)
            if not translated_text:
                translated_text = text

            detected_lang = src
            if (
                isinstance(parsed, list)
                and len(parsed) > 2
                and isinstance(parsed[2], str)
                and parsed[2]
            ):
                detected_lang = parsed[2]

            if len(_TRANSLATE_CACHE) >= _TRANSLATE_CACHE_MAX:
                _TRANSLATE_CACHE.pop(next(iter(_TRANSLATE_CACHE)), None)
            _TRANSLATE_CACHE[cache_key] = (translated_text, detected_lang)
            return translated_text, detected_lang, None
    except Exception as exc:
        # Never cache transient network errors permanently
        return text, src, str(exc)


_cached_google_translate.cache_clear = _TRANSLATE_CACHE.clear  # type: ignore[attr-defined]


def translate_text(
    text: str, dest: str = "vi", src: str = "auto", timeout_s: float = 5.0
) -> dict[str, Any]:
    if not text or not text.strip():
        return {
            "original_text": text,
            "translated_text": text,
            "detected_lang": dest,
            "dest_lang": dest,
            "was_translated": False,
            "provider": "passthrough_offline",
            "error": None,
        }

    translated_text, detected_lang, error = _cached_google_translate(
        text, dest, src, timeout_s
    )

    if error is not None:
        return {
            "original_text": text,
            "translated_text": text,
            "detected_lang": src,
            "dest_lang": dest,
            "was_translated": False,
            "provider": "passthrough_offline",
            "error": error,
        }

    was_translated = (detected_lang != dest) and (translated_text.strip() != text.strip())
    
    return {
        "original_text": text,
        "translated_text": translated_text,
        "detected_lang": detected_lang,
        "dest_lang": dest,
        "was_translated": was_translated,
        "provider": "google_translate_api",
        "error": None,
    }


def detect_and_translate_to_vi(text: str, timeout_s: float = 5.0) -> dict[str, Any]:
    if not text or not text.strip():
        return {
            "original_text": text,
            "translated_text": text,
            "detected_lang": "vi",
            "dest_lang": "vi",
            "was_translated": False,
            "provider": "skipped_already_vi",
            "error": None,
        }

    if has_vietnamese_diacritics(text) or looks_vietnamese_ascii(text):
        return {
            "original_text": text,
            "translated_text": text,
            "detected_lang": "vi",
            "dest_lang": "vi",
            "was_translated": False,
            "provider": "skipped_already_vi",
            "error": None,
        }

    return translate_text(text, dest="vi", src="auto", timeout_s=timeout_s)


def translate_batch(
    texts: list[str], dest: str = "en", src: str = "auto", timeout_s: float = 5.0
) -> list[dict[str, Any]]:
    return [
        translate_text(text, dest=dest, src=src, timeout_s=timeout_s)
        for text in texts
    ]