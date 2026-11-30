"""Fit an empirical HOBO -> Phu An transfer, never a geodetic datum transform.

Input bulletins contain observed extrema, not continuous gauge observations.
Consequently this fits an affine level correction with ZERO time lag; sparse
extrema do not adequately constrain phase or validate the intervening curve.
"""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import numpy as np

from .area_config import atomic_json
from .harmonic_tide import load_model, export_predictions
from .water_depth import _utc

DATUM = "station_datum_unspecified_in_bulletin"


def import_bulletins(manifest_path, output_dir, *, target_station="Phu An"):
    """Reparse archived public PDFs; exclude forecasts and ambiguous files."""
    from .phu_an import parse_pdf, export_csv
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    rows, errors = [], []
    retrieved = datetime.now(timezone.utc).isoformat()
    stations_arg = None if target_station == "Phu An" else (target_station,)
    for item in json.loads(Path(manifest_path).read_text(encoding="utf-8")):
        if not item["ok"]:
            continue
        try:
            parsed = parse_pdf(Path(item["path"]).read_bytes(), item["url"], retrieved, stations=stations_arg)
            rows.extend(
                r for r in parsed
                if r["kind"] == "observed" and r["value_status"] == "available" and r["station"] == target_station
            )
        except (ValueError, OSError) as exc:
            errors.append({"path": item["path"], "error": str(exc)})
    path = output / "observed.csv"
    export_csv(path, rows)
    atomic_json(output / "parse_errors.json", errors)
    return path


