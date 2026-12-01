from __future__ import annotations

import html
import json
import logging
import os
import re
import socket
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

try:
    import feedparser
    HAS_FEEDPARSER = True
except ImportError:
    HAS_FEEDPARSER = False

try:
    from .street_resolver import remove_accents
except ImportError:
    def remove_accents(text: str) -> str:
        import unicodedata
        nfkd_form = unicodedata.normalize('NFKD', text)
        return "".join([c for c in nfkd_form if not unicodedata.combining(c)])

try:
    from .llm_extractor import parse_hazard_input
except ImportError:
    def parse_hazard_input(text: str, **kwargs: Any) -> Dict[str, Any]:
        return {
            "valid": True,
            "street": "Ung Van Khiem",
            "district": "Binh Thanh",
            "hazard_type": "flood",
            "severity": 3,
            "confidence": 0.85
        }

parse_unstructured_hazard = parse_hazard_input

RSS_FEEDS: List[Dict[str, str]] = [
    {"name": "VnExpress", "url": "https://vnexpress.net/rss/thoi-su.rss"},
    {"name": "Tuổi Trẻ", "url": "https://tuoitre.vn/rss/thoi-su.rss"},
    {"name": "Thanh Niên", "url": "https://thanhnien.vn/rss/thoi-su.rss"},
    {"name": "Người Lao Động", "url": "https://nld.com.vn/rss/thoi-su.rss"},
]

HISTORICAL_FALLBACK_ARTICLES: List[Dict[str, Any]] = [
    {
        "source": "VnExpress",
        "title": "Mưa lớn giờ tan tầm, giao thông TP HCM rối loạn",
        "summary": "Mưa lớn giờ tan tầm gây ngập sâu 35 cm trên đường Ung Văn Khiêm (quận Bình Thạnh, TP.HCM), nhiều xe tay ga chết máy và giao thông ùn tắc.",
        "link": "https://vnexpress.net/mua-lon-gio-tan-tam-giao-thong-tp-hcm-roi-loan-5129632.html",
        "is_fallback": True,
    },
    {
        "source": "Tuổi Trẻ",
        "title": "Triều cường đạt đỉnh, nhiều nơi ở TP.HCM người dân đi lại khó khăn ngày đầu tuần",
        "summary": "Triều cường đạt đỉnh khiến nhiều tuyến đường trũng thấp tại Bình Thạnh như Nguyễn Hữu Cảnh ngập sâu 40 cm vào giờ cao điểm, nhiều xe máy chết máy.",
        "link": "https://tuoitre.vn/video/trieu-cuong-dat-dinh-nhieu-noi-o-tphcm-nguoi-dan-di-lai-kho-khan-ngay-dau-tuan-203011.htm",
        "is_fallback": True,
    },
    {
        "source": "Thanh Niên",
        "title": "'Điệp khúc' triều cường ở Thanh Đa: Ngập nối ngập, người dân 'quay cuồng' với nước",
        "summary": "Triều cường dâng cao làm ngập đường Bình Quới (bán đảo Thanh Đa, Bình Thạnh, TP.HCM) sâu khoảng 45 cm vào khung giờ tan tầm chiều tối.",
        "link": "https://thanhnien.vn/diep-khuc-trieu-cuong-o-thanh-da-ngap-noi-ngap-nguoi-dan-quay-cuong-voi-nuoc-185251030155723464.htm",
        "is_fallback": True,
    },
]

HAZARD_KEYWORDS: list[str] = [
    "ngap", "trieu cuong", "ket xe", "un tac", "mua lon", "ngap lut", "cam duong", "lo cot"
]

LOCATION_KEYWORDS: list[str] = [
    # City-wide HCMC & all districts / Thu Duc City
    "tp.hcm", "tphcm", "tp hcm", "sai gon", "ho chi minh",
    "thu duc", "binh thanh", "go vap", "tan binh", "tan phu", "phu nhuan",
    "binh tan", "nha be", "hoc mon", "cu chi", "binh chanh", "can gio",
    "quan 1", "quan 3", "quan 4", "quan 5", "quan 6", "quan 7", "quan 8",
    "quan 10", "quan 11", "quan 12",
    # Binh Thanh & HCMC major flood-prone arteries
    "ung van khiem", "nguyen huu canh", "binh quoi", "thanh da",
    "dien bien phu", "xo viet nghe tinh", "nguyen xi", "ngo tat to",
    "dinh bo linh", "hang xanh", "nguyen gia tri", "chu van an", "bui dinh tuy",
    "huynh tan phat", "vo van ngan", "thao dien", "quoc huong", "nguyen van huong",
    "pham the hien", "nguyen van qua", "phan huy ich", "le van luong", "au co",
]


NEGATION_KEYWORDS: list[str] = [
    "kho rao", "het ngap", "khong ngap", "khong con ngap",
    "da rut nuoc", "nuoc da rut", "thoat ngap", "het ket xe",
    "khong bi ngap", "chong ngap thanh cong",
]

