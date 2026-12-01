"""Concurrent callers share the allocation even before the HTTP service has warmed up."""

import threading
from concurrent.futures import ThreadPoolExecutor

import networkx as nx

from smartroute.routing import api


def test_simultaneous_first_graph_requests_load_one_instance(monkeypatch):
    requests = threading.Barrier(4)
    release = threading.Event()
    started = threading.Event()
    calls = []

    def load(path):
        calls.append(path)
        started.set()
        assert release.wait(5)
        return nx.MultiDiGraph()

    def request():
        requests.wait(timeout=5)
        return api.default_graph()

    monkeypatch.setattr(api, "load_graph", load)
    api.default_graph.cache_clear()
    try:
        with ThreadPoolExecutor(3) as pool:
            jobs = [pool.submit(request) for _ in range(3)]
            requests.wait(timeout=5)
            assert started.wait(5)
            # Give waiting callers a chance to encounter a cache miss.
            threading.Event().wait(0.1)
            release.set()
            graphs = [job.result(timeout=5) for job in jobs]
        assert len(calls) == 1
        assert all(graph is graphs[0] for graph in graphs)
    finally:
        release.set()
        api.default_graph.cache_clear()