def calibrate(base_path, observations_path, output_dir, *, validation_end, lag_minutes=0,
              fit_lag=False, available_at=None, target_station="Phu An"):
    base = load_model(base_path)
    if base.record.get("station_transfer"):
        raise ValueError("Cannot calibrate an already transferred model")
    payload = Path(observations_path).read_bytes()
    start, cutoff = _utc(base.record["training_start"]), _utc(base.record["training_end"])
    end = _utc(validation_end)
    if end <= cutoff:
        raise ValueError("Validation must extend beyond harmonic training")
    rows = list(csv.DictReader(payload.decode("utf-8-sig").splitlines()))
    selected = {}
    for row in rows:
        if row["kind"] != "observed" or row["value_status"] != "available":
            continue
        if row["station"] != target_station or row["vertical_datum"] != DATUM:
            raise ValueError(f"Expected {target_station} observations in the bulletin gauge datum")
        t = _utc(row["time_utc"])
        if start <= t <= end:
            if t in selected:
                raise ValueError("Duplicate observed extremum")
            selected[t] = row
    times = sorted(selected)
    y = np.array([float(selected[t]["water_level_m"]) for t in times])
    if not np.isfinite(y).all():
        raise ValueError("Nonfinite reference levels")
    train = np.array([t <= cutoff for t in times])
    if train.sum() < 60 or (~train).sum() < 20:
        raise ValueError("Need >=60 calibration extrema and >=20 later validation extrema")

    from datetime import timedelta
    if fit_lag:
        best_lag, best_rmse = 0.0, float("inf")
        for cand_lag in range(-90, 91, 5):
            shifted = [t + timedelta(minutes=cand_lag) for t in times]
            x_c = np.array(base.predict(shifted))
            a_c, b_c = np.linalg.lstsq(np.column_stack([np.ones(train.sum()), x_c[train]]), y[train], rcond=None)[0]
            if not np.isfinite([a_c, b_c]).all() or b_c <= 0:
                continue
            rmse_c = float(np.sqrt(np.mean(((a_c + b_c * x_c[train]) - y[train]) ** 2)))
            if rmse_c < best_rmse:
                best_rmse = rmse_c
                best_lag = float(cand_lag)
        chosen_lag = best_lag
    else:
        chosen_lag = float(lag_minutes)

    eval_times = [t + timedelta(minutes=chosen_lag) for t in times] if chosen_lag else times
    x = np.array(base.predict(eval_times))
    a, b = np.linalg.lstsq(np.column_stack([np.ones(train.sum()), x[train]]), y[train], rcond=None)[0]
    if not np.isfinite([a, b]).all() or b <= 0:
        raise ValueError("Invalid affine transfer")
    predicted = a + b * x

    def metrics(mask, values):
        error = values[mask] - y[mask]
        return {"count": int(mask.sum()), "rmse_m": float(np.sqrt(np.mean(error ** 2))),
                "bias_m": float(error.mean()), "mae_m": float(np.mean(abs(error)))}

    schema = "phu-an-extrema-transfer-v1" if target_station == "Phu An" else "station-extrema-transfer-v1"
    report = {"schema": schema, "formula": f"H_{target_station.replace(' ', '')}(t) = a_m + b * T_source(t + lag)",
              "a_m": float(a), "b": float(b), "lag_minutes": chosen_lag,
              "base_station": base.metadata["station"], "base_model_sha256": base.source_key,
              "observations_sha256": hashlib.sha256(payload).hexdigest(),
              "calibration_start": times[0].isoformat(), "calibration_end": cutoff.isoformat(),
              "validation_end": times[-1].isoformat(),
              "calibration": metrics(train, predicted), "holdout": metrics(~train, predicted),
              "uncorrected_holdout": metrics(~train, x),
              "offset_only_holdout": metrics(~train, x + float(np.mean(y[train] - x[train]))),
              "target_station": target_station, "target_vertical_datum": DATUM,
              "absolute_egm2008_verified": False,
              "limitations": ["validation_at_extrema_only", "no_independent_hourly_validation",
                  "source_normalization_used_full_deployment", "no_verified_gauge_to_egm2008_offset",
                  "no_validation_outside_2022", "no_local_hydraulic_transfer"],
              "source_urls": sorted({selected[t]["source_url"] for t in times})}
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    atomic_json(output / "calibration.json", report)
    # Affine transform scales all harmonic amplitudes and transforms the fitted mean;
    # non-zero lag is stored in station_transfer and applied during prediction.
    record = json.loads(json.dumps(base.record))
    record["coefficients"]["A"] = [float(b * v) for v in record["coefficients"]["A"]]
    record["coefficients"]["mean"] = float(a + b * record["coefficients"]["mean"])
    avail_iso = _utc(available_at).isoformat() if available_at is not None else datetime.now(timezone.utc).isoformat()
    record.update(station=target_station, vertical_datum=DATUM,
                  available_at=avail_iso,
                  station_transfer=report, validation_status="EXTREMA_HOLDOUT_ONLY")
    record["created_at"] = avail_iso
    record["reference_sample_count"] = int(train.sum())
    record["base_training_rmse_m"] = record.pop("training_rmse_m", None)
    record["limitations"] = sorted(set(record.get("limitations", [])) | set(report["limitations"]))
    record["source_metadata"] = {**record.get("source_metadata", {}),
                               "absolute_datum_verified": False, "absolute_flood_depth_ready": False}
    atomic_json(output / "model.json", record)
    with (output / "comparison.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        slug = target_station.lower().replace(" ", "_")
        writer.writerow(["time_utc", "partition", f"observed_{slug}_m", "hobo_prediction_m", f"corrected_{slug}_m"])
        for t, yy, xx, pp, tr in zip(times, y, x, predicted, train):
            writer.writerow([t.isoformat(), "calibration" if tr else "holdout", yy, xx, pp])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-model", required=True)
    reference = parser.add_mutually_exclusive_group(required=True)
    reference.add_argument("--observations")
    reference.add_argument("--bulletin-manifest", help="Archive manifest with ok/path/url fields; paths relative to cwd")
    parser.add_argument("--validation-end", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--target-station", default="Phu An")
    parser.add_argument("--fit-lag", action="store_true")
    parser.add_argument("--lag-minutes", type=float, default=0.0)
    parser.add_argument("--available-at", default=None)
    parser.add_argument("--export-year", type=int)
    parser.add_argument("--scenario-offset-m", type=float,
                        help="Explicit UNVERIFIED offset to export a separate EGM2008 scenario CSV")
    args = parser.parse_args()
    if args.scenario_offset_m is not None and (not args.export_year or not np.isfinite(args.scenario_offset_m)):
        parser.error("A finite scenario offset requires --export-year")
    observations = (
        import_bulletins(args.bulletin_manifest, args.output, target_station=args.target_station)
        if args.bulletin_manifest
        else args.observations
    )
    report = calibrate(
        args.base_model,
        observations,
        args.output,
        validation_end=args.validation_end,
        lag_minutes=args.lag_minutes,
        fit_lag=args.fit_lag,
        target_station=args.target_station,
        available_at=args.available_at,
    )
    if args.export_year:
        year = args.export_year
        export_predictions(load_model(Path(args.output) / "model.json"),
                           Path(args.output) / f"tide_{year}_hourly.csv",
                           start=f"{year}-01-01T00:00:00+07:00", end=f"{year + 1}-01-01T00:00:00+07:00")
        if args.scenario_offset_m is not None:
            with (Path(args.output) / f"tide_{year}_hourly.csv").open(encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            for row in rows:
                row.update(assumed_egm2008_level_m=float(row["tide_level_m"]) + args.scenario_offset_m,
                           assumed_offset_m=args.scenario_offset_m,
                           datum_status="UNVERIFIED_SCENARIO", routing_ready=False)
            with (Path(args.output) / f"tide_{year}_assumed_egm2008.csv").open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
    print(json.dumps({k: report[k] for k in ("a_m", "b", "calibration", "holdout", "offset_only_holdout")}, indent=2))


if __name__ == "__main__":
    main()
