"""Replay and evaluate the Binh Thanh storm sample offline.

Run from any directory with project dependencies:
  python -X utf8 tests/benchmark/replay_binh_thanh_storms.py
  python -X utf8 tests/benchmark/replay_binh_thanh_storms.py --evaluate --mode b0
  python -X utf8 tests/benchmark/replay_binh_thanh_storms.py --evaluate --mode b1 --export-15min tests/evaluation_results/binh_thanh_b1_v4_15min.json
"""
import argparse
import copy
import json
import math
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import transform

from flood_predictor.harmonic_tide import load_model
from flood_predictor.rain_bias import apply_bias_correction
from flood_predictor.response_groups import effective_parameters
from flood_predictor.road_provider import M2RoadProvider
from flood_predictor.water_depth import (
    HistoricalWaterEstimator,
    calculate_h_water,
    effective_drainage_capacity_mm_h,
    simulate_ponding_state,
)

LOCAL = timezone(timedelta(hours=7))
QUARTER = timedelta(minutes=15)

# Working evaluation thresholds from docs/architecture/ke_hoach_hieu_chinh_do_ngap_binh_thanh.md
MISS_PRED_THRESHOLD_CM = 5.0
MISS_OBS_THRESHOLD_CM = 20.0
FALSE_ALARM_DRY_THRESHOLD_CM = 5.0


def canonical_segment_key(edge: dict[str, Any]) -> Any:
    """Return a canonical key deduplicating opposite directions of the same road surface."""
    phys = edge.get("physical_segment_id")
    if phys:
        return ("physical", phys)
    coords = tuple((round(float(c[0]), 6), round(float(c[1]), 6)) for c in edge["geometry"]["coordinates"])
    return ("geom", min(coords, tuple(reversed(coords))))


def select_segments(
    graph: list[dict[str, Any]],
    config: dict[str, Any],
    street: str,
    *,
    landmark_lon_lat: list[float] | tuple[float, float] | None = None,
    landmark_radius_m: float | None = None,
    deduplicate_bidirectional: bool = True,
    drainage_capacity_override: float | None = None,
    runoff_ratio_scale: float = 1.0,
) -> tuple[list[dict[str, Any]], int]:
    """Select ground road segments with terrain elevation and effective hydrology parameters.

    Returns ``(segments, directed_edge_count)`` where each segment dict contains
    ``segment_key``, ``edge_ids``, ``road_elevation_m``, ``length_m``, and ``params``.
    """
    project = Transformer.from_crs("EPSG:4326", config["projected_crs"], always_xy=True).transform
    landmark_pt = (
        transform(project, Point(landmark_lon_lat))
        if landmark_lon_lat is not None and landmark_radius_m is not None
        else None
    )

    matched: list[dict[str, Any]] = []
    for edge in graph:
        if (
            edge["name"] == street
            and edge["road_structure_class"] == "ground"
            and edge["road_elevation_m"] is not None
        ):
            if landmark_pt is not None and landmark_radius_m is not None:
                line = transform(project, LineString(edge["geometry"]["coordinates"]))
                if landmark_pt.distance(line) > landmark_radius_m:
                    continue
            matched.append(edge)

    directed_count = len(matched)
    if not matched or config.get("zone_overrides"):
        raise ValueError(f"Check selected ground edges and spatial parameter overrides for {street!r}")

    grouped: dict[Any, list[dict[str, Any]]] = {}
    if deduplicate_bidirectional:
        for edge in matched:
            grouped.setdefault(canonical_segment_key(edge), []).append(edge)
    else:
        for edge in matched:
            grouped[("directed", edge["edge_id"])] = [edge]

    segments: list[dict[str, Any]] = []
    for seg_key, edges in grouped.items():
        # Opposite directions of the same surface share identical terrain & runoff attributes;
        # take deterministic representative (min edge_id) and record all constituent edge_ids.
        rep = min(edges, key=lambda e: e["edge_id"])
        values, _ = effective_parameters(config, rep, None, "provided")
        values.pop("local_tide_transfer_id", None)
        if drainage_capacity_override is not None:
            values["drainage_capacity_mm_h"] = float(drainage_capacity_override)
        if runoff_ratio_scale != 1.0:
            values["runoff_accumulation_ratio"] = float(values["runoff_accumulation_ratio"]) * float(runoff_ratio_scale)
        segments.append(
            {
                "segment_id": rep["edge_id"],
                "edge_ids": sorted(e["edge_id"] for e in edges),
                "directed_count": len(edges),
                "length_m": round(float(rep.get("length_m", 0.0)), 2),
                "road_elevation_m": float(rep["road_elevation_m"]),
                "topographic_runoff_ratio": rep.get("topographic_runoff_ratio"),
                "params": values,
            }
        )
    return segments, directed_count


