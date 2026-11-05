"""Uncalibrated M5 baseline; road elevation is supplied by M2.

Historical reconstruction from downloaded rain and Phu An observations is supported.
This module does not turn historical observations into an as-issued forecast.
"""

import argparse
from bisect import bisect_left, bisect_right
import csv
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path

from .history import load_phu_an_observations


def _number(name, value, *, minimum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")


def _utc(value):
    value = datetime.fromisoformat(value) if isinstance(value, str) else value
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamps must include a timezone, e.g. 2026-02-21T07:00:00+07:00")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class WaterDepthResult:
    h_water_m: float | None
    tidal_depth_m: float | None
    rain_ponding_m: float | None
    road_elevation_m: float
    tide_level_in_road_datum_m: float | None
    rainfall_mm: float | None
    duration_hours: float
    drainage_capacity_mm_h: float
    basin_connected: bool
    tide_to_road_offset_m: float
    status: str
    reason_codes: tuple[str, ...]
    runoff_accumulation_ratio: float = 1.0


def calculate_h_water(*, road_elevation_m: float, tide_level_m: float | None,
                      rainfall_mm: float | None, duration_hours: float = 1.0,
                      drainage_capacity_mm_h: float = 0.0, basin_connected: bool = True,
                      tide_to_road_offset_m: float = 0.0,
                      runoff_accumulation_ratio: float = 1.0) -> WaterDepthResult:
    """Calculate the report's B0 baseline, in metres above the road.

    H = I_basin * max(0, tide + offset - road_elevation)
        + max(0, rainfall_mm - drainage_capacity_mm_h * duration_hours) / 1000

    `rainfall_mm` is the TOTAL over the window, not mm/h or rain probability.
    Offset converts the tide's datum to M2's road datum; default 0 assumes agreement.
    Default drainage=0 and basin_connected=True are explicit prototype assumptions.
    No ponding state is carried between calls. Missing inputs never mean dry.
    """
    _number("road_elevation_m", road_elevation_m)
    _number("tide_to_road_offset_m", tide_to_road_offset_m)
    _number("duration_hours", duration_hours, minimum=0)
    _number("drainage_capacity_mm_h", drainage_capacity_mm_h, minimum=0)
    _number("runoff_accumulation_ratio", runoff_accumulation_ratio, minimum=0)
    if duration_hours == 0:
        raise ValueError("duration_hours must be positive")
    if not isinstance(basin_connected, bool):
        raise ValueError("basin_connected must be bool")
    if tide_level_m is not None:
        _number("tide_level_m", tide_level_m)
    if rainfall_mm is not None:
        _number("rainfall_mm", rainfall_mm, minimum=0)
    tide = tide_level_m + tide_to_road_offset_m if tide_level_m is not None else None
    tidal_depth = (max(0.0, tide - road_elevation_m) if tide is not None else None) if basin_connected else 0.0
    ponding = max(0.0, rainfall_mm - drainage_capacity_mm_h * duration_hours) * runoff_accumulation_ratio / 1000 if rainfall_mm is not None else None
    reasons = []
    if basin_connected and tide is None:
        reasons.append("MISSING_TIDE")
    if ponding is None:
        reasons.append("MISSING_RAIN")
    total = tidal_depth + ponding if not reasons else None
    if any(value is not None and not math.isfinite(value) for value in (tide, tidal_depth, ponding, total)):
        raise ValueError("Inputs overflowed the water depth calculation")
    return WaterDepthResult(total, tidal_depth, ponding, road_elevation_m, tide, rainfall_mm,
                            duration_hours, drainage_capacity_mm_h, basin_connected, tide_to_road_offset_m,
                            "NO_DATA" if reasons else "UNCALIBRATED", tuple(reasons),
                            runoff_accumulation_ratio)


class HistoricalWaterEstimator:
    """Load files once, then estimate many M2 road edges without web access.

    Linear interpolation of alternating extrema is a configurable approximation.
    No extrapolation, gap filling in rainfall, or mixing forecasts with observations.
    """

    def __init__(self, hourly_csv, phu_an_csv):
        self.hourly_csv = str(Path(hourly_csv).resolve())
        self.phu_an_csv = str(Path(phu_an_csv).resolve())
        _, self._tide = load_phu_an_observations(phu_an_csv)
        self._tide_times = sorted(self._tide)
        rainfall = {}
        with Path(hourly_csv).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not {"time_utc", "precipitation_mm"}.issubset(reader.fieldnames or []):
                raise ValueError("Rain CSV needs time_utc and precipitation_mm columns")
            for row in reader:
                end = _utc(row["time_utc"])
                start = _utc(row["precipitation_interval_start_utc"]) if row.get("precipitation_interval_start_utc") else end - timedelta(hours=1)
                if end - start != timedelta(hours=1):
                    raise ValueError("Expected one-hour precipitation intervals")
                if end in rainfall:
                    raise ValueError("Duplicate rainfall interval")
                amount = float(row["precipitation_mm"]) if row["precipitation_mm"].strip() else None
                if amount is not None:
                    _number("precipitation_mm", amount, minimum=0)
                rainfall[end] = (start, amount)
        self._rain = rainfall
        self._rain_times = sorted(rainfall)
        for left, right in zip(self._rain_times, self._rain_times[1:]):
            if rainfall[right][0] < left:
                raise ValueError("Overlapping rainfall intervals")

    @classmethod
    def from_series(cls, rainfall, tide):
        """Reuse normalized series in batch pipelines; no repeated CSV reads per edge.

        rainfall maps UTC hourly interval ends to precipitation totals (mm or None).
        tide uses the normalized load_phu_an_observations result.
        """
        instance = cls.__new__(cls)
        instance.hourly_csv = instance.phu_an_csv = "in_memory"
        instance._tide = {_utc(t): row for t, row in tide.items()}
        instance._tide_times = sorted(instance._tide)
        instance._rain = {}
        for timestamp, amount in rainfall.items():
            end = _utc(timestamp)
            if amount is not None:
                _number("precipitation_mm", amount, minimum=0)
            if end in instance._rain:
                raise ValueError("Duplicate rainfall interval")
            instance._rain[end] = (end - timedelta(hours=1), amount)
        instance._rain_times = sorted(instance._rain)
        if any((right - left).total_seconds() < 3600 for left, right in
               zip(instance._rain_times, instance._rain_times[1:])):
            raise ValueError("Overlapping rainfall intervals")
        return instance

    def rainfall_at(self, at, window_hours=1):
        _number("window_hours", window_hours, minimum=0)
        if not window_hours:
            raise ValueError("window_hours must be positive")
        return self._rainfall(_utc(at), window_hours)

    def tide_at(self, at, max_gap_hours=12, interpolate=True):
        _number("max_gap_hours", max_gap_hours, minimum=0)
        if not max_gap_hours:
            raise ValueError("max_gap_hours must be positive")
        return self._tide_at(_utc(at), max_gap_hours, interpolate)

    def _rainfall(self, at, window_hours):
        beginning = at - timedelta(hours=window_hours)
        cursor, total, partial = beginning, 0.0, False
        index = bisect_right(self._rain_times, beginning)
        for end in self._rain_times[index:]:
            start, amount = self._rain[end]
            if start >= at:
                break
            left, right = max(start, beginning), min(end, at)
            if left != cursor or amount is None:
                return None, "MISSING_RAIN_INTERVAL"
            seconds = (right - left).total_seconds()
            total += amount * seconds / 3600
            partial = partial or seconds < 3600
            cursor = right
            if cursor == at:
                return total, "uniform_within_hour" if partial else "hourly_total"
        return None, "MISSING_RAIN_INTERVAL"

    def _tide_at(self, at, max_gap_hours, interpolate):
        index = bisect_left(self._tide_times, at)
        if index < len(self._tide_times) and self._tide_times[index] == at:
            row = self._tide[at]
            return row["phu_an_level_m"], {"method": "observed_extremum", "points": [dict(time_utc=at.isoformat(), **row)]}
        if not interpolate:
            return None, {"method": "unavailable", "reason": "NO_EXACT_TIDE_OBSERVATION"}
        if index == 0 or index == len(self._tide_times):
            return None, {"method": "unavailable", "reason": "TIDE_NOT_BRACKETED"}
        left, right = self._tide_times[index - 1:index + 1]
        a, b = self._tide[left], self._tide[right]
        gap = (right - left).total_seconds() / 3600
        if gap > max_gap_hours:
            return None, {"method": "unavailable", "reason": "TIDE_GAP_TOO_LARGE", "gap_hours": gap}
        if a["phu_an_event_type"] == b["phu_an_event_type"]:
            return None, {"method": "unavailable", "reason": "NON_ALTERNATING_EXTREMA"}
        fraction = (at - left).total_seconds() / (right - left).total_seconds()
        level = a["phu_an_level_m"] + fraction * (b["phu_an_level_m"] - a["phu_an_level_m"])
        return level, {"method": "linear_between_extrema", "gap_hours": gap,
                       "points": [dict(time_utc=left.isoformat(), **a), dict(time_utc=right.isoformat(), **b)]}

    def estimate(self, *, at: datetime | str, road_elevation_m: float,
                 rain_window_hours: float = 1.0, drainage_capacity_mm_h: float = 0.0,
                 basin_connected: bool = True, tide_to_road_offset_m: float = 0.0,
                 max_tide_gap_hours: float = 12.0, interpolate_tide: bool = True,
                 runoff_accumulation_ratio: float = 1.0) -> dict:
        """Historical B0 estimate at t0; elevation/basin mask come from M2.

        Uses the latest bulletin revisions, including observations published after t0.
        Therefore the result is a historical reconstruction, not a live prediction.
        """
        at = _utc(at)
        for name, value in (("rain_window_hours", rain_window_hours), ("max_tide_gap_hours", max_tide_gap_hours)):
            _number(name, value, minimum=0)
            if value == 0:
                raise ValueError(f"{name} must be positive")
        if not isinstance(interpolate_tide, bool):
            raise ValueError("interpolate_tide must be bool")
        rain, rain_method = self._rainfall(at, rain_window_hours)
        tide, provenance = self._tide_at(at, max_tide_gap_hours, interpolate_tide) if basin_connected else (None, {"method": "not_required"})
        result = asdict(calculate_h_water(
            road_elevation_m=road_elevation_m, tide_level_m=tide, rainfall_mm=rain,
            duration_hours=rain_window_hours, drainage_capacity_mm_h=drainage_capacity_mm_h,
            basin_connected=basin_connected, tide_to_road_offset_m=tide_to_road_offset_m,
            runoff_accumulation_ratio=runoff_accumulation_ratio))
        result.update(time_utc=at.isoformat(), mode="historical_reconstruction", model_version="b0-v1",
                      tide_input=provenance, rain_method=rain_method,
                      rain_window_start_utc=(at - timedelta(hours=rain_window_hours)).isoformat(),
                      sources={"hourly_csv": self.hourly_csv, "phu_an_csv": self.phu_an_csv},
                      assumptions=["Phu An level represents the edge's local tide before applying the datum offset.",
                                   "Datum offset, basin connectivity and drainage are supplied assumptions, not calibrated parameters.",
                                   "Additive tide plus excess rainfall; no carried ponding state or hydraulic simulation."])
        return result


def main():
    parser = argparse.ArgumentParser(description="Estimate historical H_water from rain, Phu An and an M2 road elevation")
    parser.add_argument("--hourly-csv", required=True)
    parser.add_argument("--phu-an-csv", required=True, help="Observed extrema CSV (not forecasts)")
    parser.add_argument("--at", required=True, help="ISO timestamp including timezone")
    parser.add_argument("--road-elevation-m", type=float, required=True)
    parser.add_argument("--rain-window-hours", type=float, default=1)
    parser.add_argument("--drainage-capacity-mm-h", type=float, default=0)
    parser.add_argument("--tide-to-road-offset-m", type=float, default=0)
    parser.add_argument("--max-tide-gap-hours", type=float, default=12)
    parser.add_argument("--no-tidal-connection", action="store_true")
    parser.add_argument("--no-interpolation", action="store_true")
    parser.add_argument("--output", help="Optional JSON output file")
    args = parser.parse_args()
    try:
        estimator = HistoricalWaterEstimator(args.hourly_csv, args.phu_an_csv)
        result = estimator.estimate(
            at=args.at, road_elevation_m=args.road_elevation_m,
            rain_window_hours=args.rain_window_hours, drainage_capacity_mm_h=args.drainage_capacity_mm_h,
            basin_connected=not args.no_tidal_connection, tide_to_road_offset_m=args.tide_to_road_offset_m,
            max_tide_gap_hours=args.max_tide_gap_hours, interpolate_tide=not args.no_interpolation)
        output = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        if args.output:
            path = Path(args.output)
            if path.resolve() in (Path(args.hourly_csv).resolve(), Path(args.phu_an_csv).resolve()):
                raise ValueError("Output cannot overwrite an input CSV")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(output, encoding="utf-8")
        print(output)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    return 2 if result["status"] == "NO_DATA" else 0


if __name__ == "__main__":
    raise SystemExit(main())
