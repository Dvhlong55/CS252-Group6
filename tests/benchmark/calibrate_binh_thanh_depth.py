"""Run Section 2-4 ablations and LOEO calibration for Binh Thanh flood depth.

Usage:
  python -X utf8 tests/benchmark/calibrate_binh_thanh_depth.py
"""
from __future__ import annotations

import copy
import csv
import json
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests/benchmark"))

import replay_binh_thanh_storms as rbs
from flood_predictor.harmonic_tide import load_model
from flood_predictor.rain_bias import apply_bias_correction
from flood_predictor.road_provider import M2RoadProvider
from flood_predictor.water_depth import HistoricalWaterEstimator, calculate_h_water, simulate_ponding_state

LOCAL = timezone(timedelta(hours=7))


def evaluate_rain_bias_against_gauges(data: dict[str, Any], bias_cfg: Any) -> dict[str, Any]:
    """Compare modeled vs gauge rainfall on the 5 events that have gauge measurements."""
    events = {e["date"]: e for e in data["events"]}
    rows = []
    for prod in data["rain"]:
        ev = events[prod["date"]]
        if ev["gauge_mm"] is None:
            continue
        hourly = rbs._build_hourly_series(prod)
        raw = HistoricalWaterEstimator.from_series(hourly, {})

        def corr(mm):
            if mm is None:
                return None
            return apply_bias_correction(mm, "open-meteo", bias_cfg, duration_hours=1.0)[0]

        corrected = HistoricalWaterEstimator.from_series({t: corr(v) for t, v in hourly.items()}, {})
        day = datetime.fromisoformat(ev["date"]).replace(tzinfo=LOCAL)
        r_start = day + timedelta(hours=ev["rain_start"])
        r_end = day + timedelta(hours=ev["rain_end"])
        if ev["stat"] == "peak":
            r_times = [
                r_start + timedelta(hours=1) + timedelta(minutes=15) * i
                for i in range(int(round((r_end - r_start - timedelta(hours=1)) / timedelta(minutes=15))) + 1)
            ]
            raw_mm = max((raw.rainfall_at(t)[0] or 0.0) for t in r_times)
            corr_mm = float(corr(raw_mm) or 0.0)
        else:
            hours = (r_end - r_start).total_seconds() / 3600.0
            raw_mm = float(raw.rainfall_at(r_end, hours)[0] or 0.0)
            corr_mm = float(corrected.rainfall_at(r_end, hours)[0] or 0.0)
        gauge = float(ev["gauge_mm"])
        rows.append(
            {
                "product": prod["id"],
                "event_id": ev["event_id"],
                "stat": ev["stat"],
                "gauge_mm": gauge,
                "raw_mm": round(raw_mm, 2),
                "corrected_mm": round(corr_mm, 2),
                "abs_err_mm": round(abs(corr_mm - gauge), 2),
                "ratio": round(corr_mm / gauge, 3) if gauge > 0 else None,
            }
        )
    # Event-averaged MAE
    by_ev: dict[str, list[float]] = {}
    for r in rows:
        by_ev.setdefault(r["event_id"], []).append(r["abs_err_mm"])
    ev_mae = sum(sum(v) / len(v) for v in by_ev.values()) / len(by_ev)
    max_over = max(r["corrected_mm"] - r["gauge_mm"] for r in rows)
    return {
        "event_mae_mm": round(ev_mae, 2),
        "max_overestimate_mm": round(max_over, 2),
        "products": rows,
    }


def _b0_v3_bias(config: dict[str, Any]) -> dict[str, Any]:
    """Return the pre-calibration B0 v3 rain bias config (burst_factor=4.0, max 8x)."""
    bias = copy.deepcopy(config["rain_bias_correction"])
    bias["burst_factor"] = 4.0
    return bias