def interval_error_cm(pred_cm: float, low_cm: float | None, high_cm: float | None) -> float | None:
    """Distance in cm from prediction to observed interval [low, high]."""
    if low_cm is None or high_cm is None:
        return None
    return max(float(low_cm) - float(pred_cm), 0.0, float(pred_cm) - float(high_cm))


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (len(ordered) - 1) * q
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return ordered[lo]
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (idx - lo)


def product_availability_mode(product: dict[str, Any]) -> str:
    """Classify whether a rain series is forecast-available or retrospective reanalysis."""
    model = str(product.get("model", "")).lower()
    if "ifs 00 utc" in model:
        return "single_run_forecast"
    if "best_match" in model:
        return "historical_forecast"
    return "archive_reanalysis"


def _build_hourly_series(product: dict[str, Any]) -> dict[datetime, float | None]:
    zone = timezone(timedelta(seconds=product["utc_offset_seconds"]))
    first = datetime.fromisoformat(product["first_interval_end"]).replace(tzinfo=zone)
    return {first + timedelta(hours=i): mm for i, mm in enumerate(product["hourly_mm"])}


def simulate_product_15min(
    product: dict[str, Any],
    event: dict[str, Any],
    segments: list[dict[str, Any]],
    config: dict[str, Any],
    tide_model: Any,
    *,
    mode: str = "b0",
    rain_bias_config: Any = "USE_CONFIG",
    drainage_model_override: dict[str, Any] | None = None,
    recession_scale: float = 1.0,
    b1_warmup_hours: float | None = 3.0,
    tide_override_fn: Callable[[datetime, float], float] | None = None,
    include_segment_depths: bool = False,
) -> dict[str, Any]:
    """Run a 15-minute simulation over the event evaluation window for B0 or B1.

    If ``b1_warmup_hours`` is ``None``, B1 starts from the earliest available rainfall
    timestamp in ``product`` (testing zero-initialization sensitivity).
    """
    bias_cfg = config["rain_bias_correction"] if rain_bias_config == "USE_CONFIG" else rain_bias_config
    drainage_model = config["drainage_model"] if drainage_model_override is None else drainage_model_override

    hourly = _build_hourly_series(product)
    raw = HistoricalWaterEstimator.from_series(hourly, {})

    def correct(mm: float | None, duration_hours: float = 1.0) -> float:
        if mm is None:
            return 0.0
        val, _ = apply_bias_correction(mm, "open-meteo", bias_cfg, duration_hours=duration_hours)
        return float(val) if val is not None else 0.0

    day = datetime.fromisoformat(event["date"]).replace(tzinfo=LOCAL)

    # Determine full evaluation window covering event depth window and all observations
    obs_list = event.get("observations", [])
    start_h = min([float(event["depth_start"])] + [float(o["time_start_local"]) for o in obs_list])
    end_h = max([float(event["depth_end"])] + [float(o["time_end_local"]) for o in obs_list])
    first_depth = day + timedelta(hours=start_h)
    last_depth = day + timedelta(hours=end_h)
    n_eval = int(round((last_depth - first_depth) / QUARTER)) + 1
    eval_times = [first_depth + QUARTER * i for i in range(n_eval)]

    # Compute event rain summary
    r_start = day + timedelta(hours=event["rain_start"])
    r_end = day + timedelta(hours=event["rain_end"])
    corrected_hourly = HistoricalWaterEstimator.from_series(
        {t: (correct(mm, 1.0) if mm is not None else None) for t, mm in hourly.items()}, {}
    )
    if event["stat"] == "peak":
        r_times = [
            r_start + timedelta(hours=1) + QUARTER * i
            for i in range(int(round((r_end - r_start - timedelta(hours=1)) / QUARTER)) + 1)
        ]
        raw_mm, peak_at = max((raw.rainfall_at(t)[0] or 0.0, t) for t in r_times)
        corrected_mm = correct(raw_mm, 1.0)
    else:
        r_hours = (r_end - r_start).total_seconds() / 3600.0
        raw_mm = float(raw.rainfall_at(r_end, r_hours)[0] or 0.0)
        corrected_mm = float(corrected_hourly.rainfall_at(r_end, r_hours)[0] or 0.0)
        peak_at = None

    def get_tides(timestamps: list[datetime]) -> list[float]:
        predicted = list(tide_model.predict(timestamps))
        if tide_override_fn is None:
            return predicted
        return [float(tide_override_fn(t, val)) for t, val in zip(timestamps, predicted)]

    timeline: list[dict[str, Any]] = []
    if mode == "b0":
        tides = get_tides(eval_times)
        for t, tide_m in zip(eval_times, tides):
            raw_1h = raw.rainfall_at(t, 1.0)[0]
            corr_1h = correct(raw_1h, 1.0)
            seg_depths: list[float] = []
            seg_tides: list[float] = []
            seg_ponds: list[float] = []
            seg_eff_c: list[float] = []
            for seg in segments:
                p = seg["params"]
                res = calculate_h_water(
                    **p,
                    rainfall_mm=corr_1h,
                    tide_level_m=tide_m,
                    duration_hours=1.0,
                    drainage_model=drainage_model,
                )
                seg_depths.append(100.0 * float(res.h_water_m))
                seg_tides.append(100.0 * float(res.tidal_depth_m))
                seg_ponds.append(100.0 * float(res.rain_ponding_m))
                seg_eff_c.append(float(res.drainage_capacity_mm_h))
            step_row = _format_step_row(
                t,
                raw_1h,
                corr_1h,
                tide_m,
                seg_depths,
                seg_tides,
                seg_ponds,
                seg_eff_c,
                segments if include_segment_depths else None,
            )
            timeline.append(step_row)
    elif mode == "b1":
        # Continuous B1 rollout from warmup start (or full available history) through last_depth.
        # Note: if b1_warmup_hours is specified, we also evaluate each eval_time consistently:
        # for standard rolling 3h warmup (matching future_forecast.py), pass b1_warmup_hours=3.0
        # and roll from first_depth - warmup_hours vs rolling window per timestamp.
        # Here we support continuous rollout from earliest valid step (when b1_warmup_hours is None)
        # or fixed rolling warmup window of b1_warmup_hours ending at each eval_time (matching production B1).
        if b1_warmup_hours is None:
            valid_hourly_ends = sorted(t.astimezone(LOCAL) for t, v in hourly.items() if v is not None)
            # First step where 15-min rainfall is defined is earliest_end - 45 min (first_interval_start + 15 min)
            sim_start = valid_hourly_ends[0] - timedelta(minutes=45)
            if sim_start > first_depth:
                sim_start = first_depth
            n_total = int(round((last_depth - sim_start) / QUARTER)) + 1
            all_times = [sim_start + QUARTER * i for i in range(n_total)]
            all_raw_15 = [raw.rainfall_at(t, 0.25)[0] for t in all_times]
            all_corr_15 = [correct(v, 0.25) for v in all_raw_15]
            all_tides = get_tides(all_times)

            # Simulate ponding history once per segment across all_times
            per_seg_hist: list[list[float]] = []
            for seg in segments:
                p = seg["params"]
                hist = simulate_ponding_state(
                    step_rain_mm=all_corr_15,
                    step_tide_m=all_tides,
                    step_hours=0.25,
                    drainage_model=drainage_model,
                    recession_scale=recession_scale,
                    **p,
                )
                per_seg_hist.append(hist)

            eval_set = set(eval_times)
            for idx, t in enumerate(all_times):
                if t not in eval_set:
                    continue
                tide_m = all_tides[idx]
                raw_1h = raw.rainfall_at(t, 1.0)[0]
                corr_15 = all_corr_15[idx]
                seg_depths, seg_tides, seg_ponds, seg_eff_c = [], [], [], []
                for s_idx, seg in enumerate(segments):
                    p = seg["params"]
                    tidal_m = (
                        max(0.0, tide_m + p["tide_to_road_offset_m"] - p["road_elevation_m"])
                        if p["basin_connected"]
                        else 0.0
                    )
                    pond_m = per_seg_hist[s_idx][idx]
                    eff_c = effective_drainage_capacity_mm_h(
                        base_drainage_mm_h=p["drainage_capacity_mm_h"],
                        tide_level_m=tide_m,
                        rainfall_mm=corr_15,
                        duration_hours=0.25,
                        basin_connected=p["basin_connected"],
                        drainage_model=drainage_model,
                        road_elevation_m=p["road_elevation_m"],
                        tide_to_road_offset_m=p["tide_to_road_offset_m"],
                    )
                    seg_depths.append(100.0 * (tidal_m + pond_m))
                    seg_tides.append(100.0 * tidal_m)
                    seg_ponds.append(100.0 * pond_m)
                    seg_eff_c.append(float(eff_c))
                timeline.append(
                    _format_step_row(
                        t,
                        raw_1h,
                        corr_15 * 4.0,  # mm/h equivalent rate for logging
                        tide_m,
                        seg_depths,
                        seg_tides,
                        seg_ponds,
                        seg_eff_c,
                        segments if include_segment_depths else None,
                    )
                )
        else:
            n_warm = max(1, int(round(float(b1_warmup_hours) / 0.25)))
            for t in eval_times:
                steps = [t - QUARTER * i for i in reversed(range(n_warm))]
                steps_raw = [raw.rainfall_at(st, 0.25)[0] for st in steps]
                steps_corr = [correct(v, 0.25) for v in steps_raw]
                steps_tide = get_tides(steps)
                tide_m = steps_tide[-1]
                raw_1h = raw.rainfall_at(t, 1.0)[0]
                corr_15 = steps_corr[-1]
                seg_depths, seg_tides, seg_ponds, seg_eff_c = [], [], [], []
                for seg in segments:
                    p = seg["params"]
                    state = simulate_ponding_state(
                        step_rain_mm=steps_corr,
                        step_tide_m=steps_tide,
                        step_hours=0.25,
                        drainage_model=drainage_model,
                        recession_scale=recession_scale,
                        **p,
                    )
                    tidal_m = (
                        max(0.0, tide_m + p["tide_to_road_offset_m"] - p["road_elevation_m"])
                        if p["basin_connected"]
                        else 0.0
                    )
                    pond_m = state[-1]
                    eff_c = effective_drainage_capacity_mm_h(
                        base_drainage_mm_h=p["drainage_capacity_mm_h"],
                        tide_level_m=tide_m,
                        rainfall_mm=corr_15,
                        duration_hours=0.25,
                        basin_connected=p["basin_connected"],
                        drainage_model=drainage_model,
                        road_elevation_m=p["road_elevation_m"],
                        tide_to_road_offset_m=p["tide_to_road_offset_m"],
                    )
                    seg_depths.append(100.0 * (tidal_m + pond_m))
                    seg_tides.append(100.0 * tidal_m)
                    seg_ponds.append(100.0 * pond_m)
                    seg_eff_c.append(float(eff_c))
                timeline.append(
                    _format_step_row(
                        t,
                        raw_1h,
                        corr_15 * 4.0,
                        tide_m,
                        seg_depths,
                        seg_tides,
                        seg_ponds,
                        seg_eff_c,
                        segments if include_segment_depths else None,
                    )
                )
    else:
        raise ValueError(f"Unsupported mode: {mode}")

    return {
        "product": product["id"],
        "event_id": event["event_id"],
        "date": event["date"],
        "street": event["street"],
        "availability_mode": product_availability_mode(product),
        "mode": mode,
        "physical_segments": len(segments),
        "raw_mm": round(raw_mm, 3),
        "corrected_mm": round(corrected_mm, 3),
        "gauge_mm": event["gauge_mm"],
        "rain_peak_hour": peak_at.hour if peak_at else None,
        "timeline_15min": timeline,
    }


