"""Import Phu An observed/forecast tidal extrema from KTTV Nam Bo bulletins."""

import argparse
import csv
import hashlib
import json
import math
import re
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from uuid import uuid4

from .open_meteo import DataError

LOCAL = timezone(timedelta(hours=7))
CATEGORY = "https://kttvnb.vn/index.php/thong-tin-kttv/thuy-van"
FIELDS = ["station", "kind", "event_type", "slot", "reported_date_local", "time_local", "time_utc",
          "water_level_m", "value_status", "raw_level", "raw_time", "issued_at", "bulletin_date",
          "vertical_datum", "source_url", "retrieved_at", "source_sha256"]


def clean(value):
    return " ".join(unicodedata.normalize("NFC", value or "").split())


def source_url(url, allow_http=False):
    parsed = urlsplit(url)
    if parsed.hostname not in ("kttvnb.vn", "www.kttvnb.vn") or parsed.scheme not in ("http", "https"):
        raise DataError("Only public kttvnb.vn URLs are supported")
    if parsed.username or parsed.password or parsed.port:
        raise DataError("Unexpected credentials or port in source URL")
    return urlunsplit(("http" if allow_http else "https", "kttvnb.vn", parsed.path, parsed.query, ""))


def download(url, *, allow_http=False, timeout=30):
    url = source_url(url, allow_http)
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "CS252-Group6/0.1"}), timeout=timeout) as result:
                final_url = result.url
                source_url(final_url, allow_http)
                if not allow_http and urlsplit(final_url).scheme != "https":
                    raise DataError("Source redirected to HTTP; use --allow-http explicitly")
                data = result.read(10_000_001)
                if len(data) > 10_000_000:
                    raise DataError("Source exceeds the 10 MB download limit")
                return data, final_url
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise DataError(f"HTTP {exc.code} for {url}") from exc
        except (URLError, TimeoutError) as exc:
            if "CERTIFICATE_VERIFY_FAILED" in str(exc):
                raise DataError("KTTV TLS certificate validation failed. The public HTTP version "
                                "can be selected explicitly with --allow-http.") from exc
            if attempt == 2:
                raise DataError(f"Cannot download {url}: {exc}") from exc
        time.sleep(2 ** attempt)


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)


def links_from(data, base):
    parser = Links()
    parser.feed(data.decode("utf-8"))
    return list(dict.fromkeys(urljoin(base, link) for link in parser.links))


def discover_latest(limit=3, *, allow_http=False):
    """Bounded discovery from the current hydrology category, not a full archive crawl."""
    if not 1 <= limit <= 8:
        raise ValueError("max-bulletins must be between 1 and 8")
    body, url = download(CATEGORY, allow_http=allow_http)
    articles = [link for link in links_from(body, url)
                if "ha-n-nga-n-khu-va-c-tp-ha-cha-minh" in link]
    if not articles:
        raise DataError("No short-range HCMC bulletin links found; supply --pdf-url")
    found = []
    for article in articles:
        if len(found) >= limit:
            break
        time.sleep(0.5)
        page, final_url = download(article, allow_http=allow_http)
        for link in links_from(page, final_url):
            if re.search(r"/attachments/article/\d+/HCMC_TVHN_\d{8}\.pdf$", link, re.I):
                canonical = source_url(link, allow_http)
                if canonical not in found:
                    found.append(canonical)
    if not found:
        raise DataError("No daily tide PDF attachments found; supply --pdf-url")
    return found[:limit]


def parse_clock(value):
    value = clean(value)
    if value.lower() in ("", "*", "-", "ct"):
        return None
    match = re.fullmatch(r"(\d{1,2})[.:h](\d{2})", value)
    if not match:
        raise DataError(f"Unsupported tide time: {value!r}")
    hours, minutes = map(int, match.groups())
    if hours > 24 or minutes > 59 or (hours == 24 and minutes != 0):
        raise DataError(f"Invalid tide time: {value!r}")
    return timedelta(hours=hours, minutes=minutes)


def parse_level(value):
    value = clean(value)
    if value.lower() in ("", "*", "-", "ct"):
        return None
    try:
        number = float(value.replace(",", "."))
    except ValueError as exc:
        raise DataError(f"Unsupported water level: {value!r}") from exc
    if not math.isfinite(number):
        raise DataError("Non-finite water level")
    return number


def resolve_day(value, bulletin_day):
    day, month = map(int, value.split("/"))
    candidates = []
    for year in (bulletin_day.year - 1, bulletin_day.year, bulletin_day.year + 1):
        try:
            candidates.append(date(year, month, day))
        except ValueError:
            pass
    if not candidates:
        raise DataError(f"Invalid forecast date: {value}")
    result = min(candidates, key=lambda d: abs((d - bulletin_day).days))
    if not 0 <= (result - bulletin_day).days <= 10:
        raise DataError("Forecast date is outside the daily bulletin horizon")
    return result


