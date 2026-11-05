"""Download, preserve and join historical rain/sea-level inputs."""

import csv
import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from .open_meteo import DataError, date_chunks, fetch_json, normalize, request_url

VALUE_COLUMNS = ("precipitation_mm", "rain_mm", "sea_level_height_msl_m")
VIETNAM = timezone(timedelta(hours=7))


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def load_phu_an_observations(path):
    """Keep event timestamps exact; never admit forecasts into observed history."""
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        events = list(csv.DictReader(stream))
    return normalize_phu_an_observations(events)


def normalize_phu_an_observations(events):
    """Normalize already loaded CSV rows, sharing validation with file consumers."""
    return normalize_phu_an_events(events, kind="observed")


def normalize_phu_an_events(events, *, kind):
    indexed = {}
    for event in events:
        if event.get("kind") != kind or event.get("station") != "Phu An":
            expected = "observed CSV, not forecasts or another station" if kind == "observed" else "forecast CSV"
            raise DataError(f"Expected a Phu An {expected}")
        if event.get("value_status") == "missing":
            continue
        if event.get("value_status") != "available":
            raise DataError("Unknown Phu An value status")
        timestamp = datetime.fromisoformat(event["time_utc"])
        issued = datetime.fromisoformat(event["issued_at"])
        if timestamp.tzinfo is None or issued.tzinfo is None:
            raise DataError("Phu An timestamps must include timezone offsets")
        timestamp = timestamp.astimezone(timezone.utc)
        level = float(event["water_level_m"])
        if not math.isfinite(level) or event["event_type"] not in ("high", "low"):
            raise DataError("Invalid Phu An level or event type")
        previous = indexed.get(timestamp)
        if previous and issued == datetime.fromisoformat(previous["phu_an_issued_at"]):
            if level != previous["phu_an_level_m"] or event["event_type"] != previous["phu_an_event_type"]:
                raise DataError("Conflicting Phu An observations in the same bulletin revision")
        if previous is None or issued > datetime.fromisoformat(previous["phu_an_issued_at"]):
            indexed[timestamp] = {"phu_an_level_m": level, "phu_an_event_type": event["event_type"],
                                  "phu_an_issued_at": event["issued_at"], "phu_an_source_url": event["source_url"]}
    return events, indexed


def build_rows(start, end, rain, marine, phu_an=None):
    """Complete hourly grid; rolling features require every value in the window."""
    current = datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc)
    stop = datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
    rows = []
    while current < stop:
        row = {column: None for column in VALUE_COLUMNS}
        row.update(rain.get(current, {}))
        row.update(marine.get(current, {}))
        row.update(time_utc=current.isoformat(), time_local=current.astimezone(VIETNAM).isoformat(),
                   precipitation_interval_start_utc=(current - timedelta(hours=1)).isoformat())
        row["rain_status"] = "available" if row["precipitation_mm"] is not None else "missing"
        row["marine_status"] = "available" if row["sea_level_height_msl_m"] is not None else "missing"
        if phu_an is not None:
            row.update(phu_an_level_m=None, phu_an_event_type=None, phu_an_issued_at=None, phu_an_source_url=None)
            row.update(phu_an.get(current, {}))
            row["phu_an_status"] = "observed_extremum" if row["phu_an_level_m"] is not None else "not_observed_at_this_hour"
        rows.append(row)
        for hours in (3, 6, 24):
            window = rows[-hours:]
            values = [item["precipitation_mm"] for item in window]
            row[f"precipitation_{hours}h_mm"] = (
                round(sum(values), 6) if len(values) == hours and all(v is not None for v in values) else None
            )
        previous = rows[-2]["sea_level_height_msl_m"] if len(rows) > 1 else None
        level = row["sea_level_height_msl_m"]
        row["sea_level_change_1h_m"] = (
            round(level - previous, 6) if level is not None and previous is not None else None
        )
        current += timedelta(hours=1)
    return rows


