"""CLI: python run_underpass.py {list,refresh,route} --help (or python -m smartroute.underpass)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from .client import AREA_BBOX, AREA_CACHE, OverpassError, fetch_underpasses, read_cache
from .graph_source import (
    GRAPH_FILES,
    extract_from_graph,
    graph_files,
    load_underpass_edges,
    unique_underpasses,
)
from .map_writer import write_map
from .matcher import (
    BASIS,
    _label,
    advice_for_record,
    match_overpass_to_graph,
    warnings_for_route,
)


def parse_latlon(values: list[str]) -> tuple[float, float]:
    """Accept '10.78,106.71' (one argument, quoted) or '10.78 106.71' (two arguments).

    PowerShell turns an unquoted 10.78,106.71 into two arguments, so both must work.
    """
    parts = " ".join(values).replace(",", " ").split()
    if len(parts) != 2:
        raise ValueError("expected LAT,LON")
    return float(parts[0]), float(parts[1])


class LatLonAction(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        try:
            setattr(namespace, self.dest, parse_latlon(values))
        except ValueError as error:
            raise argparse.ArgumentError(
                self, "expected LAT LON, e.g. 10.8012 106.7101 or '10.8012,106.7101'"
            ) from error


def cmd_list(args: argparse.Namespace) -> int:
    records = unique_underpasses(load_underpass_edges(args.graph, args.area))
    total_edges = sum(len(r["edge_ids"]) for r in records)
    print(f"Underpass edges from OSM tags in '{args.graph}' graph "
          f"({graph_files(args.area)[args.graph].name}): {total_edges} directed edges, "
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
        args.cache = args.cache or AREA_CACHE[args.area]
        ways = fetch_underpasses(AREA_BBOX[args.area], cache_path=args.cache, info=info)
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

    graph = load_graph(graph_files(args.area)[args.graph])
    args.cache = args.cache or AREA_CACHE[args.area]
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

    ways = None
    notice = None
    if args.source != "graph":
        try:
            ways = read_cache(args.cache, expected_bbox=AREA_BBOX[args.area])
        except OverpassError as error:
            if args.source == "cache":
                print(f"CACHE UNUSABLE: {error}", file=sys.stderr)
                return 2
            notice = f"cache ignored ({error})"
        if ways is not None and len(ways) == 0:
            if args.source == "cache":
                print(f"Cache {args.cache} has 0 ways; run `python run_underpass.py refresh --area {args.area}`",
                      file=sys.stderr)
                return 2
            notice = f"cache {args.cache} has 0 ways, ignored"
            ways = None
    if ways is not None:
        underpasses = match_overpass_to_graph(ways, graph)
        source = f"live Overpass cache ({args.cache}, {len(ways)} ways)"
        if args.source == "auto":
            by_edge = {rec["edge"]: rec for rec in extract_from_graph(graph)}
            by_edge.update({rec["edge"]: rec for rec in underpasses})
            underpasses = list(by_edge.values())
            source += " and OSM tags stored in graph file"
    elif args.source == "cache":
        print(f"No cache at {args.cache}; run `python run_underpass.py refresh --area {args.area}`", file=sys.stderr)
        return 2
    else:
        underpasses = extract_from_graph(graph)
        source = "OSM tags stored in graph file (offline)"
        if args.source == "auto":
            source += " — " + (notice or "no live cache found")
    if args.source != "cache" and graph.graph.get("underpass_layer_source"):
        source += f" + checksum-matched OSM layer tags ({graph.graph['underpass_layer_source']})"
    print(f"Underpass source: {source}; {len(underpasses)} underpass edges in graph")
    warnings = warnings_for_route(result.edges, underpasses, source=source, rain_mm_h=args.rain_mm_h)
    if not warnings:
        print("No underpass identified in the selected OSM data for this route.")
    for w in warnings:
        print(f"WARNING: {w['advice']}")
        print(f"   kind={w['kind']} length_m={w['length_m']} edges={','.join(w['edge_ids'])} "
              f"osm_ids={w['osm_ids']}")
        print(f"   basis: {w['basis']}")
    if args.map:
        def advice_for(rec):
            label = _label(rec)
            return label, advice_for_record(rec, label)
        summary = f"{result.distance_m:.0f} m, ETA {result.total_time_s:.0f} s, {args.vehicle}"
        out = write_map(args.map, underpasses, warnings, result.coords,
                        basis=BASIS, advice_for=advice_for, route_summary=summary)
        print(f"Map written: {out} (viewing needs internet for Leaflet CDN + OSM tiles)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python run_underpass.py", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    areas = sorted(AREA_BBOX)
    p = sub.add_parser("list", help="underpass edges from OSM tags in the graph files (offline)")
    p.add_argument("--graph", choices=sorted(GRAPH_FILES), default="motorbike")
    p.add_argument("--area", choices=areas, default="binh_thanh")
    p.set_defaults(func=cmd_list)
    p = sub.add_parser("refresh", help="query Overpass live and write the cache (needs internet)")
    p.add_argument("--area", choices=areas, default="binh_thanh")
    p.add_argument("--cache", type=Path, help="default: data/cache/underpass_overpass[_<area>].json")
    p.set_defaults(func=cmd_refresh)
    p = sub.add_parser("route", help="plan a route and warn about underpasses on it")
    p.add_argument("--from", dest="origin", action=LatLonAction, nargs="+", required=True,
                   metavar="LAT[,LON]", help="start: --from 10.78935 106.71114 "
                   "or --from '10.78935,106.71114' (both forms work in PowerShell)")
    p.add_argument("--to", dest="destination", action=LatLonAction, nargs="+", required=True,
                   metavar="LAT[,LON]", help="end: --to 10.79191 106.71958 "
                   "or --to '10.79191,106.71958'")
    p.add_argument("--vehicle", choices=["SCOOTER_AUTO", "SEDAN", "MOTORBIKE_MANUAL", "SUV"],
                   default="SCOOTER_AUTO")
    p.add_argument("--graph", choices=sorted(GRAPH_FILES), default="motorbike")
    p.add_argument("--source", choices=["auto", "cache", "graph"], default="auto",
                   help="auto: supplement graph tags with matching cached Overpass ways")
    p.add_argument("--area", choices=areas, default="binh_thanh")
    p.add_argument("--cache", type=Path, help="default: data/cache/underpass_overpass[_<area>].json")
    p.add_argument("--depart", default="2026-11-12T17:30:00+07:00")
    p.add_argument("--rain-mm-h", type=float, default=None,
                   help="Optional current/forecast rainfall rate (mm/h) for QĐ12 rain-conditional escalation")
    p.add_argument("--map", type=Path, help="write a Leaflet HTML map here")
    p.set_defaults(func=cmd_route)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows redirects default to cp1252/cp1258
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
