"""Match Overpass ways to graph edges, and route edges to underpass edges."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Sequence
from typing import Any

import networkx as nx

from .graph_source import clean_name, decode, edge_coords, osm_ids, tunnel_kind

BASIS = "OSM tag (tunnel/layer), not a measured water depth"
SAFETY_TAIL = "nên kiểm tra tình trạng trước khi đi"
ADVICE_TUNNEL = "{label}: địa hình thấp, nước dễ dồn khi mưa lớn/triều cường; " + SAFETY_TAIL
ADVICE_OTHER = (
    "{label}: đoạn đi dưới mặt đất/qua hầm theo dữ liệu OSM "
    "(chưa có số đo độ sâu hay mức ngập); " + SAFETY_TAIL
)
KIND_PREFIX = {
    "tunnel": "Đoạn hầm",
    "building_passage": "Đoạn lối đi xuyên tòa nhà",
    "culvert": "Đoạn cống",
    "layer<0": "Đoạn dưới mặt đất (layer<0)",
}


def match_overpass_to_graph(
    ways: Iterable[dict[str, Any]], graph: nx.MultiDiGraph
) -> list[dict[str, Any]]:
    """Graph edges whose OSM way id(s) appear in the Overpass result (match by osmid).

    Returns records in the same shape as graph_source.extract_from_graph, with the
    Overpass tags/name preferred (they are the live data) and source='overpass'.
    """
    by_id = {int(w["osm_id"]): w for w in ways}
    out = []
    # Walk every edge (not only tagged ones): the live data may know more.
    for u, v, key, data in graph.edges(keys=True, data=True):
        hits = [i for i in osm_ids(data.get("osmid")) if i in by_id]
        if not hits:
            continue
        # Prefer a genuine underpass/tunnel way over excluded building_passage/culvert ways
        chosen_way = None
        chosen_kind = None
        for hit_id in hits:
            w = by_id[hit_id]
            k_kind = tunnel_kind(w.get("tags", {})) or "tunnel"
            if k_kind not in EXCLUDED_KINDS:
                chosen_way = w
                chosen_kind = k_kind
                break
        if chosen_way is None:
            continue
        way = chosen_way
        tags = way.get("tags", {})
        kind = chosen_kind or "tunnel"
        hw = decode(data.get("highway"))
        out.append({
            "edge": (int(u), int(v), int(key)),
            "edge_id": f"{int(u)}:{int(v)}:{int(key)}",
            "osm_ids": osm_ids(data.get("osmid")),
            "name": clean_name(way.get("name")) or clean_name(data.get("name")),
            "kind": kind,
            "highway": str(hw),
            "length_m": float(data.get("length", 0.0)),
            "tags": {k: tags.get(k) for k in ("tunnel", "layer", "bridge")},
            "geometry": edge_coords(graph, u, v, data),
            "source": "overpass",
        })
    return out


def _label(record: dict[str, Any]) -> str:
    """'Hầm ...' only when the OSM name itself starts with 'Hầm'; else a neutral prefix."""
    kind = record.get("kind") or "tunnel"
    prefix = KIND_PREFIX.get(kind, "Đoạn dưới mặt đất")
    name = unicodedata.normalize("NFC", record.get("name") or "")
    if not name:
        ids = record.get("osm_ids") or []
        return f"{prefix} không tên" + (f" (OSM way {ids[0]})" if ids else "")
    if name.lower().startswith("hầm"):
        return name
    return f"{prefix} trên {name}"


def advice_for_record(record: dict[str, Any], label: str | None = None) -> str:
    """Advice text: the 'low terrain' wording only for kind == 'tunnel'."""
    label = label or _label(record)
    template = ADVICE_TUNNEL if record.get("kind", "tunnel") == "tunnel" else ADVICE_OTHER
    return template.format(label=label)


def _group_key(record: dict[str, Any]) -> Any:
    return record.get("name") or tuple(sorted(record.get("osm_ids") or [])) or record["edge_id"]


# QĐ12: ground-level building passages and waterway culverts are not road
# underpasses; they are excluded from the terrain-trap warning.
EXCLUDED_KINDS = frozenset({"building_passage", "culvert"})
# QĐ12: the static flag only raises a context warning during heavy rain.
# 15 mm/h matches the overlay safety-hold rain threshold (design assumption).
HEAVY_RAIN_MM_H = 15.0


def warnings_for_route(
    route_edges: Sequence[tuple[int, int, int]],
    underpass_edges: Iterable[dict[str, Any]],
    *,
    source: str = "graph OSM tags",
    rain_mm_h: float | None = None,
) -> list[dict[str, Any]]:
    """Advisory warnings, one per contiguous run of route edges inside the same underpass.

    Does not alter routing; returns [] when the route touches no underpass edge.
    rain_mm_h: current rainfall; below HEAVY_RAIN_MM_H no warning is raised.
    Unknown rainfall (None) keeps the warning (fail-closed).
    """
    if rain_mm_h is not None and rain_mm_h < HEAVY_RAIN_MM_H:
        return []
    index = {
        rec["edge"]: rec for rec in underpass_edges if rec.get("kind") not in EXCLUDED_KINDS
    }
    runs: list[list[dict[str, Any]]] = []
    previous_key = None
    for edge in route_edges:
        record = index.get(tuple(edge))
        if record is None:
            previous_key = None
            continue
        key = _group_key(record)
        if runs and previous_key == key:
            runs[-1].append(record)
        else:
            runs.append([record])
        previous_key = key
    warnings = []
    for run in runs:
        first = run[0]
        label = _label(first)
        warnings.append(
            {
                "name": first.get("name"),
                "label": label,
                "kind": first["kind"],
                "length_m": round(sum(r["length_m"] for r in run), 1),
                "edge_ids": [r["edge_id"] for r in run],
                "osm_ids": sorted({i for r in run for i in r.get("osm_ids", [])}),
                "advice": advice_for_record(first, label),
                "basis": BASIS,
                "source": source,
                "geometry": [p for r in run for p in r["geometry"]],
            }
        )
    return warnings
