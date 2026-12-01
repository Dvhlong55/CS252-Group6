"""Real Vietnamese RSS flood news crawler & M6 hazard ingestion pipeline."""

from __future__ import annotations

import hashlib
import logging
import re
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.request import Request, urlopen

from smartroute.crowd_consensus.filter import HazardReport

logger = logging.getLogger(__name__)

DEFAULT_RSS_FEEDS: tuple[tuple[str, str], ...] = (
    ("VnExpress", "https://vnexpress.net/rss/thoi-su.rss"),
    ("Tuổi Trẻ Online", "https://tuoitre.vn/rss/thoi-su.rss"),
    ("Thanh Niên", "https://thanhnien.vn/rss/thoi-su.rss"),
)

FLOOD_KEYWORDS = (
    "ngập",
    "triều cường",
    "ngập úng",
    "ngập sâu",
    "mưa lớn",
    "nước dâng",
    "chết máy",
    "lụt",
)

BINH_THANH_KEYWORDS = (
    "bình thạnh",
    "ung văn khiêm",
    "nguyễn hữu cảnh",
    "nguyễn gia trí",
    "đường d2",
    "đường d5",
    "ngô tất tố",
    "bình quới",
    "thanh đa",
    "bùi đình túy",
    "nguyễn xí",
    "hàng xanh",
    "bình triệu",
    "xô viết nghệ tĩnh",
    "điện biên phủ",
    "đinh bộ lĩnh",
    "bạch đằng",
    "quốc lộ 13",
    "tp.hcm",
    "tphcm",
)


def _strip_html(raw: str) -> str:
    return re.sub(r"<[^>]+>", " ", raw or "").strip()