STATION_NAME_MAP = {
    "Phú An": "Phu An",
    "Nhà Bè": "Nha Be",
    "Thủ Dầu Một": "Thu Dau Mot",
    "Biên Hòa": "Bien Hoa",
    "Vũng Tàu": "Vung Tau",
    "Tân An": "Tan An",
    "Bến Lức": "Ben Luc",
    "Gò Dầu Hạ": "Go Dau Ha",
    "Dầu Tiếng": "Dau Tieng",
}


def parse_tables(text, tables, url, retrieved_at, digest, *, stations=None):
    """Parse explicitly headed 10-column observed/forecast tables.

    By default (``stations=None``), parses only Phú An (requiring both observed
    and forecast rows). Pass ``stations=("Nhà Bè",)`` or ``stations="all"`` to
    extract additional HCMC basin stations from the same KTTV Nam Bo bulletin.
    """
    text = unicodedata.normalize("NFC", text)
    publication = re.search(r"Tin phát lúc:\s*(\d{1,2})[:h](\d{2})\s*giờ ngày\s*(\d{1,2})"
                            r"\s*tháng\s*(\d{1,2})\s*năm\s*(\d{4})", text, re.I)
    if not publication:
        raise DataError("Cannot locate bulletin issue timestamp")
    hour, minute, day, month, year = map(int, publication.groups())
    issued = datetime(year, month, day, hour, minute, tzinfo=LOCAL)

    default_single = stations is None
    if default_single:
        allowed_vn = {"Phú An"}
    elif stations == "all":
        allowed_vn = set(STATION_NAME_MAP.keys())
    else:
        rev_map = {v: k for k, v in STATION_NAME_MAP.items()}
        allowed_vn = {rev_map.get(s, s) for s in stations}

    result = []
    observed_rows = 0
    for table in tables:
        mode, observed_day, station = None, None, None
        for raw_row in table:
            cells = [clean(c) for c in raw_row]
            heading = " ".join(cells)
            observed = re.search(r"MỰC NƯỚC (?:THỰC ĐO )?NGÀY\s*(\d{2}/\d{2}/\d{4})\s*\(\s*m\s*\)", heading, re.I)
            if observed:
                mode = "observed"
                observed_day = datetime.strptime(observed[1], "%d/%m/%Y").date()
                if not 0 <= (issued.date() - observed_day).days <= 7:
                    raise DataError("Observed date inconsistent with bulletin date")
                continue
            if re.search(r"MỰC NƯỚC DỰ BÁO\s*\(\s*m\s*\)", heading, re.I):
                mode, station = "forecast", None
                continue
            if not mode or len(cells) != 10:
                continue
            if mode == "observed":
                row_station = cells[0]
                if row_station not in allowed_vn:
                    continue
                if default_single and cells[1] != "Sài Gòn":
                    continue
                canonical_station = STATION_NAME_MAP.get(row_station, row_station)
                event_day = observed_day
                observed_rows += 1
            else:
                if cells[0]:
                    station = cells[0]
                if station not in allowed_vn or not re.fullmatch(r"\d{2}/\d{2}", cells[1]):
                    continue
                canonical_station = STATION_NAME_MAP.get(station, station)
                event_day = resolve_day(cells[1], issued.date())
            for slot in range(4):
                level_raw, time_raw = cells[2 + slot * 2:4 + slot * 2]
                level, clock = parse_level(level_raw), parse_clock(time_raw)
                timestamp = datetime.combine(event_day, datetime.min.time(), tzinfo=LOCAL) + clock if clock is not None else None
                result.append(dict(zip(FIELDS, [
                    canonical_station, mode, "high" if slot < 2 else "low", slot + 1,
                    event_day.isoformat(), timestamp.isoformat() if timestamp else None,
                    timestamp.astimezone(timezone.utc).isoformat() if timestamp else None,
                    level, "available" if level is not None and timestamp is not None else "missing",
                    level_raw, time_raw, issued.isoformat(), issued.date().isoformat(),
                    "station_datum_unspecified_in_bulletin", url, retrieved_at, digest,
                ])))
    if default_single:
        if observed_rows != 1 or not any(row["kind"] == "forecast" for row in result):
            raise DataError("Expected one Phu An observed row and a separate forecast block; format may have changed")
    elif observed_rows < 1:
        raise DataError(f"No observed rows found for requested stations={sorted(allowed_vn)}")
    return result


