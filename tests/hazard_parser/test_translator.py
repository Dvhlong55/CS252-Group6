import io
import json
import urllib.request
import pytest
from unittest.mock import MagicMock

from smartroute.hazard_parser.translator import (
    translate_text,
    detect_and_translate_to_vi,
    translate_batch,
    has_vietnamese_diacritics,
    SUPPORTED_LANGUAGES,
    _cached_google_translate,
)
from smartroute.hazard_parser.query_parser import parse_user_query


@pytest.fixture(autouse=True)
def clear_translation_cache():
    _cached_google_translate.cache_clear()
    yield
    _cached_google_translate.cache_clear()


def test_has_vietnamese_diacritics():
    assert has_vietnamese_diacritics("Đi xe Vision đến HUTECH") is True
    assert has_vietnamese_diacritics("Go to HUTECH by scooter") is False


def test_detect_and_translate_to_vi_skipped_accented(monkeypatch):
    text = "Đi xe Vision đến HUTECH"
    result = detect_and_translate_to_vi(text)
    assert result["translated_text"] == text
    assert result["provider"] == "skipped_already_vi"
    assert result["was_translated"] is False


def test_detect_and_translate_to_vi_skipped_unaccented(monkeypatch):
    text = "Di tu ben xe Mien Dong den HUTECH luc 17h30"
    
    # Mock urlopen to ensure it is NOT called even for unaccented text detection heuristic if caught early
    def mock_urlopen(*args, **kwargs):
        raise AssertionError("Network call should not be made for Vietnamese heuristic match")

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    result = detect_and_translate_to_vi(text)
    assert result["translated_text"] == text
    assert result["provider"] == "skipped_already_vi"
    assert result["was_translated"] is False


def test_detect_and_translate_to_vi_english_success(monkeypatch):
    english_query = "Take a scooter from Mien Dong bus station to HUTECH at 17h30, avoid flood"
    mock_response_data = [
        [
            [
                "Đi xe máy từ bến xe Miền Đông đến HUTECH lúc 17h30, tránh ngập",
                "Take a scooter...",
                None,
                None,
                10,
            ]
        ],
        None,
        "en",
    ]

    json_bytes = json.dumps(mock_response_data).encode("utf-8")
    mock_resp = MagicMock()
    mock_resp.read.return_value = json_bytes
    mock_resp.__enter__.return_value = mock_resp

    def mock_urlopen(req, timeout=5):
        return mock_resp

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    result = detect_and_translate_to_vi(english_query)
    assert result["detected_lang"] == "en"
    assert result["was_translated"] is True
    assert result["provider"] == "google_translate_api"
    assert "Đi xe máy" in result["translated_text"]


def test_translate_text_offline_fallback(monkeypatch):
    english_query = "Go to HUTECH"

    def mock_urlopen(req, timeout=5):
        raise TimeoutError("Connection timed out")

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    result = translate_text(english_query, dest="vi")
    assert result["translated_text"] == english_query
    assert result["provider"] == "passthrough_offline"
    assert result["was_translated"] is False
    assert result["error"] is not None
    assert len(result["error"]) > 0


def test_translate_batch(monkeypatch):
    queries = ["Hello", "World"]
    
    mock_response_data = [
        [["Xin chào", "Hello", None, None, 10]],
        None,
        "en",
    ]
    json_bytes = json.dumps(mock_response_data).encode("utf-8")

    def mock_urlopen(req, timeout=5):
        mock_resp = MagicMock()
        mock_resp.read.return_value = json_bytes
        mock_resp.__enter__.return_value = mock_resp
        return mock_resp

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    results = translate_batch(queries)
    assert isinstance(results, list)
    assert len(results) == 2
    for res in results:
        assert "translated_text" in res
        assert res["provider"] == "google_translate_api"


def test_parser_integration_auto_translate(monkeypatch):
    english_query = "Take a scooter from Mien Dong bus station to HUTECH at 17h30, avoid flood"
    mock_response_data = [
        [
            [
                "Đi xe máy từ bến xe Miền Đông đến HUTECH lúc 17h30, tránh ngập",
                "Take a scooter...",
                None,
                None,
                10,
            ]
        ],
        None,
        "en",
    ]
    json_bytes = json.dumps(mock_response_data).encode("utf-8")

    def mock_urlopen(req, timeout=5):
        mock_resp = MagicMock()
        mock_resp.read.return_value = json_bytes
        mock_resp.__enter__.return_value = mock_resp
        return mock_resp

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    parsed = parse_user_query(english_query, auto_translate=True)
    assert parsed["origin"] == "Bến xe Miền Đông"
    assert parsed["destination"] == "HUTECH"
    assert parsed["departure_time"] == "17:30"
    assert parsed["alpha"] == 0.30  # QĐ5 Safe mode
    assert parsed["detected_lang"] == "en"
    assert parsed["translated_query"] is not None


def test_supported_languages():
    assert "vi" in SUPPORTED_LANGUAGES
    assert "en" in SUPPORTED_LANGUAGES