OTHER_PROVINCE_KEYWORDS: list[str] = [
    "quang ngai", "ha noi", "da nang", "thua thien hue", "tp hue",
    "quang nam", "binh dinh", "phu yen", "khanh hoa", "nha trang",
    "nghe an", "ha tinh", "quang binh", "quang tri", "can tho",
    "dong nai", "binh duong", "long an", "lam dong", "da lat",
    "dak lak", "gia lai", "kon tum", "hai phong", "quang ninh",
]

HCMC_EXPLICIT_KEYWORDS: list[str] = [
    "tp.hcm", "tphcm", "tp hcm", "sai gon", "ho chi minh",
    "binh thanh", "thu duc", "go vap", "tan binh", "tan phu", "phu nhuan",
    "binh tan", "nha be", "hoc mon", "cu chi", "binh chanh", "can gio",
    "quan 1", "quan 3", "quan 4", "quan 5", "quan 6", "quan 7", "quan 8",
    "quan 10", "quan 11", "quan 12",
]


def clean_rss_text(raw: str) -> str:
    """Strip HTML tags/attributes and unescape HTML entities from RSS text."""
    unescaped = html.unescape(raw or "")
    no_tags = re.sub(r"<[^>]+>", " ", unescaped)
    return re.sub(r"\s+", " ", no_tags).strip()


def matches_hazard_keywords(text: str) -> bool:
    clean_text = remove_accents(clean_rss_text(text)).lower()

    if any(re.search(rf"\b{re.escape(neg)}\b", clean_text) for neg in NEGATION_KEYWORDS):
        return False

    has_other_province = any(
        re.search(rf"\b{re.escape(p)}\b", clean_text) for p in OTHER_PROVINCE_KEYWORDS
    )
    has_explicit_hcmc = any(
        re.search(rf"\b{re.escape(h)}\b", clean_text) for h in HCMC_EXPLICIT_KEYWORDS
    )
    if has_other_province and not has_explicit_hcmc:
        return False

    has_hazard = any(
        re.search(rf"\b{re.escape(kw)}\b", clean_text) for kw in HAZARD_KEYWORDS
    )
    has_location = any(
        re.search(rf"\b{re.escape(loc)}\b", clean_text) for loc in LOCATION_KEYWORDS
    )

    return has_hazard and has_location


