import re
import time
import json
import urllib.error
import io
import pytest

from smartroute.hazard_parser.firebase_store import FirebaseHazardStore


def test_is_configured_unconfigured(monkeypatch):
    monkeypatch.delenv("FIREBASE_DB_URL", raising=False)
    store = FirebaseHazardStore(db_url=None, auth_token=None)
    assert store.is_configured is False


def test_make_hazard_id_format():
    hid = FirebaseHazardStore.make_hazard_id("Ung Văn Khiêm", 10.8075, 106.7169)
    assert isinstance(hid, str)
    assert re.fullmatch(r"[a-z0-9_]+", hid)
    for char in [".", "#", "$", "[", "]", "/"]:
        assert char not in hid


def test_build_url():
    store1 = FirebaseHazardStore(db_url="https://example.firebaseio.com", auth_token=None)
    assert store1._build_url("/key1") == "https://example.firebaseio.com/smartroute/hazards/key1.json"

    store2 = FirebaseHazardStore(db_url="https://example.firebaseio.com/", auth_token="tok")
    assert store2._build_url("/key1") == "https://example.firebaseio.com/smartroute/hazards/key1.json?auth=tok"


def test_save_hazard_unconfigured(monkeypatch):
    monkeypatch.delenv("FIREBASE_DB_URL", raising=False)
    store = FirebaseHazardStore(db_url="", auth_token=None)
    payload = {
        "street": "Ung Văn Khiêm",
        "lat": 10.8075,
        "lon": 106.7169,
        "depth_m": 0.35,
        "timestamp": time.time()
    }
    res = store.save_hazard(payload)
    assert res["saved"] is False
    assert res["mode"] == "local_only"
    assert "hazard_id" in res
    assert res["error"] is None


def test_save_hazard_configured_success(monkeypatch):
    store = FirebaseHazardStore(db_url="https://example.firebaseio.com/db", auth_token=None)
    
    class MockResponse:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc_val, exc_tb):
            pass
        def read(self):
            return b'{"name": "test_id"}'

    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=10: MockResponse())

    payload = {
        "street": "Ung Văn Khiêm",
        "lat": 10.8075,
        "lon": 106.7169,
        "depth_m": 0.35,
        "timestamp": time.time()
    }
    res = store.save_hazard(payload)
    assert res["saved"] is True
    assert res["mode"] == "firebase_rtdb"
    assert "hazard_id" in res
    assert res["error"] is None


def test_save_hazard_timeout(monkeypatch):
    store = FirebaseHazardStore(db_url="https://example.firebaseio.com/db", auth_token=None)

    def mock_urlopen(*args, **kwargs):
        raise TimeoutError("Connection timed out")

    monkeypatch.setattr("urllib.request.urlopen", mock_urlopen)

    payload = {
        "street": "Ung Văn Khiêm",
        "lat": 10.8075,
        "lon": 106.7169,
        "depth_m": 0.35,
        "timestamp": time.time()
    }
    res = store.save_hazard(payload)
    assert res["saved"] is False
    assert res["mode"] == "firebase_rtdb"
    assert "hazard_id" in res
    assert res["error"] == "Connection timed out"


def test_load_active_hazards_unconfigured(monkeypatch):
    monkeypatch.delenv("FIREBASE_DB_URL", raising=False)
    store = FirebaseHazardStore(db_url="", auth_token=None)
    res = store.load_active_hazards(ttl_s=7200.0, now=1000.0)
    assert res["mode"] == "local_only"
    assert res["connected"] is False
    assert res["hazards"] == []
    assert res["expired_skipped"] == 0
    assert res["error"] is None


def test_load_active_hazards_success(monkeypatch):
    store = FirebaseHazardStore(db_url="https://example.firebaseio.com/db", auth_token=None)
    data = {
        "h1": {"street": "A", "timestamp": 900.0},
        "h2": {"street": "B", "timestamp": 100.0}
    }

    class MockResponse:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc_val, exc_tb):
            pass
        def read(self):
            return json.dumps(data).encode("utf-8")

    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=10: MockResponse())

    res = store.load_active_hazards(ttl_s=500.0, now=1000.0)
    assert res["connected"] is True
    assert len(res["hazards"]) == 1
    assert res["hazards"][0]["street"] == "A"
    assert res["expired_skipped"] == 1


def test_load_active_hazards_null(monkeypatch):
    store = FirebaseHazardStore(db_url="https://example.firebaseio.com/db", auth_token=None)

    class MockResponse:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc_val, exc_tb):
            pass
        def read(self):
            return b"null"

    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=10: MockResponse())

    res = store.load_active_hazards(ttl_s=500.0, now=1000.0)
    assert res["connected"] is True
    assert res["hazards"] == []
    assert res["expired_skipped"] == 0


def test_load_active_hazards_timeout(monkeypatch):
    store = FirebaseHazardStore(db_url="https://example.firebaseio.com/db", auth_token=None)

    def mock_urlopen(*args, **kwargs):
        raise TimeoutError("Connection timed out")

    monkeypatch.setattr("urllib.request.urlopen", mock_urlopen)

    res = store.load_active_hazards(ttl_s=7200.0, now=1000.0)
    assert res["connected"] is False
    assert res["hazards"] == []
    assert res["error"] is not None


def test_delete_hazard(monkeypatch):
    store = FirebaseHazardStore(db_url="https://example.firebaseio.com/db", auth_token=None)
    calls = []

    class MockResponse:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc_val, exc_tb):
            pass
        def read(self):
            return b"{}"

    def mock_urlopen(req, timeout=10):
        calls.append(req)
        return MockResponse()

    monkeypatch.setattr("urllib.request.urlopen", mock_urlopen)

    success = store.delete_hazard("h1")
    assert success is True
    assert len(calls) == 1
    assert calls[0].get_method() == "DELETE"


def test_purge_expired(monkeypatch):
    store = FirebaseHazardStore(db_url="https://example.firebaseio.com/db", auth_token=None)
    data = {
        "h1": {"street": "A", "timestamp": 900.0},
        "h2": {"street": "B", "timestamp": 100.0}
    }

    class MockResponse:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc_val, exc_tb):
            pass
        def read(self):
            return json.dumps(data).encode("utf-8")

    deleted = []

    def mock_urlopen(req, timeout=10):
        if req.get_method() == "DELETE":
            deleted.append(req.get_full_url())
            return MockResponse()
        return MockResponse()

    monkeypatch.setattr("urllib.request.urlopen", mock_urlopen)

    purged_count = store.purge_expired(ttl_s=500.0, now=1000.0)
    assert purged_count == 1
    assert any("h2" in url for url in deleted)
    assert not any("h1" in url for url in deleted)


def test_status(monkeypatch):
    store = FirebaseHazardStore(db_url="https://example.firebaseio.com/db", auth_token=None)
    current_time = time.time()
    data = {
        "h1": {"street": "A", "timestamp": current_time}
    }

    class MockResponse:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc_val, exc_tb):
            pass
        def read(self):
            return json.dumps(data).encode("utf-8")

    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=10: MockResponse())

    st = store.status(ttl_s=7200.0)
    assert st["configured"] is True
    assert st["connected"] is True
    assert st["active_count"] == 1