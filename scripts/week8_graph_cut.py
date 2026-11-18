"""Offline inspection of the actual G-A FTU2 flood cut and G-B connection."""

from __future__ import annotations

import gzip
import json
import math
import sys
import xml.etree.ElementTree as ET
from datetime import datetime

import networkx as nx
from week8_routing_proof import (
    DEPTH_M,
    ORIGINS,
    OUTPUT,
    ROOT,
    SNAPSHOT,
    sha256,
    source_landmarks,
)

from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
from smartroute.routing import api
from smartroute.routing.adapters import load_integrations
from smartroute.routing.costs import ReferenceCost
from smartroute.routing.fallback import demo_flood_edges, haversine_m
from smartroute.routing.graph_builder import load_graph
from smartroute.routing.types import Vehicle


def edge_record(graph, edge):
    data = graph.edges[edge]
    return {
        "edge": edge,
        **{
            k: data.get(k)
            for k in (
                "name",
                "osmid",
                "highway",
                "service",
                "access",
                "motorcar",
                "car_ok",
                "length",
            )
        },
    }


def main():
    departure = datetime.fromisoformat(SNAPSHOT).timestamp()
    landmarks = source_landmarks()
    graphs, overlays, records = {}, {}, {}
    for label, name in (("G-A", "binh_thanh_drive"), ("G-B", "binh_thanh")):
        path = ROOT / f"data/graphs/{name}.graphml.gz"
        graph = graphs[label] = load_graph(path)
        metadata = json.loads(path.with_name(name + ".meta.json").read_text())
        flood = set(demo_flood_edges(graph))
        overlay = overlays[label] = InMemoryDeltaOverlay()
        for edge in flood:
            overlay.add_hazard(
                edge=edge,
                hazard_type="FLOOD",
                depth_m=DEPTH_M,
                severity="HIGH",
                t_report=departure,
            )
        source, target = (api._snap(landmarks[k], graph) for k in ("hang_xanh", "ftu2"))
        safe = graph.copy()
        safe.remove_edges_from(flood)
        reachable = nx.ancestors(safe, target) | {target}
        cut = sorted(
            e
            for e in graph.edges(keys=True)
            if e[0] not in reachable and e[1] in reachable
        )
        cost = ReferenceCost(
            overlay=overlay, snapshot_at=departure, integrations=load_integrations()
        )
        refused = []
        for origin in ORIGINS:
            for vehicle in (
                Vehicle.SCOOTER_AUTO,
                Vehicle.MOTORBIKE_MANUAL,
                Vehicle.SEDAN,
            ):
                route = api.plan_route(
                    landmarks[origin],
                    landmarks["ftu2"],
                    departure,
                    vehicle,
                    graph=graph,
                    overlay=overlay,
                    k_alternatives=0,
                )
                if route.status.value == "NO_SAFE_ROUTE":
                    assert not route.coords
                    refused.append(f"{origin}_ftu2_{vehicle.value}_flood")
        dry = api.plan_route(
            landmarks["hang_xanh"],
            landmarks["ftu2"],
            departure,
            Vehicle.SCOOTER_AUTO,
            graph=graph,
            k_alternatives=0,
        )
        records[label] = {
            "path": str(path.relative_to(ROOT)),
            "sha256": sha256(path),
            "nodes": len(graph),
            "edges": graph.number_of_edges(),
            "buffer_m": metadata["buffer_m"],
            "road_coverage": metadata["road_coverage"],
            "eligibility_filter": metadata["eligibility_filter"],
            "source_node": source,
            "target_node": target,
            "target_coords": [graph.nodes[target]["y"], graph.nodes[target]["x"]],
            "snap_distance_m": haversine_m(
                landmarks["ftu2"], (graph.nodes[target]["y"], graph.nodes[target]["x"])
            ),
            "dry_status": dry.status.value,
            "refused_cases": refused,
            "flood_edge_count": len(flood),
            "nodes_reaching_target_after_flood_removal": len(reachable),
            "target_component_nodes": sorted(reachable) if label == "G-A" else None,
            "source_reaches_target_after_flood_removal": source in reachable,
            "incoming_cut": [
                {
                    **edge_record(graph, edge),
                    "in_flood_overlay": edge in flood,
                    "blocked_at_departure_for": [
                        v.value
                        for v in Vehicle
                        if not math.isfinite(
                            cost(edge, graph.edges[edge], departure, v)[0]
                        )
                    ],
                }
                for edge in cut
            ],
        }
    ga, gb = records["G-A"], records["G-B"]
    route = api.plan_route(
        landmarks["hang_xanh"],
        ga["target_node"],
        departure,
        Vehicle.SCOOTER_AUTO,
        graph=graphs["G-B"],
        overlay=overlays["G-B"],
        k_alternatives=0,
    )
    island = set(ga["target_component_nodes"])
    entering = [e for e in route.edges if e[0] not in island and e[1] in island]
    witness = {
        "same_GA_target_on_GB_status": route.status.value,
        "same_GA_target_on_GB_flood_edges_used": sorted(
            set(route.edges) & set(demo_flood_edges(graphs["G-B"]))
        ),
        "path_edges": route.edges,
        "entries_to_GA_island": [edge_record(graphs["G-B"], e) for e in entering],
        "GB_snap_node_present_in_GA": gb["target_node"] in graphs["G-A"],
        "connecting_way_610082063_edges": {
            label: [
                edge_record(graph, (u, v, k))
                for u, v, k, d in graph.edges(keys=True, data=True)
                if 610082063
                in (
                    d["osmid"] if isinstance(d.get("osmid"), list) else [d.get("osmid")]
                )
            ]
            for label, graph in graphs.items()
        },
    }
    assert (
        ga["dry_status"] == "OK" and not ga["source_reaches_target_after_flood_removal"]
    )
    assert all(
        e["in_flood_overlay"] and "SCOOTER_AUTO" in e["blocked_at_departure_for"]
        for e in ga["incoming_cut"]
    )
    assert (
        route.status.value == "OK"
        and not witness["same_GA_target_on_GB_flood_edges_used"]
    )
    raw_path = ROOT / "data/graphs/osm_20261102/tile_2_1.osm.gz"
    raw_way = ET.fromstring(gzip.decompress(raw_path.read_bytes())).find(
        "./way[@id='610082063']"
    )
    assert raw_way is not None
    result = {
        "command": f"{sys.executable} scripts/week8_graph_cut.py",
        "snapshot_ict": SNAPSHOT,
        "simulated_depth_m": DEPTH_M,
        "method": "Remove only demo_flood_edges, find all directed ancestors of the snapped target, inspect every original incoming boundary edge and its actual ReferenceCost hard gate; then plan to the identical G-A target node on G-B.",
        "coverage_note": "Each coverage percentage uses its own eligibility filter and denominator; same committed acquisition mask, not a smaller geographic boundary for G-A.",
        "graphs": records,
        "connection_witness": witness,
        "raw_connecting_way": {
            "path": str(raw_path.relative_to(ROOT)),
            "sha256": sha256(raw_path),
            "osmid": 610082063,
            "tags": {t.attrib["k"]: t.attrib["v"] for t in raw_way.findall("tag")},
            "note": "motorcar=no; the same-target connection witness is for SCOOTER_AUTO only. G-B's normal FTU2 snap is a different service entrance, and car_ok still applies to cars.",
        },
        "conclusion": "G-A has a real flood cut in its represented drive network, with missing service/alley connectivity relative to G-B; this does not prove every physical approach to FTU2 is flooded. Different nearest-node snaps contribute but do not fully explain it: G-B also reaches G-A's exact target without flood edges.",
    }
    (OUTPUT / "graph_cut.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    print(
        json.dumps(
            {
                "GA_refusals": len(ga["refused_cases"]),
                "GA_target_component": ga["target_component_nodes"],
                "GA_cut": ga["incoming_cut"],
                "GB_same_target_status": route.status.value,
                "GB_entries": witness["entries_to_GA_island"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