def run_rain_ablations(data: dict[str, Any], config: dict[str, Any], graph: list[dict[str, Any]], tide_model: Any) -> list[dict[str, Any]]:
    """Section 2 — Rain input ablation keeping B0, tide, elevation, and drainage fixed."""
    base_bias = _b0_v3_bias(config)
    variants: list[tuple[str, Any]] = [
        ("raw_no_bias_1x", {"enabled": False}),
        ("linear_2x", {"enabled": True, "method": "linear", "factors": {"open-meteo": 2.0}}),
        ("linear_3x", {"enabled": True, "method": "linear", "factors": {"open-meteo": 3.0}}),
        ("linear_4x", {"enabled": True, "method": "linear", "factors": {"open-meteo": 4.0}}),
        ("smooth_burst_2x_max4x", {**base_bias, "burst_factor": 2.0}),
        ("smooth_burst_2.5x_max5x", {**base_bias, "burst_factor": 2.5}),
        ("smooth_burst_3x_max6x", {**base_bias, "burst_factor": 3.0}),
        ("v3_smooth_burst_4x_max8x", base_bias),
    ]
    out = []
    for label, bcfg in variants:
        res_b0 = rbs.evaluate_all(data, config=config, graph=graph, tide_model=tide_model, mode="b0", rain_bias_config=bcfg)
        res_b1 = rbs.evaluate_all(data, config=config, graph=graph, tide_model=tide_model, mode="b1", rain_bias_config=bcfg)
        gauge_eval = evaluate_rain_bias_against_gauges(data, bcfg)
        out.append(
            {
                "variant": label,
                "gauge_event_mae_mm": gauge_eval["event_mae_mm"],
                "gauge_max_overestimate_mm": gauge_eval["max_overestimate_mm"],
                "rain_2018_11_25_mm": next(r["corrected_mm"] for r in gauge_eval["products"] if r["product"] == "2018-11-25_ecmwf_ifs"),
                "rain_2026_09_10_ifs_mm": next(r["corrected_mm"] for r in gauge_eval["products"] if r["product"] == "2026-09-10_IFS 00 UTC"),
                "b0_summary": res_b0["summary"],
                "b1_summary": res_b1["summary"],
            }
        )
    return out


