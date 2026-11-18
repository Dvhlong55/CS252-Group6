"""Offline fixtures.

fixture         purpose
--------------- -----------------------------------------------------------
toy_graph       report diamond A=0, B=1, C=2, D=3 (cost 4 then 6)
grid_factory    seeded bidirectional grids with geometric lower-bound weights
static_cost     weighted seconds with a matching cost breakdown
temporal_cost   B->D becomes forbidden at edge-arrival t=600 seconds
non_fifo_cost   arrival falls from 100 to 2 when departure increases 0->1
no_network      prohibit DNS, connections and datagrams except explicit network tests
"""

import math
import random
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "benchmarks/routing"))
# `python -m pytest` puts the repository root before PYTHONPATH. Its legacy
# smartroute_integrations package lacks the signal bridge; use the src package
# just as server.py does, also ahead of any other checkout's editable install.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import networkx as nx
import pytest

from smartroute.routing.types import CostBreakdown


@pytest.fixture(autouse=True)
def no_network(monkeypatch, request):
    if request.node.get_closest_marker("network"):
        return

    def blocked(*args, **kwargs):
        raise RuntimeError("Network disabled in offline tests")

    for name in ("create_connection", "getaddrinfo"):
        monkeypatch.setattr(socket, name, blocked)
    for name in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, name, blocked)


@pytest.fixture
def toy_graph():
    graph = nx.MultiDiGraph(crs="EPSG:4326", v_max_mps=20.0)
    for node, (x, y) in enumerate(
        [(106.71, 10.80), (106.71001, 10.80), (106.71, 10.80001), (106.71001, 10.80001)]
    ):
        graph.add_node(node, x=x, y=y, signal=False)
    for u, v, weight in [(0, 1, 2.0), (1, 3, 2.0), (0, 2, 3.0), (2, 3, 3.0)]:
        graph.add_edge(
            u,
            v,
            weight=weight,
            length=weight * 10,
            speed_base_mps=10.0,
            travel_time_s=weight,
            car_ok=True,
        )
    return graph


@pytest.fixture
def grid_factory():
    def make(size, seed):
        rng = random.Random(seed)
        graph = nx.MultiDiGraph(crs="EPSG:4326", v_max_mps=20.0)
        for i in range(size * size):
            row, col = divmod(i, size)
            graph.add_node(i, x=106.71 + col * 0.00001, y=10.80 + row * 0.00001)
        for u in sorted(graph):
            row, col = divmod(u, size)
            neighbors = ([u + 1] if col < size - 1 else []) + (
                [u + size] if row < size - 1 else []
            )
            for v in neighbors:
                for a, b in [(u, v), (v, u)]:
                    w = rng.uniform(1.0, 20.0)
                    graph.add_edge(
                        a,
                        b,
                        weight=w,
                        length=w * 10,
                        speed_base_mps=10.0,
                        travel_time_s=w,
                        car_ok=True,
                    )
        return graph

    return make


@pytest.fixture
def static_cost():
    def cost(edge, data, t, vehicle):
        value = data["weight"]
        return value, CostBreakdown(value)

    return cost


@pytest.fixture
def temporal_cost(static_cost):
    def cost(edge, data, t, vehicle):
        if edge[:2] == (1, 3) and t >= 600:
            return math.inf, CostBreakdown(hazard_s=math.inf)
        return static_cost(edge, data, t, vehicle)

    return cost


@pytest.fixture
def non_fifo_cost():
    def cost(edge, data, t, vehicle):
        value = 100.0 if t < 1 else 1.0
        return value, CostBreakdown(value)

    return cost


def pytest_addoption(parser):
    parser.addoption(
        "--update-golden",
        action="store_true",
        help="Regenerate routing golden records; review and explain the diff",
    )
