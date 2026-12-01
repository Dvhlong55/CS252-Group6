"""A frozen graph can recover missing OSM attributes from its own checksum-bound supplement."""

import json

import networkx as nx
import pytest

from smartroute.routing.graph_builder import load_graph, preprocess, save_graph
from smartroute.underpass import graph_source, layers


@pytest.mark.parametrize("reader", ["routing", "streamed_list"])
def test_layer_supplement_only_applies_to_matching_graph(tmp_path, monkeypatch, reader):
    graph = nx.MultiDiGraph(crs="EPSG:4326")
    graph.add_node(1, x=106.7, y=10.8)
    graph.add_node(2, x=106.71, y=10.81)
    graph.add_edge(1, 2, osmid=89, highway="primary")
    graph.add_edge(2, 1, osmid=89, highway="primary")
    path = tmp_path / "frozen.graphml.gz"
    save_graph(preprocess(graph), path, {})
    sha = json.loads((tmp_path / "frozen.meta.json").read_text())["sha256"]
    sidecar = tmp_path / "layers.json"
    monkeypatch.setattr(layers, "CONFIG_PATH", sidecar)
    monkeypatch.setattr(graph_source, "graph_files", lambda area: {"motorbike": path})

    def edge_ids():
        records = (
            graph_source.extract_from_graph(load_graph(path))
            if reader == "routing"
            else graph_source.load_underpass_edges("motorbike", "hcmc")
        )
        return {(r["edge_id"], r["kind"]) for r in records}

    def write(key):
        sidecar.write_text(json.dumps({"graphs": {key: {"edges": {"1:2:0": "-1"}}}}))

    write("0" * 64)
    assert edge_ids() == set()
    write(sha)
    assert edge_ids() == {("1:2:0", "layer<0")}


@pytest.mark.parametrize(
    "stem, count",
    [
        ("hcmc", 133),
        ("hcmc_drive", 33),
        ("binh_thanh", 0),
        ("binh_thanh_drive", 0),
    ],
)
def test_default_configuration_recognizes_only_published_graphs(stem, count):
    from smartroute.routing.graph_builder import ROOT
    from smartroute.underpass.layers import layer_overrides

    path = ROOT / "data/graphs" / (stem + ".graphml.gz")
    assert len(layer_overrides(path)) == count
