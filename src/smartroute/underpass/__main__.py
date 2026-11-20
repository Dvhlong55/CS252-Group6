"""CLI: python -m smartroute.underpass {list,refresh,route} --help."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from .client import DEFAULT_CACHE, OverpassError, fetch_underpasses, read_cache
from .graph_source import GRAPH_FILES, extract_from_graph, load_underpass_edges, unique_underpasses
from .map_writer import write_map
from .matcher import ADVICE_TEMPLATE, BASIS, _label, match_overpass_to_graph, warnings_for_route


def _latlon(text: str) -> tuple[float, float]:
    try:
        lat, lon = (float(x) for x in text.split(","))
    except ValueError as error:
        raise argparse.ArgumentTypeError("expected LAT,LON, e.g. 10.8012,106.7101") from error
    return lat, lon


def cmd_list(args: argparse.Namespace) -> int:
    records = unique_underpasses(load_underpass_edges(args.graph))
    total_edges = sum(len(r["edge_ids"]) for r in records)
    print(f"Underpass edges from OSM tags in '{args.graph}' graph "
          f"({GRAPH_FILES[args.graph].name}): {total_edges} directed edges, "
          f"{len(records)} distinct OSM way sets")
    print(f"Basis: {BASIS}")
    print("kind | highway | length_m | edges | name | osm_ids")
    for rec in sorted(records, key=lambda r: (r["name"] or "~", r["osm_ids"])):
        print(f"{rec['kind']} | {rec['highway']} | {rec['length_m']:.0f} | {len(rec['edge_ids'])} | "
              f"{rec['name'] or '(unnamed)'} | {','.join(map(str, rec['osm_ids']))}")
    return 0


def cmd_refresh(args: argparse.Namespace) -> int:
    info: dict = {}
    try:
        ways = fetch_underpasses(cache_path=args.cache, info=info)
    except OverpassError as error:
        print(f"OVERPASS FAILED: {error}", file=sys.stderr)
        return 2
    print(f"HTTP status: {info['http_status']}  mirror: {info['url']}")
    print(f"Elements (ways): {len(ways)}")
    for way in ways[:20]:
        print(f"  way {way['osm_id']} | {way['name'] or '(unnamed)'} | "
              f"tunnel={way['tags'].get('tunnel')} layer={way['tags'].get('layer')}")
    print(f"Cache written: {args.cache}")
    return 0


def cmd_route(args: argparse.Namespace) -> int:
    from smartroute.routing.api import plan_route
    from smartroute.routing.costs import ICT
    from smartroute.routing.graph_builder import load_graph
    from smartroute.routing.stubs import DictOverlay
    from smartroute.routing.types import RouteStatus, Vehicle

    graph = load_graph(GRAPH_FILES[args.graph])
    depart = datetime.fromisoformat(args.depart)
    if depart.tzinfo is None:
        depart = depart.replace(tzinfo=ICT)
    result = plan_route(
        args.origin, args.destination, depart.timestamp(), Vehicle(args.vehicle),
        overlay=DictOverlay({}, updated_at=depart.timestamp()),  # empty: no flood reports
        graph=graph, k_alternatives=0,
    )
    print(f"status={result.status.value} distance_m={result.distance_m:.0f} "
          f"ETA_s={result.total_time_s:.0f} edges={len(result.edges)} graph={args.graph}")
    if result.status not in (RouteStatus.OK, RouteStatus.DEGRADED_DATA):
        print("; ".join(result.explanation), file=sys.stderr)
        return 1

    ways = None if args.source == "graph" else read_cache(args.cache)
    if ways is not None:
        underpasses = match_overpass_to_graph(ways, graph)
        source = f"live Overpass cache ({args.cache}, {len(ways)} ways)"
    elif args.source == "cache":
        print(f"No cache at {args.cache}; run `python -m smartroute.underpass refresh`", file=sys.stderr)
        return 2
    else:
        underpasses = extract_from_graph(graph)
        source = "OSM tags stored in graph file (offline; no live cache found)"
    print(f"Underpass source: {source}; {len(underpasses)} underpass edges in graph")
    warnings = warnings_for_route(result.edges, underpasses, source=source)
    if not warnings:
        print("No underpass on this route.")
    for w in warnings:
        print(f"WARNING: {w['advice']}")
        print(f"   kind={w['kind']} length_m={w['length_m']} edges={','.join(w['edge_ids'])} "
              f"osm_ids={w['osm_ids']}")
        print(f"   basis: {w['basis']}")
    if args.map:
        def advice_for(rec):
            label = _label(rec)
            return label, ADVICE_TEMPLATE.format(label=label)
        summary = f"{result.distance_m:.0f} m, ETA {result.total_time_s:.0f} s, {args.vehicle}"
        out = write_map(args.map, underpasses, warnings, result.coords,
                        basis=BASIS, advice_for=advice_for, route_summary=summary)
        print(f"Map written: {out} (viewing needs internet for Leaflet CDN + OSM tiles)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m smartroute.underpass", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("list", help="underpass edges from OSM tags in the graph files (offline)")
    p.add_argument("--graph", choices=sorted(GRAPH_FILES), default="motorbike")
    p.set_defaults(func=cmd_list)
    p = sub.add_parser("refresh", help="query Overpass live and write the cache (needs internet)")
    p.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    p.set_defaults(func=cmd_refresh)
    p = sub.add_parser("route", help="plan a route and warn about underpasses on it")
    p.add_argument("--from", dest="origin", type=_latlon, required=True, metavar="LAT,LON")
    p.add_argument("--to", dest="destination", type=_latlon, required=True, metavar="LAT,LON")
    p.add_argument("--vehicle", choices=["SCOOTER_AUTO", "SEDAN", "MOTORBIKE_MANUAL", "SUV"],
                   default="SCOOTER_AUTO")
    p.add_argument("--graph", choices=sorted(GRAPH_FILES), default="motorbike")
    p.add_argument("--source", choices=["auto", "cache", "graph"], default="auto",
                   help="auto: live cache if present else graph tags")
    p.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--depart", default="2026-11-12T17:30:00+07:00")
    p.add_argument("--map", type=Path, help="write a Leaflet HTML map here")
    p.set_defaults(func=cmd_route)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