def run_station_rain_diagnostic(config: dict[str, Any], graph: list[dict[str, Any]], tide_model: Any) -> dict[str, Any]:
    """Check station-rain response on 2024-10-08 Thanh Da (116 mm/1h) and 2020-05-20 The Manor recession."""
    # 1. 2024-10-08 Thanh Da 116 mm in 1h (15:00-16:00 local) on Nguyen Gia Tri
    ngt_segs, _ = rbs.select_segments(graph, config, "Nguyễn Gia Trí", deduplicate_bidirectional=True)
    day_24 = datetime(2024, 10, 8, tzinfo=LOCAL)
    t_peak = day_24 + timedelta(hours=16)
    tide_16 = tide_model.predict([t_peak])[0]
    depths_b0_gauge = [
        100.0
        * calculate_h_water(
            **seg["params"],
            rainfall_mm=116.0,
            tide_level_m=tide_16,
            duration_hours=1.0,
            drainage_model=config["drainage_model"],
        ).h_water_m
        for seg in ngt_segs
    ]
    # 2. 2020-05-20 The Manor (1h storm 11:00-12:00 local, dry by 14:00 local)
    # Test what a synthetic 1h total (60, 80, 100 mm) produces at 12:00 and at 14:00 across recession_scale
    manor_segs, _ = rbs.select_segments(
        graph,
        config,
        "Nguyễn Hữu Cảnh",
        landmark_lon_lat=[106.7184473, 10.793332],
        landmark_radius_m=180,
        deduplicate_bidirectional=True,
    )
    day_20 = datetime(2020, 5, 20, tzinfo=LOCAL)
    # 15-min steps from 11:15 to 14:15 (13 steps): rain during 11:00-12:00 (steps 0..3), dry 12:00-14:15
    steps_t = [day_20 + timedelta(hours=11, minutes=15 * (i + 1)) for i in range(13)]
    steps_tide = list(tide_model.predict(steps_t))
    manor_recession_tests = []
    for storm_mm in (60.0, 80.0, 100.0):
        step_rain = [storm_mm / 4.0 if i < 4 else 0.0 for i in range(13)]
        for rec in (0.25, 0.5, 0.75, 1.0):
            at_12, at_13, at_14 = [], [], []
            for seg in manor_segs:
                p = seg["params"]
                hist = simulate_ponding_state(
                    step_rain_mm=step_rain,
                    step_tide_m=steps_tide,
                    step_hours=0.25,
                    drainage_model=config["drainage_model"],
                    recession_scale=rec,
                    **p,
                )
                # idx 3 = 12:00, idx 7 = 13:00, idx 11 = 14:00
                for idx, bucket in ((3, at_12), (7, at_13), (11, at_14)):
                    tidal = max(0.0, steps_tide[idx] + p["tide_to_road_offset_m"] - p["road_elevation_m"])
                    bucket.append(100.0 * (tidal + hist[idx]))
            manor_recession_tests.append(
                {
                    "storm_1h_mm": storm_mm,
                    "recession_scale": rec,
                    "depth_12h_median_max_cm": [round(statistics.median(at_12), 2), round(max(at_12), 2)],
                    "depth_13h_median_max_cm": [round(statistics.median(at_13), 2), round(max(at_13), 2)],
                    "depth_14h_median_max_cm": [round(statistics.median(at_14), 2), round(max(at_14), 2)],
                    "hits_20_30_midday_median": 20.0 <= statistics.median(at_12) <= 30.0,
                    "dry_at_14h_lt5_max": max(at_14) < 5.0,
                }
            )
    return {
        "thanh_da_20241008_gauge_116mm_1h_ngt_b0": {
            "physical_segments": len(ngt_segs),
            "tide_16h_m": round(float(tide_16), 3),
            "median_cm": round(statistics.median(depths_b0_gauge), 2),
            "p90_cm": round(rbs._percentile(depths_b0_gauge, 0.9), 2),
            "max_cm": round(max(depths_b0_gauge), 2),
        },
        "the_manor_20200520_synthetic_1h_storm_recession": manor_recession_tests,
    }