def _format_step_row(
    t: datetime,
    raw_1h: float | None,
    rain_rate_mm_h: float,
    tide_m: float,
    seg_depths: list[float],
    seg_tides: list[float],
    seg_ponds: list[float],
    seg_eff_c: list[float],
    segments: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    local_t = t.astimezone(LOCAL)
    hour_float = local_t.hour + local_t.minute / 60.0
    row: dict[str, Any] = {
        "time_local": local_t.isoformat(),
        "hour_local": round(hour_float, 4),
        "raw_rain_1h_mm": round(float(raw_1h), 3) if raw_1h is not None else None,
        "corrected_rain_mm_h": round(float(rain_rate_mm_h), 2),
        "tide_m": round(float(tide_m), 3),
        "eff_drainage_min_mm_h": round(min(seg_eff_c), 2),
        "eff_drainage_median_mm_h": round(statistics.median(seg_eff_c), 2),
        "eff_drainage_max_mm_h": round(max(seg_eff_c), 2),
        "depth_min_cm": round(min(seg_depths), 2),
        "depth_median_cm": round(statistics.median(seg_depths), 2),
        "depth_p75_cm": round(_percentile(seg_depths, 0.75), 2),
        "depth_p90_cm": round(_percentile(seg_depths, 0.90), 2),
        "depth_max_cm": round(max(seg_depths), 2),
        "tidal_max_cm": round(max(seg_tides), 2),
        "ponding_max_cm": round(max(seg_ponds), 2),
        "segments_over_5cm": sum(d >= 5.0 for d in seg_depths),
        "segments_over_20cm": sum(d >= 20.0 for d in seg_depths),
    }
    if segments is not None:
        row["segment_depths_cm"] = {
            seg["segment_id"]: round(d, 2) for seg, d in zip(segments, seg_depths)
        }
    return row


def score_observation(obs: dict[str, Any], sim: dict[str, Any]) -> dict[str, Any]:
    """Score one pre-registered observation against a 15-minute simulation timeline."""
    t_lo = float(obs["time_start_local"])
    t_hi = float(obs["time_end_local"])
    steps = [
        step
        for step in sim["timeline_15min"]
        if t_lo - 1e-6 <= float(step["hour_local"]) <= t_hi + 1e-6
    ]
    if not steps:
        raise ValueError(f"No 15-min steps matched observation {obs['observation_id']} [{t_lo}, {t_hi}]")

    # Summary statistics over the matched time window
    peak_median_step = max(steps, key=lambda s: s["depth_median_cm"])
    peak_p90_step = max(steps, key=lambda s: s["depth_p90_cm"])
    peak_max_step = max(steps, key=lambda s: s["depth_max_cm"])

    pred_median_cm = float(peak_median_step["depth_median_cm"])
    pred_p75_cm = max(float(s["depth_p75_cm"]) for s in steps)
    pred_p90_cm = float(peak_p90_step["depth_p90_cm"])
    pred_max_cm = float(peak_max_step["depth_max_cm"])
    pred_min_cm = min(float(s["depth_min_cm"]) for s in steps)

    kind = obs["observation_kind"]
    low_cm = obs.get("depth_min_cm")
    high_cm = obs.get("depth_max_cm")

    # For dry confirmations, use both median and max (a flooded section on a confirmed-dry road is a false alarm).
    # For press intervals on a landmark segment or street, report both median and max errors, plus street range.
    err_median_cm = interval_error_cm(pred_median_cm, low_cm, high_cm)
    err_p90_cm = interval_error_cm(pred_p90_cm, low_cm, high_cm)
    err_max_cm = interval_error_cm(pred_max_cm, low_cm, high_cm)

    # Working miss / false-alarm definitions from Section 4.3:
    # - Miss: pred < 5 cm where observed >= 20 cm (evaluated for both median and max)
    # - False alarm: pred >= 5 cm where confirmed dry (0 cm)
    is_miss_max = bool(
        low_cm is not None and float(low_cm) >= MISS_OBS_THRESHOLD_CM and pred_max_cm < MISS_PRED_THRESHOLD_CM
    )
    is_miss_median = bool(
        low_cm is not None and float(low_cm) >= MISS_OBS_THRESHOLD_CM and pred_median_cm < MISS_PRED_THRESHOLD_CM
    )
    is_false_alarm_max = bool(
        kind == "dry_confirmation" and pred_max_cm >= FALSE_ALARM_DRY_THRESHOLD_CM
    )
    is_false_alarm_median = bool(
        kind == "dry_confirmation" and pred_median_cm >= FALSE_ALARM_DRY_THRESHOLD_CM
    )
    flood_detected_max = bool(pred_max_cm >= MISS_PRED_THRESHOLD_CM)
    flood_detected_median = bool(pred_median_cm >= MISS_PRED_THRESHOLD_CM)

    return {
        "observation_id": obs["observation_id"],
        "event_id": obs["event_id"],
        "product": sim["product"],
        "availability_mode": sim["availability_mode"],
        "street": obs["street"],
        "spatial_precision": obs["spatial_precision"],
        "observation_kind": kind,
        "evidence_tier": obs["evidence_tier"],
        "infrastructure_era": obs["infrastructure_era"],
        "time_window_local": [t_lo, t_hi],
        "obs_depth_cm": [low_cm, high_cm],
        "pred_range_cm": {
            "min": round(pred_min_cm, 2),
            "median": round(pred_median_cm, 2),
            "p75": round(pred_p75_cm, 2),
            "p90": round(pred_p90_cm, 2),
            "max": round(pred_max_cm, 2),
        },
        "peak_hour_local_max": peak_max_step["hour_local"],
        "peak_hour_local_median": peak_median_step["hour_local"],
        "error_median_cm": round(err_median_cm, 2) if err_median_cm is not None else None,
        "error_p90_cm": round(err_p90_cm, 2) if err_p90_cm is not None else None,
        "error_max_cm": round(err_max_cm, 2) if err_max_cm is not None else None,
        "flood_detected_max": flood_detected_max,
        "flood_detected_median": flood_detected_median,
        "miss_lt5_at_ge20_max": is_miss_max,
        "miss_lt5_at_ge20_median": is_miss_median,
        "false_alarm_ge5_at_dry_max": is_false_alarm_max,
        "false_alarm_ge5_at_dry_median": is_false_alarm_median,
    }


def aggregate_scores_by_event(scored_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate scores event-first so streets with many edges/products do not dominate."""
    by_tier_event: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in scored_rows:
        tier = row["evidence_tier"]
        by_tier_event.setdefault(tier, {}).setdefault(row["event_id"], []).append(row)

    tier_summary: dict[str, Any] = {}
    for tier, events_map in by_tier_event.items():
        ev_err_med, ev_err_p90, ev_err_max = [], [], []
        ev_det_max, ev_det_med = [], []
        misses_max = misses_med = fp_max = fp_med = 0
        for ev_id, rows in events_map.items():
            med_errs = [r["error_median_cm"] for r in rows if r["error_median_cm"] is not None]
            p90_errs = [r["error_p90_cm"] for r in rows if r["error_p90_cm"] is not None]
            max_errs = [r["error_max_cm"] for r in rows if r["error_max_cm"] is not None]
            if med_errs:
                ev_err_med.append(sum(med_errs) / len(med_errs))
            if p90_errs:
                ev_err_p90.append(sum(p90_errs) / len(p90_errs))
            if max_errs:
                ev_err_max.append(sum(max_errs) / len(max_errs))
            ev_det_max.append(sum(1.0 for r in rows if r["flood_detected_max"]) / len(rows))
            ev_det_med.append(sum(1.0 for r in rows if r["flood_detected_median"]) / len(rows))
            misses_max += sum(1 for r in rows if r["miss_lt5_at_ge20_max"])
            misses_med += sum(1 for r in rows if r["miss_lt5_at_ge20_median"])
            fp_max += sum(1 for r in rows if r["false_alarm_ge5_at_dry_max"])
            fp_med += sum(1 for r in rows if r["false_alarm_ge5_at_dry_median"])
        tier_summary[tier] = {
            "event_count": len(events_map),
            "observation_product_rows": sum(len(v) for v in events_map.values()),
            "event_mean_error_median_cm": round(sum(ev_err_med) / len(ev_err_med), 2) if ev_err_med else None,
            "event_mean_error_p90_cm": round(sum(ev_err_p90) / len(ev_err_p90), 2) if ev_err_p90 else None,
            "event_mean_error_max_cm": round(sum(ev_err_max) / len(ev_err_max), 2) if ev_err_max else None,
            "event_detection_rate_max": round(sum(ev_det_max) / len(ev_det_max), 3) if ev_det_max else None,
            "event_detection_rate_median": round(sum(ev_det_med) / len(ev_det_med), 3) if ev_det_med else None,
            "misses_lt5_at_ge20_max": misses_max,
            "misses_lt5_at_ge20_median": misses_med,
            "false_alarms_ge5_at_dry_max": fp_max,
            "false_alarms_ge5_at_dry_median": fp_med,
        }

    # Combined numeric depth error across all observations with numeric [L, U] (event-averaged)
    numeric_by_event: dict[str, list[dict[str, Any]]] = {}
    for row in scored_rows:
        if row["error_median_cm"] is not None:
            numeric_by_event.setdefault(row["event_id"], []).append(row)
    ev_num_med = [
        sum(r["error_median_cm"] for r in rows) / len(rows)
        for rows in numeric_by_event.values()
    ]
    ev_num_p90 = [
        sum(r["error_p90_cm"] for r in rows) / len(rows)
        for rows in numeric_by_event.values()
    ]
    ev_num_max = [
        sum(r["error_max_cm"] for r in rows) / len(rows)
        for rows in numeric_by_event.values()
    ]

    # Flood detection across all flood_confirmed events
    flood_by_event: dict[str, list[dict[str, Any]]] = {}
    for row in scored_rows:
        if row["observation_kind"] != "dry_confirmation":
            flood_by_event.setdefault(row["event_id"], []).append(row)
    flood_det_max = [
        sum(1.0 for r in rows if r["flood_detected_max"]) / len(rows)
        for rows in flood_by_event.values()
    ]

    return {
        "overall_numeric_events": len(numeric_by_event),
        "overall_event_mean_error_median_cm": round(sum(ev_num_med) / len(ev_num_med), 2) if ev_num_med else None,
        "overall_event_mean_error_p90_cm": round(sum(ev_num_p90) / len(ev_num_p90), 2) if ev_num_p90 else None,
        "overall_event_mean_error_max_cm": round(sum(ev_num_max) / len(ev_num_max), 2) if ev_num_max else None,
        "overall_flood_event_detection_rate_max": round(sum(flood_det_max) / len(flood_det_max), 3) if flood_det_max else None,
        "total_misses_lt5_at_ge20_max": sum(1 for r in scored_rows if r["miss_lt5_at_ge20_max"]),
        "total_misses_lt5_at_ge20_median": sum(1 for r in scored_rows if r["miss_lt5_at_ge20_median"]),
        "total_false_alarms_ge5_at_dry_max": sum(1 for r in scored_rows if r["false_alarm_ge5_at_dry_max"]),
        "total_false_alarms_ge5_at_dry_median": sum(1 for r in scored_rows if r["false_alarm_ge5_at_dry_median"]),
        "by_evidence_tier": tier_summary,
    }


def evaluate_all(
    data: dict[str, Any],
    *,
    config: dict[str, Any] | None = None,
    graph: list[dict[str, Any]] | None = None,
    tide_model: Any = None,
    mode: str = "b0",
    rain_bias_config: Any = "USE_CONFIG",
    drainage_capacity_override: float | None = None,
    drainage_model_override: dict[str, Any] | None = None,
    runoff_ratio_scale: float = 1.0,
    recession_scale: float = 1.0,
    b1_warmup_hours: float | None = 3.0,
    tide_override_fn: Callable[[dict[str, Any], datetime, float], float] | None = None,
    include_segment_depths: bool = False,
) -> dict[str, Any]:
    """Run 15-minute simulation and observation scoring across all storm products."""
    cfg = copy.deepcopy(config) if config is not None else json.loads(
        (ROOT / "configs/areas/binh_thanh_m2.json").read_text("utf-8")
    )
    tm = tide_model if tide_model is not None else load_model(ROOT / cfg["default_tide_model"])
    edges = graph if graph is not None else M2RoadProvider().load_edges(cfg["area_id"])["edges"]
    events = {event["date"]: event for event in data["events"]}

    seg_cache: dict[str, tuple[list[dict[str, Any]], int]] = {}
    simulations: list[dict[str, Any]] = []
    scored_observations: list[dict[str, Any]] = []

    for product in data["rain"]:
        event = events[product["date"]]
        ev_id = event["event_id"]
        if ev_id not in seg_cache:
            seg_cache[ev_id] = select_segments(
                edges,
                cfg,
                event["street"],
                landmark_lon_lat=event.get("nearby_osm_node_lon_lat"),
                landmark_radius_m=event.get("landmark_radius_m"),
                deduplicate_bidirectional=True,
                drainage_capacity_override=drainage_capacity_override,
                runoff_ratio_scale=runoff_ratio_scale,
            )
        segments, directed_count = seg_cache[ev_id]
        override_for_event = (
            (lambda dt, val, ev=event: tide_override_fn(ev, dt, val))
            if tide_override_fn is not None
            else None
        )
        sim = simulate_product_15min(
            product,
            event,
            segments,
            cfg,
            tm,
            mode=mode,
            rain_bias_config=rain_bias_config,
            drainage_model_override=drainage_model_override,
            recession_scale=recession_scale,
            b1_warmup_hours=b1_warmup_hours,
            tide_override_fn=override_for_event,
            include_segment_depths=include_segment_depths,
        )
        sim["directed_edges"] = directed_count
        simulations.append(sim)
        for obs in event.get("observations", []):
            scored_observations.append(score_observation(obs, sim))

    return {
        "mode": mode,
        "b1_warmup_hours": b1_warmup_hours if mode == "b1" else None,
        "recession_scale": recession_scale if mode == "b1" else None,
        "runoff_ratio_scale": runoff_ratio_scale,
        "drainage_capacity_override": drainage_capacity_override,
        "summary": aggregate_scores_by_event(scored_observations),
        "observations": scored_observations,
        "simulations": simulations,
    }


def replay(data, config=None):
    """Original B0 replay summary retained for exact backward compatibility."""
    if config is None:
        config = json.loads((ROOT / "configs/areas/binh_thanh_m2.json").read_text("utf-8"))
        config["rain_bias_correction"]["burst_factor"] = 4.0
    tide = load_model(ROOT / config["default_tide_model"])
    graph = M2RoadProvider().load_edges(config["area_id"])["edges"]
    events = {event["date"]: event for event in data["events"]}

    def correct(mm):
        return apply_bias_correction(mm, "open-meteo", config["rain_bias_correction"])[0]

    project = Transformer.from_crs("EPSG:4326", config["projected_crs"], always_xy=True).transform
    results = []
    for product in data["rain"]:
        event = events[product["date"]]
        day = datetime.fromisoformat(event["date"]).replace(tzinfo=LOCAL)
        zone = timezone(timedelta(seconds=product["utc_offset_seconds"]))
        first = datetime.fromisoformat(product["first_interval_end"]).replace(tzinfo=zone)
        hourly = {first + timedelta(hours=i): mm for i, mm in enumerate(product["hourly_mm"])}
        raw = HistoricalWaterEstimator.from_series(hourly, {})
        corrected = HistoricalWaterEstimator.from_series({t: correct(mm) for t, mm in hourly.items()}, {})
        start = day + timedelta(hours=event["rain_start"])
        end = day + timedelta(hours=event["rain_end"])
        if event["stat"] == "peak":
            times = [start + timedelta(hours=1) + QUARTER * i
                     for i in range(int((end - start - timedelta(hours=1)) / QUARTER) + 1)]
            raw_mm, peak_at = max((raw.rainfall_at(t)[0], t) for t in times)
            corrected_mm = correct(raw_mm)
        else:
            hours = (end - start).total_seconds() / 3600
            raw_mm = raw.rainfall_at(end, hours)[0]
            corrected_mm = corrected.rainfall_at(end, hours)[0]
            peak_at = None

        # Exact street name on the motorbike graph. Report directed edges with terrain estimates.
        params = []
        for edge in graph:
            if (edge["name"] == event["street"] and edge["road_structure_class"] == "ground"
                    and edge["road_elevation_m"] is not None):
                if "nearby_osm_node_lon_lat" in event:
                    landmark = transform(project, Point(event["nearby_osm_node_lon_lat"]))
                    line = transform(project, LineString(edge["geometry"]["coordinates"]))
                    if landmark.distance(line) > event["landmark_radius_m"]:
                        continue
                values, _ = effective_parameters(config, edge, None, "provided")
                values.pop("local_tide_transfer_id")
                params.append(values)
        if not params or config.get("zone_overrides"):
            raise ValueError("Check selected ground edges and spatial parameter overrides")

        first_depth = day + timedelta(hours=event["depth_start"])
        last_depth = day + timedelta(hours=event["depth_end"])
        times = [first_depth + QUARTER * i for i in range(int((last_depth-first_depth)/QUARTER) + 1)]
        # Retrospective tide reconstruction. This model was packaged in November 2026.
        tides = tide.predict(times)
        peaks = [0.0] * len(params)
        snapshots = []
        for t, tide_m in zip(times, tides):
            rain_mm = correct(raw.rainfall_at(t)[0])
            depths = [100 * calculate_h_water(**p, rainfall_mm=rain_mm, tide_level_m=tide_m,
                      drainage_model=config["drainage_model"]).h_water_m for p in params]
            peaks = [max(previous, current) for previous, current in zip(peaks, depths)]
            if t.minute == 0:
                snapshots.append([t.hour, round(rain_mm, 2), round(tide_m, 3), round(max(depths), 2)])
        row = dict(product=product["id"], raw_mm=round(raw_mm, 3), corrected_mm=round(corrected_mm, 3),
                   gauge_mm=event["gauge_mm"], rain_peak_hour=peak_at.hour if peak_at else None,
                   street=event["street"], directed_edges=len(params),
                   median_edge_peak_cm=round(statistics.median(peaks), 2),
                   max_edge_peak_cm=round(max(peaks), 2),
                   edges_over_5cm=sum(v > 5 for v in peaks), hourly_time_rain_tide_maxcm=snapshots)
        if event["date"] == "2026-09-30":
            at = day + timedelta(hours=19)
            rain_mm = correct(raw.rainfall_at(at)[0])
            measured_tide_depths = [100 * calculate_h_water(**p, rainfall_mm=rain_mm, tide_level_m=1.56,
                                    drainage_model=config["drainage_model"]).h_water_m for p in params]
            row["observed_peak_tide_sensitivity_19h"] = dict(max_depth_cm=round(max(measured_tide_depths), 2),
                                                        edges_over_5cm=sum(v > 5 for v in measured_tide_depths))
        if event["date"] == "2026-09-10":
            # Sensitivity at the default B1 warm-up and step size, using the same rain/tide.
            b1_rows = []
            for t in times:
                if t.minute:
                    continue
                steps = [t - QUARTER * i for i in reversed(range(12))]
                steps_mm = [apply_bias_correction(raw.rainfall_at(step, 0.25)[0], "open-meteo",
                            config["rain_bias_correction"], duration_hours=0.25)[0] for step in steps]
                steps_tide = tide.predict(steps)
                depths = []
                for p in params:
                    state = simulate_ponding_state(**p, step_rain_mm=steps_mm, step_tide_m=steps_tide,
                                                   step_hours=0.25, drainage_model=config["drainage_model"])
                    tidal = max(0.0, steps_tide[-1] + p["tide_to_road_offset_m"] - p["road_elevation_m"]) if p["basin_connected"] else 0.0
                    depths.append(100 * (tidal + state[-1]))
                b1_rows.append([t.hour, round(statistics.median(depths), 2), round(max(depths), 2)])
            row["b1_hour_median_max_cm"] = b1_rows
        results.append(row)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Replay and evaluate Binh Thanh historical storms.")
    parser.add_argument(
        "--fixture",
        default=str(ROOT / "tests/evaluation_results/binh_thanh_storm_inputs.json"),
        help="Path to storm inputs fixture JSON.",
    )
    parser.add_argument("--evaluate", action="store_true", help="Run 15-min deduplicated observation evaluation.")
    parser.add_argument("--mode", choices=("b0", "b1"), default="b0")
    parser.add_argument("--recession-scale", type=float, default=1.0)
    parser.add_argument("--warmup-hours", type=float, default=3.0, help="B1 warmup hours (<=0 uses full history).")
    parser.add_argument("--export-15min", help="Optional path to save full 15-min per-segment JSON.")
    parser.add_argument("--rain-profile", choices=("v3", "v4"),
                        help="Rain bias profile (default: v3 for B0 and v4 for B1).")
    args = parser.parse_args()
    config = json.loads((ROOT / "configs/areas/binh_thanh_m2.json").read_text("utf-8"))
    profile = args.rain_profile or ("v3" if args.mode == "b0" else "v4")
    config["rain_bias_correction"]["burst_factor"] = {"v3": 4.0, "v4": 3.0}[profile]

    data = json.loads(Path(args.fixture).read_text("utf-8"))
    if args.mode == "b0" and not args.evaluate and not args.export_15min:
        print(json.dumps(replay(data, config), ensure_ascii=False, indent=2))
        return 0

    warmup = None if args.warmup_hours <= 0 else args.warmup_hours
    report = evaluate_all(
        data,
        mode=args.mode,
        config=config,
        recession_scale=args.recession_scale,
        b1_warmup_hours=warmup,
        include_segment_depths=bool(args.export_15min),
    )
    if args.export_15min:
        out_path = Path(args.export_15min)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    compact = {k: v for k, v in report.items() if k != "simulations"}
    print(json.dumps(compact, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
