import threading
from concurrent.futures import ThreadPoolExecutor, TimeoutError

import pytest


def test_parallel_first_requests_wait_for_graph(monkeypatch):
    from smartroute.web import services

    started = threading.Event()
    finish = threading.Event()
    second_started = threading.Event()
    sample = object()
    monkeypatch.setattr(services, "_SHARED_GRAPH_AREA", None)
    monkeypatch.setattr(services, "_SHARED_GRAPH_TRIED", False)
    monkeypatch.setattr(services, "_SHARED_GRAPH", None)
    monkeypatch.setattr(services, "_SHARED_FLOOD_EDGES", ())
    monkeypatch.setattr(services, "demo_flood_edges", lambda g: [])

    def load():
        started.set()
        assert finish.wait(5)
        return sample

    def another():
        second_started.set()
        return services.get_shared_graph()

    monkeypatch.setattr(services, "default_graph", load)
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(services.get_shared_graph)
        assert started.wait(2)
        second = pool.submit(another)
        try:
            assert second_started.wait(2)
            with pytest.raises(TimeoutError):
                second.result(timeout=0.1)
        finally:
            finish.set()
        assert first.result() == second.result() == (sample, ())


def test_graph_load_failure_identifies_area_and_cause(monkeypatch, caplog):
    import logging

    from smartroute.web import services

    def reject():
        raise ValueError("graph checksum mismatch")

    monkeypatch.setenv("SMARTROUTE_ROUTING_AREA", "binh_thanh")
    monkeypatch.setattr(services, "_SHARED_GRAPH_AREA", None)
    monkeypatch.setattr(services, "_SHARED_GRAPH_TRIED", False)
    monkeypatch.setattr(services, "_SHARED_GRAPH", None)
    monkeypatch.setattr(services, "_SHARED_FLOOD_EDGES", ())
    monkeypatch.setattr(services, "default_graph", reject)
    with caplog.at_level(logging.WARNING):
        assert services.get_shared_graph() == (None, ())
    assert "binh_thanh" in caplog.text and "graph checksum mismatch" in caplog.text
