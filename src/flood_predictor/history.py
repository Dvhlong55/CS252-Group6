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
                    phu_an_csv=None, location_metadata=None, rain_source="open-meteo",
                    tide_source=None, tide_model=None, gee_project=None, gee_fetcher=None):
    """Export hourly history, retaining each provider's units and provenance.

    The Python defaults retain compatibility with existing callers. The command
    line defaults to GEE rainfall and a supplied harmonic station model.
    """
    from . import gee_rain

    if start > end:
        raise ValueError("start must be on or before end")
    if chunk_days < 1 or timeout <= 0:
        raise ValueError("chunk_days and timeout must be positive")
    if (marine_latitude is None) != (marine_longitude is None):
        raise ValueError("Supply both marine coordinates or neither")
    if rain_source not in ("open-meteo", *gee_rain.PROVIDERS):
        raise ValueError("Unsupported historical rainfall provider")
    if rain_source in gee_rain.PROVIDERS and (isinstance(chunk_days, bool) or not isinstance(chunk_days, int)
                                             or chunk_days > 31):
        raise ValueError("GEE chunk_days must be an integer from 1 to 31")
    tide_source = tide_source or ("phu-an-csv" if phu_an_csv else "open-meteo")
    if tide_source not in ("harmonic", "phu-an-csv", "open-meteo"):
        raise ValueError("Unsupported historical tide provider")
    if tide_source == "harmonic" and not tide_model:
        raise ValueError("Harmonic tide requires --tide-model with a fitted station model")
    if tide_source != "harmonic" and tide_model:
        raise ValueError("--tide-model requires --tide-source harmonic")
    if tide_source == "phu-an-csv" and not phu_an_csv:
        raise ValueError("--tide-source phu-an-csv requires --phu-an-csv")
    if tide_source != "phu-an-csv" and phu_an_csv:
        raise ValueError("--phu-an-csv requires --tide-source phu-an-csv")
    if tide_source != "open-meteo" and marine_latitude is not None:
        raise ValueError("Marine coordinates require --tide-source open-meteo")
    marine_latitude = latitude if marine_latitude is None else marine_latitude
    marine_longitude = longitude if marine_longitude is None else marine_longitude
    # Validate coordinates before creating output or issuing network requests.
    request_url("rain", latitude, longitude, start, end)
    request_url("marine", marine_latitude, marine_longitude, start, end)
    station_events, station_index = load_phu_an_observations(phu_an_csv) if phu_an_csv else (None, None)
    harmonic = None
    if tide_source == "harmonic":
        from .harmonic_tide import load_model
        harmonic = load_model(tide_model)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid4().hex[:8]
    run_dir = Path(output) / run_id
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=False)
    series = {"rain": {}, "marine": {}}
    manifest = {
        "schema_version": 1, "run_id": run_id, "start_date_utc": start.isoformat(),
        "end_date_utc": end.isoformat(), "status": "running", "requests": [],
        "rain_source": rain_source, "tide_source": tide_source,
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
    if rain_source in gee_rain.PROVIDERS:
        spec = gee_rain.DATASETS[rain_source]
        manifest["sources"]["rain"] = spec["collection"]
        manifest["rain_variable"] = spec["band"]
        manifest["rain_native_step_minutes"] = spec["step_minutes"]
        manifest["attribution"] = "JAXA GSMaP" if rain_source == "gee-gsmap" else "NASA GPM IMERG"
        if tide_source == "open-meteo":
            manifest["attribution"] += "; Open-Meteo; MeteoFrance SMOC / Copernicus Marine Service"
        manifest["docs"][0] = spec["catalog_url"]
        manifest["notes"] = [note for note in manifest["notes"] if not note.startswith("Historical model")]
        manifest["notes"].extend([
            "Satellite precipitation estimates are historical inputs, not future rain forecasts.",
            "Native mm/h rates are integrated over each preceding UTC hour; all native intervals must be present.",
            "rain_mm is left blank because this adapter does not infer a liquid-only precipitation phase.",
            "GEE products may be revised; raw responses preserve the retrieved version, not an as-issued replay.",
        ])
        value_columns = ("precipitation_mm", "sea_level_height_msl_m")
    if location_metadata is not None:
        manifest["location"] = location_metadata
    if phu_an_csv:
        value_columns = (*value_columns[:-1], "phu_an_level_m")
        manifest["sources"].pop("marine")
        manifest["sources"]["phu_an"] = "KTTV Nam Bo / Phu An observed tidal extrema"
        manifest["docs"] = [url for url in manifest["docs"] if "marine-weather" not in url]
        manifest["attribution"] = (
            ("Open-Meteo; ECMWF IFS" if rain_source == "open-meteo" else manifest["attribution"])
            + "; KTTV Nam Bo / Phu An"
        )
        manifest["vertical_datum"] = "station_datum_unspecified_in_bulletin"
        manifest["phu_an_input"] = {"path": str(Path(phu_an_csv).resolve()),
                                   "sha256": hashlib.sha256(Path(phu_an_csv).read_bytes()).hexdigest()}
        manifest["notes"] = [note for note in manifest["notes"] if not note.startswith("Historical model")]
        manifest["notes"].extend([
            "Phu An values are published observed tidal extrema.",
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
    if harmonic is not None:
        value_columns = (*value_columns[:-1], "tide_level_m")
        manifest["sources"].pop("marine")
        manifest["sources"]["tide"] = "UTide station harmonic reconstruction"
        manifest["vertical_datum"] = harmonic.metadata["vertical_datum"]
        manifest["tide_model"] = harmonic.metadata
        manifest["docs"] = [url for url in manifest["docs"] if "marine-weather" not in url]
        manifest["docs"].append("https://github.com/wesleybowman/UTide")
        manifest["attribution"] = (
            ("Open-Meteo; ECMWF IFS" if rain_source == "open-meteo" else manifest["attribution"])
            + "; UTide; " + harmonic.metadata["station"]
        )
        manifest["notes"].append(
            "tide_level_m is astronomical reconstruction in the declared station datum, not observed water level or global MSL; storm surge and river-flow residuals are not predicted."
        )
        (raw_dir / "tide_model.json").write_bytes(Path(tide_model).read_bytes())
    write_json(run_dir / "manifest.json", manifest)
    for first, last in date_chunks(start, end, chunk_days):
        for source, lat, lon in (("rain", latitude, longitude),
                                 ("marine", marine_latitude, marine_longitude)):
            if source == "marine" and tide_source != "open-meteo":
                continue
            if source == "rain" and rain_source in gee_rain.PROVIDERS:
                entry = {"source": "rain", "provider": rain_source,
                         "collection": spec["collection"], "band": spec["band"],
                         "requested_latitude": lat, "requested_longitude": lon, "status": "error"}
                beginning = datetime.combine(first, datetime.min.time(), tzinfo=timezone.utc)
                stop = datetime.combine(last + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
                try:
                    payload = (gee_fetcher or gee_rain.fetch_rain)(
                        lat, lon, beginning - timedelta(hours=1), stop - timedelta(hours=1),
                        provider=rain_source, project=gee_project, chunk_days=chunk_days)
                    entry["retrieved_at"] = payload.get("retrieved_at", datetime.now(timezone.utc).isoformat())
                    filename = f"rain_{first}_{last}.json"
                    write_json(raw_dir / filename, payload)
                    entry["raw_file"] = f"raw/{filename}"
                    entry["raw_sha256"] = hashlib.sha256((raw_dir / filename).read_bytes()).hexdigest()
                    normalized = gee_rain.normalize(payload, provider=rain_source)
                    current = beginning
                    while current < stop:
                        amount, method = gee_rain.rainfall_at(normalized, current, 1)
                        series["rain"][current] = {"precipitation_mm": amount, "rain_method": method}
                        current += timedelta(hours=1)
                    entry["rows"] = len(normalized)
                    entry["status"] = "ok"
                except (ValueError, OSError, KeyError, TypeError) as exc:
                    entry["error"] = str(exc)
                manifest["requests"].append(entry)
                write_json(run_dir / "manifest.json", manifest)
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
            except (ValueError, OSError, KeyError, TypeError) as exc:
                entry["error"] = str(exc)
            manifest["requests"].append(entry)
            write_json(run_dir / "manifest.json", manifest)
    rows = build_rows(start, end, series["rain"], series["marine"], station_index)
    if rain_source in gee_rain.PROVIDERS:
        for row in rows:
            row.setdefault("rain_method", "RAIN_SOURCE_UNAVAILABLE")
    if harmonic is not None:
        entry = {"source": "tide", "provider": "harmonic", "status": "error",
                 "raw_file": "raw/tide_model.json", "model_sha256": harmonic.source_key}
        levels = [None] * len(rows)
        try:
            levels = harmonic.predict([row["time_utc"] for row in rows])
            if len(levels) != len(rows) or any(
                value is None or isinstance(value, bool) or not math.isfinite(value) for value in levels
            ):
                raise DataError("Harmonic model returned incomplete or invalid levels")
            entry.update(status="ok", rows=len(levels))
        except (ValueError, OSError, KeyError, TypeError) as exc:
            entry["error"] = str(exc)
            levels = [None] * len(rows)
        manifest["requests"].append(entry)
        for row, level in zip(rows, levels):
            row.update(tide_level_m=level, tide_station=harmonic.metadata["station"],
                       tide_vertical_datum=harmonic.metadata["vertical_datum"],
                       tide_method=harmonic.metadata["method"],
                       tide_status="harmonic_prediction" if level is not None else "missing")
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