def _parse_pub_epoch(pub_date_str: str) -> float | None:
    clean = (pub_date_str or "").strip()
    if not clean:
        return None
    try:
        dt = parsedate_to_datetime(clean)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(clean.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return None


def parse_rss_xml(xml_bytes: bytes, source_name: str) -> list[dict[str, Any]]:
    """Parse standard RSS 2.0 or Atom XML bytes into normalized article dictionaries."""
    items: list[dict[str, Any]] = []
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        logger.warning("Failed to parse RSS XML from %s: %s", source_name, exc)
        return items

    # RSS 2.0 <channel><item>
    for item in root.findall(".//item"):
        title = _strip_html(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        desc = _strip_html(item.findtext("description") or "")
        guid = (item.findtext("guid") or link or title).strip()
        pub_raw = (item.findtext("pubDate") or "").strip()
        if not title:
            continue
        stable_guid = hashlib.sha256(f"{source_name}:{guid}".encode()).hexdigest()[:32]
        items.append(
            {
                "source_name": source_name,
                "guid": stable_guid,
                "url": link,
                "title": title,
                "description": desc,
                "published_at": pub_raw,
                "published_epoch": _parse_pub_epoch(pub_raw),
            }
        )
    return items


def fetch_rss_feed(
    source_name: str,
    url: str,
    *,
    timeout: float = 12.0,
    opener: Callable[..., Any] = urlopen,
) -> list[dict[str, Any]]:
    req = Request(url, headers={"User-Agent": "SmartRoute/2.0 (Binh Thanh Flood Monitor)"})
    with opener(req, timeout=timeout) as resp:
        raw = resp.read(2_000_000)
    return parse_rss_xml(raw, source_name)


_NEGATION_KEYWORDS = (
    "hết ngập",
    "đã rút",
    "nước đã rút",
    "nước rút hết",
    "khô ráo",
    "không còn ngập",
    "hết ùn tắc",
)

_OTHER_PROVINCE_KEYWORDS = (
    "hà nội",
    "đà nẵng",
    "huế",
    "cần thơ",
    "hải phòng",
    "nghệ an",
    "hà tĩnh",
    "quảng bình",
    "quảng trị",
    "quảng nam",
    "quảng ngãi",
    "bình định",
    "phú yên",
    "khánh hòa",
    "nha trang",
    "đà lạt",
    "lâm đồng",
    "bình dương",
    "đồng nai",
    "biên hòa",
)


def is_binh_thanh_flood_candidate(title: str, description: str) -> bool:
    combined = f"{title} {description}".lower()
    if any(k in combined for k in _NEGATION_KEYWORDS):
        return False
    has_flood = any(k in combined for k in FLOOD_KEYWORDS)
    has_area = any(k in combined for k in BINH_THANH_KEYWORDS)
    if not (has_flood and has_area):
        return False
    if any(k in combined for k in _OTHER_PROVINCE_KEYWORDS) and not any(
        h in combined for h in ("tp.hcm", "tphcm", "hồ chí minh", "bình thạnh", "hàng xanh", "nguyễn hữu cảnh")
    ):
        return False
    return True


def crawl_and_ingest(
    resources: Any,
    *,
    feeds: tuple[tuple[str, str], ...] = DEFAULT_RSS_FEEDS,
    opener: Callable[..., Any] = urlopen,
    now_epoch: float | None = None,
    max_article_age_s: float = 3.0 * 3600.0,
    min_publish_confidence: float = 0.80,
) -> dict[str, Any]:
    """Crawl configured RSS feeds, extract Binh Thanh flood events, persist to DB & prod overlay."""
    now = now_epoch if now_epoch is not None else time.time()
    fetched_total = 0
    matched_total = 0
    published_total = 0
    errors: list[str] = []

    for source_name, url in feeds:
        try:
            articles = fetch_rss_feed(source_name, url, opener=opener)
        except Exception as exc:
            errors.append(f"{source_name}: {exc}")
            continue

        fetched_total += len(articles)
        for art in articles:
            title = art["title"]
            desc = art.get("description", "")
            if not is_binh_thanh_flood_candidate(title, desc):
                continue

            combined_text = f"{title}. {desc}".strip()
            parsed = resources.parse_hazard_text(combined_text)
            if parsed.get("ignored"):
                resources.rss_repo.upsert_article(
                    {
                        "source_name": source_name,
                        "guid": art["guid"],
                        "url": art["url"],
                        "title": title,
                        "published_at": art["published_at"],
                        "fetched_at_epoch": now,
                        "confidence": 0.0,
                        "status": "ignored",
                    }
                )
                continue

            conf = float(parsed["confidence"])
            pub_epoch = art.get("published_epoch")
            is_fresh = pub_epoch is None or (0.0 <= (now - pub_epoch) <= max_article_age_s)
            should_publish = (
                parsed["hazard_type"] == "FLOOD"
                and conf >= min_publish_confidence
                and is_fresh
            )
            status = "published" if should_publish else "matched"
            matched_total += 1

            already_published = False
            try:
                existing_articles = resources.rss_repo.list_articles(limit=500)
                already_published = any(
                    a.get("guid") == art["guid"] and a.get("status") == "published"
                    for a in existing_articles
                )
            except Exception:
                already_published = False

            resources.rss_repo.upsert_article(
                {
                    "source_name": source_name,
                    "guid": art["guid"],
                    "url": art["url"],
                    "title": title,
                    "published_at": art["published_at"],
                    "fetched_at_epoch": now,
                    "parsed_street": parsed["street"],
                    "parsed_hazard_type": parsed["hazard_type"],
                    "parsed_depth_m": parsed["depth_m"],
                    "latitude": parsed["latitude"],
                    "longitude": parsed["longitude"],
                    "confidence": conf,
                    "status": "published" if (should_publish or already_published) else status,
                }
            )

            if should_publish and not already_published:
                rep = HazardReport(
                    street=parsed["street"],
                    depth_m=parsed["depth_m"],
                    severity=parsed["severity"],
                    timestamp=pub_epoch if (pub_epoch is not None and pub_epoch <= now) else now,
                    latitude=parsed["latitude"],
                    longitude=parsed["longitude"],
                    confidence=min(0.95, conf),
                    is_official_bulletin=True,
                    edge_ids=parsed.get("edge_ids", []),
                    hazard_type="FLOOD",
                    reporter_id=f"rss:{art['guid']}",
                )
                resources.hazards.ingest_report(
                    rep,
                    environment="prod",
                    reporter_id=f"rss:{art['guid']}",
                    source_type="rss",
                    raw_text=f"[{source_name}] {title}",
                    require_distinct_reporters=False,
                )
                published_total += 1

    return {
        "fetched_total": fetched_total,
        "matched_total": matched_total,
        "published_total": published_total,
        "errors": errors,
        "ran_at_epoch": now,
    }
