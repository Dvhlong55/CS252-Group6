"""Offline demo: python -m smartroute.routing.cli --help."""

import argparse
import json
from datetime import datetime

from .api import plan_route
from .costs import ICT
from .stubs import DictOverlay
from .temporal import ForecastOverlay
from .types import HazardOverlay, HazardState, Vehicle, edge_from_string


def main() -> None:
    """Print a verified route table; coordinates degrees, elapsed times seconds."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="origin", required=True)
    parser.add_argument("--to", dest="destination", required=True)
    parser.add_argument(
        "--vehicle", choices=[v.value for v in Vehicle], default="SCOOTER_AUTO"
    )
    parser.add_argument("--depart", default="2026-11-12T17:30:00+07:00")
    parser.add_argument("--model", choices=["V1", "V2", "V3", "V3-TD"], default="V3")
    parser.add_argument("--algorithm", choices=["astar", "dijkstra"], default="astar")
    parser.add_argument("--alternatives", type=int, default=2)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--flood-edge", help="Synthetic demo only: u:v:key")
    parser.add_argument(
        "--depth", type=float, default=0.32, help="Synthetic water depth in metres"
    )
    parser.add_argument("--closed", action="store_true", help="Synthetic CLOSED flag")
    parser.add_argument("--flood-start-after", type=float, default=0)
    parser.add_argument("--flood-end-after", type=float)
    args = parser.parse_args()

    def endpoint(text: str) -> tuple[float, float] | int:
        if "," not in text:
            return int(text)
        lat, lon = map(float, text.split(","))
        return lat, lon

    departure = datetime.fromisoformat(args.depart)
    if departure.tzinfo is None:
        departure = departure.replace(tzinfo=ICT)
    overlay: HazardOverlay | None = None
    if args.flood_edge:
        overlay = DictOverlay(
            {
                edge_from_string(args.flood_edge): HazardState(
                    args.depth,
                    frozenset({"CLOSED"}) if args.closed else frozenset(),
                    departure.timestamp(),
                )
            },
            decay_per_min=0,
            updated_at=departure.timestamp(),
        )
    if args.flood_edge and (
        args.model == "V3-TD"
        or args.flood_start_after
        or args.flood_end_after is not None
    ):
        events: list[tuple[float, HazardState | None]] = [
            (
                departure.timestamp() + args.flood_start_after,
                HazardState(
                    args.depth, frozenset({"CLOSED"}) if args.closed else frozenset()
                ),
            )
        ]
        if args.flood_end_after is not None:
            if args.flood_end_after <= args.flood_start_after:
                parser.error("Flood recession must follow onset")
            events.append((departure.timestamp() + args.flood_end_after, None))
        overlay = ForecastOverlay({edge_from_string(args.flood_edge): events})
    result = plan_route(
        endpoint(args.origin),
        endpoint(args.destination),
        departure.timestamp(),
        Vehicle(args.vehicle),
        cost_model=args.model,
        algorithm=args.algorithm,
        k_alternatives=args.alternatives,
        overlay=overlay,
    )
    if args.json:
        print(
            json.dumps(
                result.to_dict(include_telemetry=True),
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            )
        )
    else:
        print(
            "status | model | distance_m | ETA_s | drive_s | signal_s | hazard_s | latency_ms"
        )
        print(
            f"{result.status.value} | {result.cost_model} | {result.distance_m:.1f} | {result.total_time_s:.2f} | {result.breakdown.drive_s:.2f} | {result.breakdown.signal_s:.2f} | {result.breakdown.hazard_s:.2f} | {result.latency_ms:.2f}"
        )
        for reason in result.explanation:
            print(reason)
        for index, alternative in enumerate(result.alternatives, 1):
            print(
                f"Alternative {index}: ETA {alternative.total_time_s:.1f}s, ΔETA {alternative.delta_eta_s:+.1f}s, Δdistance {alternative.delta_distance_m:+.1f}m"
            )


if __name__ == "__main__":
    main()
