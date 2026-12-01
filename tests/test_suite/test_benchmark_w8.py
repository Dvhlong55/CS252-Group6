"""Invariants for benchmark scenarios SC1-SC3 (W8).

Calls the planner and the benchmark scoring helpers directly. It reads and
writes nothing under tests/evaluation_results/. Depths are hand-set ground
truth taken from the scenario YAMLs (see S1_summary.md), not modelled depths.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import networkx as nx
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

_spec = importlib.util.spec_from_file_location("run_benchmark_w8", ROOT / "tests/benchmark/run_benchmark.py")
rb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rb)

from smartroute.routing import api, graph_builder  # noqa: E402
from smartroute.routing.stubs import DictOverlay  # noqa: E402
from smartroute.routing.types import HazardState, Vehicle  # noqa: E402

SCEN_DIR = ROOT / "tests/benchmark/scenarios"
SCENARIOS = {
    "SC1": SCEN_DIR / "SC1_dry_hangxanh_landmark81.yaml",
    "SC2": SCEN_DIR / "SC2_tide_hangxanh_ntu.yaml",
    "SC3": SCEN_DIR / "SC3_deep_babachieu_thanhda.yaml",
}
VEHICLES = [Vehicle.SCOOTER_AUTO, Vehicle.SEDAN, Vehicle.MOTORBIKE_MANUAL, Vehicle.SUV]
ICT = timezone(timedelta(hours=7))
# Fraction of the true depth that the planner is told about (1.0 = honest overlay).
PLAN_DEPTH_SCALE = 1.0


@pytest.fixture(scope="module")
def graphs():
    return {car: graph_builder.load_graph(p) for car, p in rb.GRAPHS.items()}


@pytest.fixture(scope="module")
def specs():
    return {k: yaml.safe_load(p.read_text(encoding="utf-8")) for k, p in SCENARIOS.items()}


class Runner:
    """Plans Before/After for one (scenario, depth, vehicle, streets) and caches the result."""

    def __init__(self, graphs, specs):
        self.graphs, self.specs, self.cache = graphs, specs, {}

    def t0(self, sid):
        return datetime.fromisoformat(self.specs[sid]["depart_at_ict"]).replace(tzinfo=ICT).timestamp()

    def run(self, sid, depth, vehicle, streets=None, od_index=0):
        streets = tuple(self.specs[sid]["ground_truth"]["streets"] if streets is None else streets)
        key = (sid, depth, vehicle, streets, od_index)
        if key in self.cache:
            return self.cache[key]
        spec, t0, graph = self.specs[sid], self.t0(sid), self.graphs[vehicle.car_like]
        truth, n_edges = rb.build_truth(graph, set(streets), depth, t0)
        planner_entries = {
            (u, v, k): HazardState(depth_m=depth * PLAN_DEPTH_SCALE, t_report=t0)
            for u, v, k, d in graph.edges(keys=True, data=True)
            if rb.street_name(d) in set(streets)
        }
        planner_overlay = DictOverlay(planner_entries, updated_at=t0)
        empty = DictOverlay({}, updated_at=t0)
        od = spec["od_pairs"][od_index]
        args = (tuple(od["origin"]), tuple(od["destination"]), t0, vehicle)
        before = api.plan_route(*args, graph=graph, overlay=empty, k_alternatives=0)
        after = api.plan_route(*args, graph=graph, overlay=planner_overlay, k_alternatives=0)
        out = dict(before=before, after=after, truth=truth, n_edges=n_edges, graph=graph, t0=t0,
                   args=args, depth=depth, vehicle=vehicle)
        for tag, r in (("before", before), ("after", after)):
            out[tag + "_score"] = rb.score(graph, r.edges, truth, vehicle, t0) if r.edges else None
        self.cache[key] = out
        return out

    def safe_path_exists(self, res):
        """Independent oracle: any origin->destination path using only edges < h_safe (QĐ2)?"""
        graph, t0, vehicle = res["graph"], res["t0"], res["vehicle"]
        src, dst = api._snap(res["args"][0], graph), api._snap(res["args"][1], graph)
        H = nx.DiGraph()
        H.add_nodes_from((src, dst))
        for u, v, k in graph.edges(keys=True):
            st = res["truth"].get((u, v, k), t0)
            if (st.depth_m if st else 0.0) < vehicle.h_safe:
                H.add_edge(u, v)
        return nx.has_path(H, src, dst)


@pytest.fixture(scope="module")
def runner(graphs, specs):
    return Runner(graphs, specs)


def _cases(sids):
    return list(_gen(sids))


def _gen(sids):
    for sid in sids:
        spec = yaml.safe_load(SCENARIOS[sid].read_text(encoding="utf-8"))
        for depth in spec["ground_truth"]["depth_variants_m"]:
            for v in VEHICLES:
                yield pytest.param(sid, depth, v, id=f"{sid}-{depth}-{v.value}")


# (1) SC1 dry: hazard-aware == hazard-blind, nothing unsafe
@pytest.mark.parametrize("sid,depth,vehicle", _cases(["SC1"]))
def test_sc1_dry_after_equals_before(runner, sid, depth, vehicle):
    r = runner.run(sid, depth, vehicle)
    assert depth == 0.0 and r["n_edges"] == 0
    assert r["before"].status.value == r["after"].status.value == "OK"
    assert [(u, v) for u, v, _ in r["before"].edges] == [(u, v) for u, v, _ in r["after"].edges]
    assert r["before_score"][2] == pytest.approx(r["after_score"][2])
    assert r["before_score"][0] == 0 and r["after_score"][0] == 0


# (2) After never uses an edge deeper than h_safe
@pytest.mark.parametrize("sid,depth,vehicle", _cases(["SC2", "SC3"]))
def test_after_route_never_deeper_than_h_safe(runner, sid, depth, vehicle):
    r = runner.run(sid, depth, vehicle)
    assert r["n_edges"] > 0, "scenario streets must match graph edges"
    for u, v, k in r["after"].edges:
        st = r["truth"].get((u, v, k), r["t0"])
        assert (st.depth_m if st else 0.0) < vehicle.h_safe, (u, v, k)
    if r["after_score"]:
        assert r["after_score"][0] == 0


# (2b) Stress: flood the streets the dry route actually uses, so Before is forced to be unsafe
@pytest.mark.parametrize("sid,depth,vehicle", _cases(["SC2", "SC3"]))
def test_after_safe_when_flooding_the_dry_route(runner, graphs, sid, depth, vehicle):
    base = runner.run(sid, depth, vehicle)
    graph = graphs[vehicle.car_like]
    names = tuple(sorted({rb.street_name(graph.edges[e]) for e in base["before"].edges} - {""}))
    r = runner.run(sid, 0.32, vehicle, streets=names)
    for e in r["after"].edges:
        st = r["truth"].get(e, r["t0"])
        assert (st.depth_m if st else 0.0) < vehicle.h_safe, e


# (3) NO_SAFE_ROUTE <=> no safe path exists; never return a dangerous route
@pytest.mark.parametrize("sid,depth,vehicle", _cases(["SC2", "SC3"]))
def test_no_safe_route_status_matches_oracle(runner, graphs, sid, depth, vehicle):
    base = runner.run(sid, depth, vehicle)
    graph = graphs[vehicle.car_like]
    names = tuple(sorted({rb.street_name(graph.edges[e]) for e in base["before"].edges} - {""}))
    spec_streets = tuple(runner.specs[sid]["ground_truth"]["streets"])
    for streets, d in ((spec_streets, depth), (names, 0.32), (spec_streets + names, 0.32)):
        r = runner.run(sid, d, vehicle, streets=tuple(dict.fromkeys(streets)))
        if runner.safe_path_exists(r):
            assert r["after"].status.value == "OK"
        else:
            assert r["after"].status.value == "NO_SAFE_ROUTE"
            assert not r["after"].edges, "no route may be returned when NO_SAFE_ROUTE"
        if r["after"].edges:
            assert r["after_score"][0] == 0


def test_no_safe_route_is_actually_exercised(runner):
    """Guard: at least one stress case must really have no safe path, so (3) is not vacuous."""
    hits = 0
    for sid in ("SC2", "SC3"):
        spec = runner.specs[sid]
        for v in VEHICLES:
            r = runner.run(sid, 0.32, v, streets=tuple(spec["ground_truth"]["streets"]))
            hits += r["after"].status.value == "NO_SAFE_ROUTE"
    # scooter (0.20) and motorbike would be blocked in SC2 by both streets at 0.32 (T1.2 note)
    assert hits >= 1


# (4) depth < h_safe => OK (QĐ2: depth >= h_safe is impassable, F-0001)
@pytest.mark.parametrize("sid,depth,vehicle", _cases(["SC1", "SC2", "SC3"]))
def test_depth_within_h_safe_is_ok(runner, sid, depth, vehicle):
    if depth >= vehicle.h_safe:
        pytest.skip("depth at or above clearance")
    assert runner.run(sid, depth, vehicle)["after"].status.value == "OK"


# (5) Threshold at 0.32 m
@pytest.mark.parametrize("sid", ["SC2", "SC3"])
def test_suv_passes_032_flooding(runner, sid):
    assert Vehicle.SUV.h_safe == 0.50
    r = runner.run(sid, 0.32, Vehicle.SUV)
    assert r["after"].status.value == "OK"
    assert r["after_score"][0] == 0


@pytest.mark.parametrize("sid", ["SC2", "SC3"])
def test_scooter_blocked_or_detours_at_032(runner, graphs, sid):
    assert Vehicle.SCOOTER_AUTO.h_safe == 0.20
    spec = runner.specs[sid]
    graph = graphs[Vehicle.SCOOTER_AUTO.car_like]
    base = runner.run(sid, 0.32, Vehicle.SCOOTER_AUTO)
    names = tuple(sorted({rb.street_name(graph.edges[e]) for e in base["before"].edges} - {""}))
    for streets in (tuple(spec["ground_truth"]["streets"]), names):
        r = runner.run(sid, 0.32, Vehicle.SCOOTER_AUTO, streets=streets)
        assert r["n_edges"] > 0
        if r["after"].status.value == "NO_SAFE_ROUTE":
            assert not r["after"].edges
        else:
            assert r["after"].status.value == "OK"
            for e in r["after"].edges:
                st = r["truth"].get(e, r["t0"])
                assert (st.depth_m if st else 0.0) <= 0.20, "routed through a flooded edge"


@pytest.mark.parametrize("sid", ["SC2", "SC3"])
def test_suv_never_blocked_by_flooding_alone(runner, graphs, sid):
    graph = graphs[Vehicle.SUV.car_like]
    base = runner.run(sid, 0.32, Vehicle.SUV)
    names = tuple(sorted({rb.street_name(graph.edges[e]) for e in base["before"].edges} - {""}))
    r = runner.run(sid, 0.32, Vehicle.SUV, streets=names)
    assert r["after"].status.value == "OK"