def run_tide_ablations(data: dict[str, Any], config: dict[str, Any], graph: list[dict[str, Any]], tide_model: Any) -> dict[str, Any]:
    """Section 2 — Tide ablation: Binh Quoi 2026-09-30 sensitivity + forecast-honest residual anchoring."""
    # 1. Binh Quoi 2026-09-30 harmonic vs observed peak (1.56 m) vs residual anchor at earlier reading
    bq_segs, _ = rbs.select_segments(graph, config, "Bình Quới", deduplicate_bidirectional=True)
    day_30 = datetime(2026, 9, 30, tzinfo=LOCAL)
    t_19 = day_30 + timedelta(hours=19)
    t_1830_1930 = [day_30 + timedelta(hours=18, minutes=30) + timedelta(minutes=15) * i for i in range(5)]
    harm_19 = float(tide_model.predict([t_19])[0])
    harm_window = [round(float(v), 3) for v in tide_model.predict(t_1830_1930)]
    residual_at_19 = 1.56 - harm_19

    # Retrospective harmonic reconstruction. Only use anchors published by the
    # one-hour forecast cutoff, and compare each anchored result on paired targets.
    csv_results = {}
    fixture = ROOT / "tests/fixtures/binh_thanh_phu_an_extrema.csv"
    with fixture.open(encoding="utf-8", newline="") as f:
        records = sorted(
            (datetime.fromisoformat(row["time_utc"]), float(row["water_level_m"]),
             row["event_type"], datetime.fromisoformat(row["issued_at"]))
            for row in csv.DictReader(f)
        )
    calibration_end = datetime.fromisoformat(tide_model.metadata["station_transfer"]["calibration_end"])
    for year, label in ((2022, "phu_an_2022_holdout"), (2026, "phu_an_2026_oct_nov")):
        obs = [row for row in records if row[0].year == year]
        targets = [row for row in obs if row[0] > calibration_end]
        base = dict(zip((r[0] for r in obs), tide_model.predict([r[0] for r in obs])))
        decay_rows = {}
        for decay_h in (6.0, 12.0, 18.0, 24.0):
            comparisons = {"all": [], "high": [], "same_phase_high": []}
            for t, value, phase, _ in targets:
                cutoff = t - timedelta(hours=1)
                prior = [r for r in obs if r[0] <= cutoff and r[3] <= cutoff]
                for group, candidates in (("all", prior), ("high", prior),
                                          ("same_phase_high", [r for r in prior if r[2] == "high"])):
                    if not candidates or (group != "all" and phase != "high"):
                        continue
                    last_t, last_value, _, _ = candidates[-1]
                    anchored = tide_model.with_residual_anchor(last_t, last_value, decay_hours=decay_h)
                    prediction = anchored.predict([t])[0]
                    comparisons[group].append((abs(base[t] - value) * 100, abs(prediction - value) * 100))
            decay_rows[f"decay_{int(decay_h)}h"] = {
                group: {
                    "count": len(pairs),
                    "baseline_mae_cm": round(statistics.mean(x for x, _ in pairs), 2) if pairs else None,
                    "anchored_mae_cm": round(statistics.mean(y for _, y in pairs), 2) if pairs else None,
                }
                for group, pairs in comparisons.items()
            }
        csv_results[label] = {"target_count": len(targets), "residual_anchor": decay_rows}

    # Binh Quoi 19h depth comparison across physical segments
    bq_depths_harm = [
        100.0 * max(0.0, harm_19 + seg["params"]["tide_to_road_offset_m"] - seg["params"]["road_elevation_m"])
        for seg in bq_segs
    ]
    bq_depths_obs = [
        100.0 * max(0.0, 1.56 + seg["params"]["tide_to_road_offset_m"] - seg["params"]["road_elevation_m"])
        for seg in bq_segs
    ]
    # Simulate an anchor 6h earlier (e.g., previous tide reading with same +0.26 m anomaly)
    t_13 = day_30 + timedelta(hours=13)
    harm_13 = float(tide_model.predict([t_13])[0])
    anchored_18h = tide_model.with_residual_anchor(t_13, harm_13 + residual_at_19, decay_hours=18.0)
    anc_tide_19 = float(anchored_18h.predict([t_19])[0])
    bq_depths_anc = [
        100.0 * max(0.0, anc_tide_19 + seg["params"]["tide_to_road_offset_m"] - seg["params"]["road_elevation_m"])
        for seg in bq_segs
    ]
    return {
        "binh_quoi_2026_09_30": {
            "physical_segments": len(bq_segs),
            "harmonic_1830_1930_m": harm_window,
            "harmonic_19h_m": round(harm_19, 3),
            "observed_peak_19h_m": 1.56,
            "residual_19h_m": round(residual_at_19, 3),
            "datum_offset_m": config["defaults"]["tide_to_road_offset_m"],
            "harmonic_19h_max_cm_and_over5": [round(max(bq_depths_harm), 2), sum(d >= 5.0 for d in bq_depths_harm)],
            "observed_19h_max_cm_and_over5": [round(max(bq_depths_obs), 2), sum(d >= 5.0 for d in bq_depths_obs)],
            "anchored_6h_prior_tide_19h_m": round(anc_tide_19, 3),
            "anchored_6h_prior_max_cm_and_over5": [round(max(bq_depths_anc), 2), sum(d >= 5.0 for d in bq_depths_anc)],
        },
        "phu_an_residual_anchor_validation": csv_results,
    }