def collect_history(start, end, latitude, longitude, output, *, marine_latitude=None,
                    marine_longitude=None, chunk_days=31, timeout=30, fetcher=fetch_json,
                    phu_an_csv=None, location_metadata=None):
    if start > end:
        raise ValueError("start must be on or before end")
    if chunk_days < 1 or timeout <= 0:
        raise ValueError("chunk_days and timeout must be positive")
    if (marine_latitude is None) != (marine_longitude is None):
        raise ValueError("Supply both marine coordinates or neither")
    marine_latitude = latitude if marine_latitude is None else marine_latitude
    marine_longitude = longitude if marine_longitude is None else marine_longitude
    # Validate coordinates before creating output or issuing network requests.
    request_url("rain", latitude, longitude, start, end)
    request_url("marine", marine_latitude, marine_longitude, start, end)
    station_events, station_index = load_phu_an_observations(phu_an_csv) if phu_an_csv else (None, None)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid4().hex[:8]
    run_dir = Path(output) / run_id
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=False)
    series = {"rain": {}, "marine": {}}
    manifest = {
        "schema_version": 1, "run_id": run_id, "start_date_utc": start.isoformat(),
        "end_date_utc": end.isoformat(), "status": "running", "requests": [],
        "sources": {"rain": "Open-Meteo Historical Weather / ECMWF IFS",
                    "marine": "Open-Meteo Marine / modelled sea level including tides"},
        "vertical_datum": "global mean sea level (marine variable)",
        "attribution": "Open-Meteo; ECMWF IFS; "
                       "MeteoFrance SMOC / Copernicus Marine Service",
        "docs": ["https://open-meteo.com/en/docs/historical-weather-api",
                 "https://open-meteo.com/en/docs/marine-weather-api"],
        "notes": ["Dates select UTC days; rainfall is the sum over the preceding hour.",
                  "Historical model data, not ground observations or as-issued forecasts.",
                  "Missing values are retained; no road elevation or H_water is computed.",
                  "Rolling windows start at the requested range; no implicit warm-up fetch."],
    }
    value_columns = VALUE_COLUMNS
    if location_metadata is not None:
        manifest["location"] = location_metadata
    if phu_an_csv:
        value_columns = ("precipitation_mm", "rain_mm", "phu_an_level_m")
        manifest["sources"].pop("marine")
        manifest["sources"]["phu_an"] = "KTTV Nam Bo / Phu An observed tidal extrema"
        manifest["vertical_datum"] = "station_datum_unspecified_in_bulletin"
        manifest["phu_an_input"] = {"path": str(Path(phu_an_csv).resolve()),
                                   "sha256": hashlib.sha256(Path(phu_an_csv).read_bytes()).hexdigest()}
        manifest["notes"] = [note for note in manifest["notes"] if not note.startswith("Historical model")]
        manifest["notes"].extend([
            "Rain is reanalysis; Phu An values are published observed tidal extrema.",
            "Only exact hourly event timestamps are joined; no interpolation or forward fill.",
            "Sub-hour events remain in phu_an_events.csv. Sparse hourly coverage is expected.",
            "Latest bulletin revision per event is used; not an as-of historical replay.",
        ])
        Path(raw_dir / "phu_an_observed.csv").write_bytes(Path(phu_an_csv).read_bytes())
        from .phu_an import export_csv
        selected = [event for event in station_events if event.get("time_utc") and
                    start <= datetime.fromisoformat(event["time_utc"]).astimezone(timezone.utc).date() <= end]
        export_csv(run_dir / "phu_an_events.csv", selected)
        manifest["phu_an_event_count"] = len(selected)
    write_json(run_dir / "manifest.json", manifest)
    for first, last in date_chunks(start, end, chunk_days):
        for source, lat, lon in (("rain", latitude, longitude),
                                 ("marine", marine_latitude, marine_longitude)):
            if source == "marine" and phu_an_csv:
                continue
            url = request_url(source, lat, lon, first, last)
            entry = {"source": source, "url": url, "requested_latitude": lat,
                     "requested_longitude": lon, "status": "error"}
            try:
                payload = fetcher(url, timeout=timeout)
                entry["retrieved_at"] = datetime.now(timezone.utc).isoformat()
                filename = f"{source}_{first}_{last}.json"
                write_json(raw_dir / filename, payload)
                entry["raw_file"] = f"raw/{filename}"
                entry["returned_latitude"] = payload.get("latitude")
                entry["returned_longitude"] = payload.get("longitude")
                normalized = normalize(payload, source)
                normalized = {t: row for t, row in normalized.items() if first <= t.date() <= last}
                if not normalized:
                    raise DataError("Response has no timestamps within requested dates")
                series[source].update(normalized)
                entry["status"] = "ok"
                entry["rows"] = len(normalized)
            except (DataError, ValueError, KeyError, TypeError) as exc:
                entry["error"] = str(exc)
            manifest["requests"].append(entry)
            write_json(run_dir / "manifest.json", manifest)
    rows = build_rows(start, end, series["rain"], series["marine"], station_index)
    with (run_dir / "hourly.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    manifest["row_count"] = len(rows)
    manifest["available_counts"] = {column: sum(row[column] is not None for row in rows)
                                    for column in value_columns}
    errors = sum(entry["status"] == "error" for entry in manifest["requests"])
    manifest["request_errors"] = errors
    all_present = all(n == len(rows) for n in manifest["available_counts"].values())
    any_present = any(manifest["available_counts"].values())
    manifest["status"] = "complete" if all_present and not errors else "partial" if any_present else "no_data"
    manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
    write_json(run_dir / "manifest.json", manifest)
    return run_dir, manifest