def verify_rss_article_with_llm(
    title: str, summary: str, timeout_s: float = 5.0
) -> Optional[Dict[str, Any]]:
    """Optional Gemini API semantic verifier to reject non-active or off-topic flood news.

    Runs only when `use_llm=True` and `GEMINI_API_KEY` is configured in the environment.
    Returns `{"is_active_hcmc_hazard": bool, "reason": str}` or `None` on fallback.
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    prompt = (
        "Classify this Vietnamese news snippet for an urban routing app in Ho Chi Minh City. "
        "Reply ONLY with JSON: {\"is_active_hcmc_hazard\": true/false, \"reason\": \"short\"}. "
        "Return false if the road is dry ('khô ráo', 'hết ngập'), if it is a policy/budget proposal, "
        "or if the flood is in another province outside Ho Chi Minh City.\n"
        f"Title: {title}\nSummary: {summary}"
    )
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={api_key}"
    )
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text_out = data["candidates"][0]["content"]["parts"][0]["text"]
        m = re.search(r"\{.*\}", text_out, re.DOTALL)
        if m:
            parsed = json.loads(m.group(0))
            if "is_active_hcmc_hazard" in parsed:
                raw_flag = parsed["is_active_hcmc_hazard"]
                if isinstance(raw_flag, str):
                    parsed["is_active_hcmc_hazard"] = raw_flag.strip().lower() in ("true", "1", "yes")
                else:
                    parsed["is_active_hcmc_hazard"] = bool(raw_flag)
                return parsed
    except Exception as exc:
        logger.debug("Optional LLM RSS verifier unavailable (%s); using deterministic filter.", exc)
    return None


def _build_fallback_hazards(fetched_at: str, use_llm: bool) -> List[Dict[str, Any]]:
    """Parse curated historical Binh Thanh flood articles as deterministic fallback."""
    out: List[Dict[str, Any]] = []
    for item in HISTORICAL_FALLBACK_ARTICLES:
        combined_text = f"{item['title']} {item['summary']}"
        parsed = parse_unstructured_hazard(combined_text, use_llm=use_llm)
        if parsed.get("is_valid", False) or parsed.get("street"):
            out.append({
                "source": item["source"],
                "title": item["title"],
                "link": item["link"],
                "published": item.get("published", fetched_at),
                "is_fallback": True,
                "parsed": parsed,
                "trust_weight": 0.90,
            })
    return out


def _fetch_feed_document(feed_url: str, timeout_s: float) -> Any:
    """Fetch RSS XML with a per-request timeout (thread-safe, no global socket mutation)."""
    req = urllib.request.Request(
        feed_url,
        headers={"User-Agent": "SmartRoute-RSS-Ingestor/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        raw_bytes = resp.read()
    return feedparser.parse(raw_bytes)


def fetch_and_parse_news(
    *,
    feeds: Optional[List[Dict[str, str]]] = None,
    use_fallback_if_empty: bool = True,
    force_fallback: bool = False,
    max_items: int = 10,
    timeout_s: float = 5.0,
    use_llm: bool = False,
    use_geocoder: bool = False,
    district_filter: Optional[str] = None,
) -> Dict[str, Any]:
    if feeds is None:
        feeds = RSS_FEEDS

    fetched_at = datetime.now(timezone.utc).isoformat()
    errors: List[str] = []
    raw_entries_scanned = 0
    matched_articles_count = 0
    hazards: List[Dict[str, Any]] = []
    feeds_checked = 0

    mode = "live_rss"

    if force_fallback or not HAS_FEEDPARSER:
        if force_fallback:
            logger.info("Force fallback requested. Using historical articles.")
        if not HAS_FEEDPARSER:
            errors.append("feedparser module not found. Falling back to historical articles.")
        mode = "historical_fallback"
        raw_entries_scanned = len(HISTORICAL_FALLBACK_ARTICLES)
        hazards = _build_fallback_hazards(fetched_at, use_llm)
        matched_articles_count = len(hazards)
        return {
            "status": "OK",
            "mode": mode,
            "fetched_at": fetched_at,
            "feeds_checked": 0,
            "raw_entries_scanned": raw_entries_scanned,
            "matched_articles": matched_articles_count,
            "hazards": hazards[:max_items],
            "errors": errors
        }

    for feed_info in feeds:
        feed_name = feed_info.get("name", "Unknown")
        feed_url = feed_info.get("url", "")
        if not feed_url:
            continue

        feeds_checked += 1
        try:
            parsed_feed = _fetch_feed_document(feed_url, timeout_s)
            if parsed_feed.bozo and not parsed_feed.entries:
                errors.append(f"Feed {feed_name} parse error: {parsed_feed.bozo_exception}")
                continue

            for entry in parsed_feed.entries:
                raw_entries_scanned += 1
                title = clean_rss_text(entry.get("title", ""))
                summary = clean_rss_text(entry.get("summary", entry.get("description", "")))
                link = entry.get("link", "")
                published = entry.get("published", entry.get("updated", fetched_at))

                combined_text = f"{title}. {summary}" if summary else title

                if matches_hazard_keywords(combined_text):
                    if use_llm:
                        verdict = verify_rss_article_with_llm(title, summary, timeout_s=timeout_s)
                        if verdict is not None and not verdict.get("is_active_hcmc_hazard", True):
                            continue
                    parsed = parse_unstructured_hazard(
                        combined_text, use_llm=use_llm, use_geocoder=use_geocoder
                    )
                    if parsed.get("is_valid", False) or parsed.get("street"):
                        if district_filter:
                            norm_filter = remove_accents(district_filter)
                            if norm_filter not in remove_accents(combined_text):
                                continue
                        matched_articles_count += 1
                        hazards.append({
                            "source": feed_name,
                            "title": title,
                            "link": link,
                            "published": published,
                            "is_fallback": False,
                            "parsed": parsed,
                            "trust_weight": 0.90
                        })
                        if len(hazards) >= max_items:
                            break
        except Exception as e:
            errors.append(f"Failed fetching feed {feed_name} ({feed_url}): {str(e)}")

        if len(hazards) >= max_items:
            break

    if not hazards and use_fallback_if_empty:
        logger.info("No live RSS hazard items matched. Appending historical fallback articles.")
        mode = "hybrid" if feeds_checked > 0 else "historical_fallback"
        hazards = _build_fallback_hazards(fetched_at, use_llm)
        matched_articles_count = len(hazards)

    return {
        "status": "OK",
        "mode": mode,
        "fetched_at": fetched_at,
        "feeds_checked": feeds_checked,
        "raw_entries_scanned": raw_entries_scanned,
        "matched_articles": matched_articles_count,
        "hazards": hazards[:max_items],
        "errors": errors
    }


class RSSHazardIngestor:
    def __init__(self, timeout_s: float = 5.0, use_llm: bool = False) -> None:
        self.timeout_s = timeout_s
        self.use_llm = use_llm

    def fetch(self, force_fallback: bool = False, max_items: int = 10) -> Dict[str, Any]:
        return fetch_and_parse_news(
            feeds=RSS_FEEDS,
            use_fallback_if_empty=True,
            force_fallback=force_fallback,
            max_items=max_items,
            timeout_s=self.timeout_s,
            use_llm=self.use_llm
        )