def run_ponding_and_param_sweeps(
    data: dict[str, Any],
    config: dict[str, Any],
    graph: list[dict[str, Any]],
    tide_model: Any,
) -> dict[str, Any]:
    """Section 2 (B0 vs B1) and Section 3 (one-group-at-a-time parameter sweeps)."""
    # Pin v3 bias (burst_factor=4.0) for apples-to-apples Section 2-3 sweeps against original B0 baseline
    v3_cfg = copy.deepcopy(config)
    v3_cfg["rain_bias_correction"] = _b0_v3_bias(config)
    # 1. B0 vs B1 (3h warmup) vs B1 (full history)
    b0 = rbs.evaluate_all(data, config=v3_cfg, graph=graph, tide_model=tide_model, mode="b0")
    b1_3h = rbs.evaluate_all(data, config=v3_cfg, graph=graph, tide_model=tide_model, mode="b1", b1_warmup_hours=3.0)
    b1_full = rbs.evaluate_all(data, config=v3_cfg, graph=graph, tide_model=tide_model, mode="b1", b1_warmup_hours=None)

    # Compare 2018-11-25 and 2024-10-08 and 2019-05-10 and 2026-09-10 across B0 / B1-3h / B1-full
    def extract_peaks(report):
        return {
            s["product"]: {
                "max_cm": max(st["depth_max_cm"] for st in s["timeline_15min"]),
                "median_peak_cm": max(st["depth_median_cm"] for st in s["timeline_15min"]),
                "steps_ge_5cm_max": sum(1 for st in s["timeline_15min"] if st["depth_max_cm"] >= 5.0),
                "min_eff_drain_mm_h": min(st["eff_drainage_min_mm_h"] for st in s["timeline_15min"]),
            }
            for s in report["simulations"]
        }

    # 2. One-group-at-a-time sweeps on B1 (3h warmup) and B0
    drain_sweep = []
    for cap in (15.0, 20.0, 22.5, 25.0, 27.5, 30.0, 35.0):
        dm = copy.deepcopy(v3_cfg["drainage_model"])
        dm["low_tide_capacity_mm_h"] = cap
        dm["heavy_rain_capacity_mm_h"] = min(cap, dm["heavy_rain_capacity_mm_h"])
        r_b0 = rbs.evaluate_all(data, config=v3_cfg, graph=graph, tide_model=tide_model, mode="b0", drainage_capacity_override=cap, drainage_model_override=dm)
        r_b1 = rbs.evaluate_all(data, config=v3_cfg, graph=graph, tide_model=tide_model, mode="b1", drainage_capacity_override=cap, drainage_model_override=dm)
        drain_sweep.append({"drainage_mm_h": cap, "b0": r_b0["summary"], "b1": r_b1["summary"]})

    runoff_sweep = []
    for scale in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0):
        r_b0 = rbs.evaluate_all(data, config=v3_cfg, graph=graph, tide_model=tide_model, mode="b0", runoff_ratio_scale=scale)
        r_b1 = rbs.evaluate_all(data, config=v3_cfg, graph=graph, tide_model=tide_model, mode="b1", runoff_ratio_scale=scale)
        runoff_sweep.append({"runoff_ratio_scale": scale, "b0": r_b0["summary"], "b1": r_b1["summary"]})

    recession_sweep = []
    for rec in (0.15, 0.25, 0.35, 0.5, 0.75, 1.0, 1.5):
        r_b1 = rbs.evaluate_all(data, config=v3_cfg, graph=graph, tide_model=tide_model, mode="b1", recession_scale=rec, b1_warmup_hours=3.0)
        r_b1_full = rbs.evaluate_all(data, config=v3_cfg, graph=graph, tide_model=tide_model, mode="b1", recession_scale=rec, b1_warmup_hours=None)
        recession_sweep.append(
            {
                "recession_scale": rec,
                "b1_3h": r_b1["summary"],
                "b1_full": r_b1_full["summary"],
                "obs_2019_05_10_b1_3h": next(o["pred_range_cm"] for o in r_b1["observations"] if o["event_id"] == "bt_20190510_nhc"),
                "obs_2026_09_10_ifs_b1_3h": next(o["pred_range_cm"] for o in r_b1["observations"] if o["product"] == "2026-09-10_IFS 00 UTC"),
                "obs_2024_10_08_steps_ge5_max": sum(1 for st in next(s for s in r_b1["simulations"] if s["product"] == "2024-10-08_best_match")["timeline_15min"] if st["depth_max_cm"] >= 5.0),
            }
        )

    return {
        "b0_vs_b1": {
            "b0_summary": b0["summary"],
            "b1_3h_summary": b1_3h["summary"],
            "b1_full_summary": b1_full["summary"],
            "b0_peaks": extract_peaks(b0),
            "b1_3h_peaks": extract_peaks(b1_3h),
            "b1_full_peaks": extract_peaks(b1_full),
        },
        "drainage_sweep": drain_sweep,
        "runoff_ratio_scale_sweep": runoff_sweep,
        "recession_scale_sweep": recession_sweep,
    }


