"""Import the public NKQDNB station series, retaining its relative water datum.

Source post-processing includes barometric correction, interpolation and removal
of deployment/period means. This is not Phu An or an absolute elevation datum.
"""

import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import math
from pathlib import Path
from urllib.request import urlopen

from .area_config import atomic_json
from .harmonic_tide import fit_model, load_model, export_predictions

DOI = "doi:10.23708/NKQDNB"
SOURCE = "https://doi.org/10.23708/NKQDNB"
API = "https://dataverse.ird.fr/api"
LOCAL = timezone(timedelta(hours=7))
STATIONS = {
    "HOBO2": {"latitude": 10.869837, "longitude": 106.699607},
    "HOBO3": {"latitude": 10.829748, "longitude": 106.709833},
}
TIME_COLUMN = "Date Time, GMT+07:00"
LEVEL_COLUMN = "Water Level, meters"
PROCESSING = "provider_postprocessed_barometric_correction_interpolation_deployment_and_period_demeaning"


def download_sources(directory, stations):
    """Download only public files listed by the dataset, keeping raw metadata."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    url = API + "/datasets/:persistentId/?persistentId=" + DOI
    with urlopen(url, timeout=60) as response:
        payload = response.read()
    metadata = json.loads(payload)
    version = metadata["data"]["latestVersion"]
    (directory / "dataset_metadata.json").write_bytes(payload)
    names = {f"{station}-post.tab" for station in stations}
    names.update({"0_Saigon-DongNai_estuary_READ-ME.pdf",
                  "0_Saigon-DongNai_estuary_Dataset_citation.txt"})
    selected = {f["dataFile"]["filename"]: f for f in version["files"]
                if f["dataFile"]["filename"] in names}
    if names != set(selected):
        raise ValueError("Required DataSuds files are missing from the published dataset")
    manifest = []
    for name, entry in sorted(selected.items()):
        if entry.get("restricted"):
            raise ValueError(f"DataSuds file is restricted: {name}")
        url = API + "/access/datafile/" + str(entry["dataFile"]["id"])
        with urlopen(url, timeout=60) as response:
            data = response.read()
        (directory / name).write_bytes(data)
        manifest.append({"file": name, "file_id": entry["dataFile"]["id"], "url": url,
                         "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                         "retrieved_at": datetime.now(timezone.utc).isoformat()})
    atomic_json(directory / "download_manifest.json", manifest)


def parse_station(path, station):
    """Preserve actual timestamps and blanks; do not interpolate or recenter."""
    if station not in STATIONS:
        raise ValueError("Supported stations: HOBO2, HOBO3")
    path = Path(path)
    if path.name != f"{station}-post.tab":
        raise ValueError("Expected the selected station's post-processed TAB file")
    payload = path.read_bytes()
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")), delimiter="\t")
    if reader.fieldnames != [TIME_COLUMN, LEVEL_COLUMN]:
        raise ValueError("Expected DataSuds GMT+07:00 timestamps and water level in meters")
    datum = f"DataSuds_NKQDNB_{station}_deployment_and_period_mean_removed"
    rows, previous = [], None
    for row in reader:
        if None in row or any(v is None for v in row.values()):
            raise ValueError("Malformed DataSuds row")
        local = datetime.fromisoformat(row[TIME_COLUMN])
        if local.tzinfo is not None:
            raise ValueError("Expected naive local timestamps under the GMT+07:00 header")
        instant = local.replace(tzinfo=LOCAL).astimezone(timezone.utc)
        if previous is not None and instant <= previous:
            raise ValueError("Station timestamps must be unique and increasing")
        previous = instant
        raw_level = row[LEVEL_COLUMN].strip()
        level = float(raw_level) if raw_level else None
        if level is not None and not math.isfinite(level):
            raise ValueError("Nonfinite station water level")
        rows.append({"time_utc": instant.isoformat(), "time_local": local.replace(tzinfo=LOCAL).isoformat(),
                     "water_level_m": level, "station": station, "vertical_datum": datum,
                     "kind": "observed", "processing": PROCESSING,
                     "value_status": "available" if level is not None else "missing",
                     "source_url": SOURCE})
    valid = [row for row in rows if row["water_level_m"] is not None]
    if len(valid) < 2:
        raise ValueError("Station series has insufficient available water levels")
    stamps = [datetime.fromisoformat(row["time_utc"]) for row in rows]
    good = [datetime.fromisoformat(row["time_utc"]) for row in valid]
    cadence = Counter((b - a).total_seconds() for a, b in zip(stamps, stamps[1:]))
    metadata = {"dataset_doi": DOI, "station": station, **STATIONS[station],
                "source_file": path.name, "source_sha256": hashlib.sha256(payload).hexdigest(),
                "source_timezone": "UTC+07:00", "vertical_datum": datum,
                "absolute_datum_verified": False, "processing": PROCESSING,
                "interpolated_samples_identifiable": False,
                "row_count": len(rows), "valid_count": len(valid), "missing_count": len(rows)-len(valid),
                "first_valid_local": valid[0]["time_local"], "last_valid_local": valid[-1]["time_local"],
                "cadence_seconds_counts": {str(k): v for k, v in sorted(cadence.items())},
                "max_valid_gap_hours": max((b-a).total_seconds()/3600 for a,b in zip(good,good[1:])),
                "absolute_flood_depth_ready": False}
    return rows, valid, metadata


def write_csv(path, rows):
    with Path(path).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build_station(raw_dir, output, station, *, export_year=None):
    rows, valid, metadata = parse_station(Path(raw_dir) / f"{station}-post.tab", station)
    target = Path(output) / station
    target.mkdir(parents=True, exist_ok=True)
    write_csv(target / "observations.csv", rows)
    write_csv(target / "fit_samples.csv", valid)
    # A chronological 40-day fit leaves roughly 11-14 days for held-out testing.
    cutoff = datetime.fromisoformat(valid[0]["time_utc"]) + timedelta(days=40)
    train = [r for r in valid if datetime.fromisoformat(r["time_utc"]) < cutoff]
    holdout = [r for r in valid if datetime.fromisoformat(r["time_utc"]) >= cutoff]
    if not holdout:
        raise ValueError("At least 40 days plus a holdout interval are required")
    write_csv(target / "validation_train.csv", train)
    params = {"station": station, "latitude": metadata["latitude"],
              "vertical_datum": metadata["vertical_datum"], "source": SOURCE}
    fit_model(target / "validation_train.csv", target / "validation_model.json", **params)
    validation_model = load_model(target / "validation_model.json")
    predicted = validation_model.predict([r["time_utc"] for r in holdout])
    errors = [p-r["water_level_m"] for p,r in zip(predicted,holdout)]
    validation = {"method": "chronological_40_day_fit_then_holdout",
                  "training_count": len(train), "holdout_count": len(holdout),
                  "training_end_utc": train[-1]["time_utc"], "holdout_start_utc": holdout[0]["time_utc"],
                  "holdout_end_utc": holdout[-1]["time_utc"],
                  "rmse_m": math.sqrt(sum(e*e for e in errors)/len(errors)),
                  "mae_m": sum(abs(e) for e in errors)/len(errors), "bias_m": sum(errors)/len(errors),
                  "max_absolute_error_m": max(abs(e) for e in errors),
                  "caveat": "Holdout uses provider postprocessed values; full-period normalization and interpolation "
                            "precede splitting. Not independent raw-data validation or validation for another year."}
    write_csv(target / "holdout_comparison.csv", [
        {"time_utc": row["time_utc"], "observed_relative_level_m": row["water_level_m"],
         "predicted_relative_level_m": prediction, "error_m": error}
        for row, prediction, error in zip(holdout, predicted, errors)])
    record = fit_model(target / "fit_samples.csv", target / "model.json", **params)
    record["source_metadata"] = metadata
    record["evaluation"] = validation
    record["limitations"] = [*record["limitations"], "relative_datum_only", "provider_interpolated_and_demeaned",
                              "no_transfer_to_phu_an", "other_years_not_validated"]
    atomic_json(target / "model.json", record)
    model = load_model(target / "model.json")
    predictions = model.predict([r["time_utc"] for r in rows])
    write_csv(target / "reconstruction.csv", [
        {"time_utc": row["time_utc"], "observed_relative_level_m": row["water_level_m"],
         "modeled_relative_level_m": prediction}
        for row, prediction in zip(rows, predictions)])
    if export_year is not None:
        count = export_predictions(model, target / f"tide_{export_year}_hourly.csv",
                                   start=datetime(export_year,1,1,tzinfo=LOCAL),
                                   end=datetime(export_year+1,1,1,tzinfo=LOCAL))
        metadata["annual_export"] = {"year_local": export_year, "rows": count,
                                     "kind": "unvalidated_relative_astronomical_prediction"}
    metadata.update(model_sha256=model.source_key, validation=validation,
                    training_rmse_m=record["training_rmse_m"], source_url=SOURCE,
                    license="CC BY 4.0", prepared_at=datetime.now(timezone.utc).isoformat())
    atomic_json(target / "manifest.json", metadata)
    return target, metadata


def main():
    parser = argparse.ArgumentParser(description="Import DataSuds relative tidal water levels and fit UTide")
    parser.add_argument("--stations", nargs="+", choices=tuple(STATIONS), default=["HOBO3", "HOBO2"])
    parser.add_argument("--output", default="data/flood/datasuds/NKQDNB")
    parser.add_argument("--download", action="store_true", help="Download public metadata, documentation and post TAB files")
    parser.add_argument("--export-year", type=int, help="Export relative hourly astronomical predictions, unvalidated outside 2022")
    args = parser.parse_args()
    try:
        root = Path(args.output)
        if args.download:
            download_sources(root / "raw", args.stations)
        for station in args.stations:
            path, metadata = build_station(root / "raw", root, station, export_year=args.export_year)
            print(json.dumps({"station": station, "path": str(path.resolve()),
                              "valid_count": metadata["valid_count"],
                              "holdout_rmse_m": metadata["validation"]["rmse_m"],
                              "absolute_flood_depth_ready": False}))
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