def parse_pdf(data, url, retrieved_at, *, stations=None):
    try:
        import pdfplumber
    except ImportError as exc:
        raise DataError("Install the PDF dependency: python -m pip install -r requirements.txt") from exc
    if not data.startswith(b"%PDF-"):
        raise DataError("Source is not a PDF")
    with pdfplumber.open(BytesIO(data)) as document:
        text = "\n".join(page.extract_text() or "" for page in document.pages)
        tables = [table for page in document.pages for table in page.extract_tables()]
    return parse_tables(text, tables, url, retrieved_at, hashlib.sha256(data).hexdigest(), stations=stations)


def export_csv(path, rows):
    with Path(path).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def collect_bulletins(urls, output, *, allow_http=False, local_paths=()):
    # Check dependencies before downloading and producing an incomplete run.
    try:
        import pdfplumber  # noqa: F401
    except ImportError as exc:
        raise DataError("Install dependencies: python -m pip install -r requirements.txt") from exc
    urls = list(dict.fromkeys(source_url(url, allow_http) for url in urls))
    sources = urls + list(dict.fromkeys(Path(path).resolve() for path in local_paths))
    if not sources:
        raise DataError("No bulletin URLs or local PDFs supplied")
    run_dir = Path(output) / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid4().hex[:8])
    (run_dir / "raw").mkdir(parents=True)
    manifest = {"source": "KTTV Nam Bo / Phu An", "requests": [],
                "transport": "local" if not urls else "http" if allow_http else "https",
                "status": "running", "notes": ["Discrete tidal extrema, not hourly observations.",
                "Observed and forecast records are kept in separate files; station datum is unspecified."]}
    rows = []
    for index, source in enumerate(sources):
        url = source.as_uri() if isinstance(source, Path) else source
        entry = {"url": url, "status": "error"}
        try:
            if isinstance(source, Path):
                with source.open("rb") as stream:
                    data = stream.read(10_000_001)
                if len(data) > 10_000_000:
                    raise DataError("Source exceeds the 10 MB limit")
                final_url, basename = url, source.name
            else:
                if index:
                    time.sleep(0.5)
                data, final_url = download(url, allow_http=allow_http)
                basename = Path(urlsplit(final_url).path).name
            retrieved = datetime.now(timezone.utc).isoformat()
            filename = f"raw/{index:03d}_{basename}"
            (run_dir / filename).write_bytes(data)
            entry.update(raw_file=filename, retrieved_at=retrieved, resolved_url=final_url,
                         sha256=hashlib.sha256(data).hexdigest())
            parsed = parse_pdf(data, final_url, retrieved)
            rows.extend(parsed)
            entry.update(status="ok", records=len(parsed))
        except (OSError, ValueError) as exc:
            entry["error"] = str(exc)
        manifest["requests"].append(entry)
        (run_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    for kind in ("observed", "forecast"):
        selected = sorted((r for r in rows if r["kind"] == kind), key=lambda r: (r["issued_at"], r["reported_date_local"], r["slot"]))
        export_csv(run_dir / f"phu_an_{kind}.csv", selected)
        manifest[f"{kind}_slots"] = len(selected)
        manifest[f"{kind}_available"] = sum(r["value_status"] == "available" for r in selected)
    manifest["status"] = "complete" if rows and all(r["status"] == "ok" for r in manifest["requests"]) else "partial" if rows else "no_data"
    (run_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return run_dir, manifest


def main():
    parser = argparse.ArgumentParser(description="Download KTTV daily Phu An tide bulletins")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--pdf-url", action="append", help="Daily HCMC_TVHN PDF URL; repeat for multiple dates")
    group.add_argument("--pdf-file", action="append", help="Local daily HCMC_TVHN PDF; repeat for multiple dates")
    group.add_argument("--latest", action="store_true", help="Discover recent daily bulletins on the category page")
    parser.add_argument("--max-bulletins", type=int, default=3, help="Recent bulletins to fetch (1-8)")
    parser.add_argument("--allow-http", action="store_true", help="Use public HTTP explicitly if source HTTPS is unavailable")
    parser.add_argument("--output", default="data/flood/phu_an")
    args = parser.parse_args()
    try:
        urls = discover_latest(args.max_bulletins, allow_http=args.allow_http) if args.latest else args.pdf_url
        directory, summary = collect_bulletins(urls or [], args.output, allow_http=args.allow_http,
                                              local_paths=args.pdf_file or [])
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    print(f"Output: {directory.resolve()}")
    print(f"Status: {summary['status']}")
    for kind in ("observed", "forecast"):
        print(f"{kind}: {summary[kind + '_available']}/{summary[kind + '_slots']} extrema available")
    for entry in summary["requests"]:
        if entry["status"] == "error":
            print(entry["error"])
    return 0 if summary["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