def run_loeo_cv(
    data: dict[str, Any],
    config: dict[str, Any],
    graph: list[dict[str, Any]],
    tide_model: Any,
) -> dict[str, Any]:
    """Section 4.2 — Leave-One-Event-Out cross-validation across compact candidate grid."""
    base_bias = _b0_v3_bias(config)
    candidates: list[dict[str, Any]] = [
        {"name": "B0_baseline", "mode": "b0", "bias_cfg": base_bias, "recession_scale": 1.0, "runoff_scale": 1.0, "warmup": 3.0},
        {"name": "B0_burst3.0", "mode": "b0", "bias_cfg": {**base_bias, "burst_factor": 3.0}, "recession_scale": 1.0, "runoff_scale": 1.0, "warmup": 3.0},
        {"name": "B1_default_rec1.0", "mode": "b1", "bias_cfg": base_bias, "recession_scale": 1.0, "runoff_scale": 1.0, "warmup": 3.0},
        {"name": "B1_rec1.0_burst3.0", "mode": "b1", "bias_cfg": {**base_bias, "burst_factor": 3.0}, "recession_scale": 1.0, "runoff_scale": 1.0, "warmup": 3.0},
        {"name": "B1_rec0.75_burst3.0", "mode": "b1", "bias_cfg": {**base_bias, "burst_factor": 3.0}, "recession_scale": 0.75, "runoff_scale": 1.0, "warmup": 3.0},
        {"name": "B1_rec0.50_burst3.0", "mode": "b1", "bias_cfg": {**base_bias, "burst_factor": 3.0}, "recession_scale": 0.50, "runoff_scale": 1.0, "warmup": 3.0},
        {"name": "B1_rec0.35", "mode": "b1", "bias_cfg": base_bias, "recession_scale": 0.35, "runoff_scale": 1.0, "warmup": 3.0},
        {"name": "B1_rec0.25", "mode": "b1", "bias_cfg": base_bias, "recession_scale": 0.25, "runoff_scale": 1.0, "warmup": 3.0},
        {"name": "B1_rec1.0_scale0.75", "mode": "b1", "bias_cfg": base_bias, "recession_scale": 1.0, "runoff_scale": 0.75, "warmup": 3.0},
        {"name": "B1_rec0.35_scale0.75", "mode": "b1", "bias_cfg": base_bias, "recession_scale": 0.35, "runoff_scale": 0.75, "warmup": 3.0},
    ]

    # Pre-evaluate every candidate once on all events (each event's score depends only on itself)
    eval_cache: dict[str, dict[str, Any]] = {}
    for cand in candidates:
        rep = rbs.evaluate_all(
            data,
            config=config,
            graph=graph,
            tide_model=tide_model,
            mode=cand["mode"],
            rain_bias_config=cand["bias_cfg"],
            runoff_ratio_scale=cand["runoff_scale"],
            recession_scale=cand["recession_scale"],
            b1_warmup_hours=cand["warmup"],
        )
        eval_cache[cand["name"]] = rep

    # Numeric-depth events for LOEO selection (all products & observations of an event held out together)
    numeric_event_ids = sorted(
        {
            row["event_id"]
            for row in eval_cache["B0_baseline"]["observations"]
            if row["error_median_cm"] is not None
        }
    )

    def event_score(cand_name: str, ev_ids: list[str], metric: str = "error_median_cm") -> float:
        rows = [r for r in eval_cache[cand_name]["observations"] if r["event_id"] in ev_ids and r[metric] is not None]
        by_ev: dict[str, list[float]] = {}
        for r in rows:
            by_ev.setdefault(r["event_id"], []).append(float(r[metric]))
        return sum(sum(v) / len(v) for v in by_ev.values()) / len(by_ev)

    # Full-table comparison + LOEO held-out evaluation
    candidate_table = []
    for cand in candidates:
        name = cand["name"]
        rep = eval_cache[name]
        # Forecast-available subset (historical_forecast + single_run_forecast)
        fc_rows = [r for r in rep["observations"] if r["availability_mode"] != "archive_reanalysis"]
        fc_summary = rbs.aggregate_scores_by_event(fc_rows)
        candidate_table.append(
            {
                "name": name,
                "all_event_err_med_cm": rep["summary"]["overall_event_mean_error_median_cm"],
                "all_event_err_p90_cm": rep["summary"]["overall_event_mean_error_p90_cm"],
                "all_event_err_max_cm": rep["summary"]["overall_event_mean_error_max_cm"],
                "flood_detection_rate_max": rep["summary"]["overall_flood_event_detection_rate_max"],
                "misses_max": rep["summary"]["total_misses_lt5_at_ge20_max"],
                "misses_med": rep["summary"]["total_misses_lt5_at_ge20_median"],
                "false_alarms_max": rep["summary"]["total_false_alarms_ge5_at_dry_max"],
                "forecast_only_err_med_cm": fc_summary["overall_event_mean_error_median_cm"],
                "forecast_only_det_rate_max": fc_summary["overall_flood_event_detection_rate_max"],
                "per_numeric_event_err_med_cm": {
                    ev: round(event_score(name, [ev], "error_median_cm"), 2) for ev in numeric_event_ids
                },
            }
        )

    loeo_folds = []
    for held_out in numeric_event_ids:
        train_evs = [ev for ev in numeric_event_ids if ev != held_out]
        # Select simplest candidate with minimum train event-mean error (tie-break by order in candidates)
        best = min(
            candidates,
            key=lambda c: (
                round(event_score(c["name"], train_evs, "error_median_cm"), 4),
                sum(r["false_alarm_ge5_at_dry_max"] for r in eval_cache[c["name"]]["observations"]
                    if r["event_id"] in train_evs),
                candidates.index(c),
            ),
        )
        loeo_folds.append(
            {
                "held_out_event": held_out,
                "selected_candidate": best["name"],
                "train_err_med_cm": round(event_score(best["name"], train_evs, "error_median_cm"), 2),
                "held_out_err_med_cm": round(event_score(best["name"], [held_out], "error_median_cm"), 2),
                "b0_held_out_err_med_cm": round(event_score("B0_baseline", [held_out], "error_median_cm"), 2),
            }
        )

    return {
        "numeric_events": numeric_event_ids,
        "candidates": candidate_table,
        "loeo_folds": loeo_folds,
        "loeo_mean_selected_err_med_cm": round(
            sum(f["held_out_err_med_cm"] for f in loeo_folds) / len(loeo_folds), 2
        ),
        "loeo_mean_b0_err_med_cm": round(
            sum(f["b0_held_out_err_med_cm"] for f in loeo_folds) / len(loeo_folds), 2
        ),
    }


