"""Run with python -m src.flood_predictor --start ... --end ..."""

import argparse
import json
import sys
from datetime import date, datetime, timezone

from .gee_rain import PROVIDERS as GEE_PROVIDERS
from .history import collect_history
from src.input_understanding.geocoding import geocode_address


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Download GEE satellite rain and reconstruct local harmonic tide history.")
    parser.add_argument("--start", required=True, type=date.fromisoformat, help="First UTC date, YYYY-MM-DD")
    parser.add_argument("--end", required=True, type=date.fromisoformat, help="Last UTC date, inclusive")
    parser.add_argument("--address", help="Resolve a street address or named place near Binh Thanh")
    parser.add_argument("--location-candidate", help="Select a candidate ID from an ambiguous address lookup")
    parser.add_argument("--latitude", type=float, help="Rain latitude (default without address: 10.81)")
    parser.add_argument("--longitude", type=float, help="Rain longitude (default without address: 106.71)")
    parser.add_argument("--marine-latitude", type=float, help="Optional separate marine input location")
    parser.add_argument("--marine-longitude", type=float)
    parser.add_argument("--phu-an-csv", help="phu_an_observed.csv from the KTTV importer; skips Marine API")
    parser.add_argument("--rain-source", choices=("open-meteo", *GEE_PROVIDERS), default="gee-gsmap")
    parser.add_argument("--gee-project", help="Earth Engine Cloud project; defaults to GEE_PROJECT")
    parser.add_argument("--tide-source", choices=("harmonic", "phu-an-csv", "open-meteo"),
                        help="Default: harmonic; --phu-an-csv selects observed extrema if no source is set")
    parser.add_argument("--tide-model", help="Fitted UTide station model JSON; required for harmonic tide")
    parser.add_argument("--output", default="data/flood/history")
    parser.add_argument("--chunk-days", type=int, default=31)
    parser.add_argument("--timeout", type=float, default=30, help="Legacy Open-Meteo HTTP timeout in seconds")
    args = parser.parse_args()
    if args.address is not None and (args.latitude is not None or args.longitude is not None):
        parser.error("Use --address OR --latitude/--longitude")
    if (args.latitude is None) != (args.longitude is None):
        parser.error("Supply both --latitude and --longitude")
    if args.location_candidate and args.address is None:
        parser.error("--location-candidate requires --address")
    if args.phu_an_csv and (args.marine_latitude is not None or args.marine_longitude is not None):
        parser.error("--phu-an-csv cannot be combined with marine coordinates")
    if args.end >= datetime.now(timezone.utc).date():
        parser.error("Historical end date must be before today (UTC)")
    try:
        location = None
        if args.address is not None:
            location = geocode_address(args.address, candidate_id=args.location_candidate)
            if location["status"] not in ("MATCHED", "SELECTED"):
                parser.exit(2, json.dumps(location, ensure_ascii=False, indent=2) +
                            "\nAddress unresolved: refine it or explicitly select --location-candidate. No weather request was sent.\n")
            latitude, longitude = location["latitude"], location["longitude"]
            print(f"Location: {location['matched_address']} ({latitude}, {longitude})")
            print(location["attribution"])
        else:
            latitude = args.latitude if args.latitude is not None else 10.81
            longitude = args.longitude if args.longitude is not None else 106.71
        run_dir, manifest = collect_history(
            args.start, args.end, latitude, longitude, args.output,
            marine_latitude=args.marine_latitude, marine_longitude=args.marine_longitude,
            chunk_days=args.chunk_days, timeout=args.timeout, phu_an_csv=args.phu_an_csv,
            location_metadata=location, rain_source=args.rain_source,
            tide_source=args.tide_source or ("phu-an-csv" if args.phu_an_csv else "harmonic"),
            tide_model=args.tide_model, gee_project=args.gee_project)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    print(f"Output: {run_dir.resolve()}")
    print(f"Status: {manifest['status']}; hours: {manifest['row_count']}")
    for column, count in manifest["available_counts"].items():
        print(f"  {column}: {count}/{manifest['row_count']} available")
    for entry in manifest["requests"]:
        if entry["status"] == "error":
            print(f"  {entry['source']}: {entry['error']}")
    print("Missing values stay blank in CSV. Details: manifest.json")
    return 0 if manifest["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
