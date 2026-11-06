import socket

import networkx as nx
import pytest


def test_toy(toy_graph, static_cost):
    assert nx.shortest_path_length(toy_graph, 0, 3, weight="weight") == 4
    assert static_cost((0, 1, 0), toy_graph[0][1][0], 0, None)[0] == 2


def test_seeded_grid(grid_factory):
    assert list(grid_factory(3, 42).edges(data=True)) == list(
        grid_factory(3, 42).edges(data=True)
    )


def test_temporal(temporal_cost, non_fifo_cost):
    assert temporal_cost((1, 3, 0), {"weight": 2}, 0, None)[0] == 2
    assert temporal_cost((1, 3, 0), {"weight": 2}, 700, None)[0] == float("inf")
    assert (
        non_fifo_cost((0, 1, 0), {}, 0, None)[0]
        > 1 + non_fifo_cost((0, 1, 0), {}, 1, None)[0]
    )


def test_socket_blocked():
    with pytest.raises(RuntimeError, match="Network disabled"):
        socket.create_connection(("127.0.0.1", 80))
    with pytest.raises(RuntimeError, match="Network disabled"):
        socket.getaddrinfo("example.org", 80)