def main() -> int:
    data = json.loads((ROOT / "tests/evaluation_results/binh_thanh_storm_inputs.json").read_text("utf-8"))
    config = json.loads((ROOT / "configs/areas/binh_thanh_m2.json").read_text("utf-8"))
    tide_model = load_model(ROOT / config["default_tide_model"])
    graph = M2RoadProvider().load_edges(config["area_id"])["edges"]

    results = {
        "rain_ablations": run_rain_ablations(data, config, graph, tide_model),
        "station_rain_diagnostic": run_station_rain_diagnostic(config, graph, tide_model),
        "tide_ablations": run_tide_ablations(data, config, graph, tide_model),
        "ponding_and_param_sweeps": run_ponding_and_param_sweeps(data, config, graph, tide_model),
        "loeo_cv": run_loeo_cv(data, config, graph, tide_model),
    }
    out_path = ROOT / "tests/evaluation_results/binh_thanh_calibration_experiments.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    print("\n=== RAIN ABLATIONS ===")
    for r in results["rain_ablations"]:
        print(
            f"{r['variant']:30s} | gauge_MAE={r['gauge_event_mae_mm']:6.1f}mm "
            f"| 2018={r['rain_2018_11_25_mm']:5.1f} | 2026IFS={r['rain_2026_09_10_ifs_mm']:5.1f} "
            f"| B0_med_err={r['b0_summary']['overall_event_mean_error_median_cm']:5.2f}cm (det={r['b0_summary']['overall_flood_event_detection_rate_max']:.3f}) "
            f"| B1_med_err={r['b1_summary']['overall_event_mean_error_median_cm']:5.2f}cm (det={r['b1_summary']['overall_flood_event_detection_rate_max']:.3f})"
        )
    print("\n=== TIDE ABLATIONS ===")
    print(json.dumps(results["tide_ablations"], ensure_ascii=False, indent=2))
    print("\n=== B0 vs B1 (3h vs full history) ===")
    for k in ("b0_peaks", "b1_3h_peaks", "b1_full_peaks"):
        print(k, json.dumps(results["ponding_and_param_sweeps"]["b0_vs_b1"][k], ensure_ascii=False))
    print("\n=== RECESSION SCALE SWEEP (B1) ===")
    for r in results["ponding_and_param_sweeps"]["recession_scale_sweep"]:
        print(
            f"rec={r['recession_scale']:4.2f} | B1_3h err_med={r['b1_3h']['overall_event_mean_error_median_cm']:5.2f}cm "
            f"err_max={r['b1_3h']['overall_event_mean_error_max_cm']:5.2f}cm det={r['b1_3h']['overall_flood_event_detection_rate_max']:.3f} "
            f"misses_max={r['b1_3h']['total_misses_lt5_at_ge20_max']} fp_max={r['b1_3h']['total_false_alarms_ge5_at_dry_max']} "
            f"| 2019-05-10 med/max={r['obs_2019_05_10_b1_3h']['median']}/{r['obs_2019_05_10_b1_3h']['max']} "
            f"| 2026-09-10_IFS med/max={r['obs_2026_09_10_ifs_b1_3h']['median']}/{r['obs_2026_09_10_ifs_b1_3h']['max']} "
            f"| 2024-10-08 steps>=5cm={r['obs_2024_10_08_steps_ge5_max']}"
        )
    print("\n=== LOEO CV CANDIDATES ===")
    for c in results["loeo_cv"]["candidates"]:
        print(
            f"{c['name']:24s} | all_med={c['all_event_err_med_cm']:5.2f} all_p90={c['all_event_err_p90_cm']:5.2f} "
            f"all_max={c['all_event_err_max_cm']:5.2f} | det={c['flood_detection_rate_max']:.3f} "
            f"miss_max={c['misses_max']} fp_max={c['false_alarms_max']} | per_ev={c['per_numeric_event_err_med_cm']}"
        )
    print("\n=== LOEO FOLDS ===")
    print(json.dumps(results["loeo_cv"]["loeo_folds"], ensure_ascii=False, indent=2))
    print(
        f"LOEO mean held-out err: selected={results['loeo_cv']['loeo_mean_selected_err_med_cm']} cm "
        f"vs B0={results['loeo_cv']['loeo_mean_b0_err_med_cm']} cm"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
