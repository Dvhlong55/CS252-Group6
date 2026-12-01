"""Prove the shipped browser snapshot against the GraphML and independent sparse Dijkstra."""

import json
import math
import shutil
import subprocess
from functools import lru_cache
from itertools import groupby

import numpy as np
import pytest
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from flood_predictor.demo_hydrology import compute_hydrology_snapshot
from smartroute.routing.adapters import load_integrations
from smartroute.routing.api import SnapshotOverlay
from smartroute.routing.areas import AREAS
from smartroute.routing.costs import ReferenceCost, signal_delay_table
from smartroute.routing.fallback import demo_flood_edges, edges_in_zone
from smartroute.routing.graph_builder import ROOT, load_graph
from smartroute.routing.search import great_circle_m
from smartroute.routing.types import HazardState, Vehicle


@lru_cache(maxsize=1)
def pilot_graph():
    """The browser snapshot (data/graph_compact.json) is the Binh Thanh pilot graph,
    independent of the server's configured routing area."""
    return load_graph(AREAS["binh_thanh"].motorbike_graph)


def access_from_tags(d, vehicle):
    if vehicle.car_like and not d["car_ok"]:
        return 0
    tags = next((d[k] for k in ("motorcar" if vehicle.car_like else "motorcycle",
                                "motor_vehicle", "vehicle", "access") if k in d), "")
    values = set(tags if isinstance(tags, list) else [tags])
    if values & {"no", "permit", "private"}:
        return 0
    return 2 if "destination" in values else 1


def test_every_browser_edge_matches_its_source():
    graph = pilot_graph()
    compact = json.loads((ROOT / "data/graph_compact.json").read_text())
    nodes, edges = compact["nodes"], compact["edges"]
    assert nodes == [[d["y"], d["x"]] for _, d in graph.nodes(data=True)]
    assert len(edges) == graph.number_of_edges()
    ids = dict(zip(graph, range(len(nodes))))
    wet = set(demo_flood_edges(graph))
    d_base = signal_delay_table(graph)
    # V2 has C_queue = 1, so its signal term is exactly the memoized D_base[v] (QĐ2).
    dry = ReferenceCost("V2", integrations=load_integrations(), signal_table=d_base)
    for row, (u, v, key, data) in zip(edges, graph.edges(keys=True, data=True)):
        a, b, base, length, access, delay, mids, flooded, *overrides = row
        assert (a, b, length, base) == (ids[u], ids[v], data["length"], data["travel_time_s"])
        assert flooded == ((u, v, key) in wet)
        shape = [[lat, lon] for lon, lat in data["geometry"].coords]
        if shape[0] != nodes[a]:
            shape.reverse()
        assert [nodes[a], *(mids or ()), nodes[b]] == shape
        chord = great_circle_m(*nodes[a], *nodes[b])
        for veh in Vehicle:
            allowed = access_from_tags(data, veh)
            assert (access >> 2 if veh.car_like else access & 3) == allowed
            if allowed:
                _, cost = dry((u, v, key), data, 0, veh)
                drive = overrides[0].get(veh.value, base) if overrides else base
                assert (drive, delay) == pytest.approx((cost.drive_s, cost.signal_s))
                assert chord / compact["v_max_mps"] <= drive + 1e-9


def check_browser_queries(probe):
    graph = pilot_graph()
    osm = list(graph)
    index = dict(zip(osm, range(len(osm))))
    n = len(osm)
    xy = np.radians([(d["y"], d["x"]) for _, d in graph.nodes(data=True)])
    raw = list(graph.edges(keys=True, data=True))
    hydro = compute_hydrology_snapshot("2026-11-21", "17:30")["zones"]
    preset = {edge: HazardState(hydro[0]["depth_m"]) for edge in demo_flood_edges(graph)}
    for zone in hydro[1:]:
        for edge in edges_in_zone(graph, zone["lat"], zone["lon"], zone["radius_m"]):
            if edge not in preset or zone["depth_m"] > preset[edge].depth_m:
                preset[edge] = HazardState(zone["depth_m"])
    def profiles(q):
        return q["veh"], q["hour"]
    outcomes = []
    for (name, hour), group in groupby(sorted(probe["rows"], key=profiles), profiles):
        veh = Vehicle(name)
        rows = list(group)
        clock = (hour - 7) * 3600
        overlay = SnapshotOverlay(preset if hour == 17.5 else {}, False)
        cost = ReferenceCost("V3", snapshot_at=clock, overlay=overlay, integrations=load_integrations(),
                             signal_table=signal_delay_table(graph))
        weights = []
        access = []
        arcs = {}
        incoming, outgoing = np.zeros(n, dtype=bool), np.zeros(n, dtype=bool)
        for u, v, key, data in raw:
            kind = access_from_tags(data, veh)
            a, b = index[u], index[v]
            if kind:
                outgoing[a] = incoming[b] = True
            w, _ = cost((u, v, key), data, clock, veh)
            weights.append(w)
            access.append(kind)
            if not kind or not math.isfinite(w):
                continue
            # Three layers describe paths with restricted roads only at their ends.
            transitions = [(0, 0), (1, 2), (2, 2)] if kind == 2 else [(0, 1), (1, 1)]
            for before, after in transitions:
                arc = before * n + a, after * n + b
                arcs[arc] = min(w, arcs.get(arc, math.inf))
        starts, ends = zip(*arcs)
        matrix = csr_matrix((list(arcs.values()), (starts, ends)), shape=(n*3, n*3))
        sources = sorted({q["s"] for q in rows})
        distances = dijkstra(matrix, indices=sources).reshape(len(sources), 3, n).min(axis=1)
        best = dict(zip(sources, distances))

        @lru_cache(None)
        def nearest(node, sample, destination):
            point = xy[node] if sample else np.radians(probe["points"][node])
            eligible = incoming if destination else outgoing
            delta = xy - point
            h = np.sin(delta[:, 0]/2)**2 + np.cos(xy[:, 0])*np.cos(point[0])*np.sin(delta[:, 1]/2)**2
            return int(np.argmin(np.where(eligible, h, np.inf)))

        for q in rows:
            s, t = q["s"], q["t"]
            assert s == nearest(q["a"], q["sample"], False)
            assert t == (s if q["a"] == q["b"] else nearest(q["b"], q["sample"], True))
            minimum = best[s][t]
            assert q.get("sec", math.inf) == pytest.approx(minimum, abs=1e-6), q
            if "ids" in q:
                picked = q["ids"]
                assert sum(weights[i] for i in picked) == pytest.approx(minimum, abs=1e-6)
                assert sum(raw[i][3]["length"] for i in picked) == pytest.approx(q["dist"])
                chain = [osm[s], *(raw[i][1] for i in picked)]
                assert chain[-1] == osm[t] and len(chain) == len(set(chain))
                assert all(raw[i][0] == u for u, i in zip(chain, picked))
                # No restricted section between two public sections.
                kinds = [k for k, _ in groupby(access[i] for i in picked)]
                assert 0 not in kinds and kinds.count(1) <= 1
            outcomes.append((q["sample"], math.isfinite(minimum)))
    return outcomes


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed to execute the shipped script")
def test_all_landmarks_and_seeded_pairs():
    result = subprocess.run(["node", str(ROOT / "tests/routing/browser_graph_probe.cjs")],
                            capture_output=True, check=True, text=True)
    outcomes = check_browser_queries(json.loads(result.stdout))
    assert len(outcomes) == len(json.loads(result.stdout)["points"]) ** 2 * 8 + 1024
