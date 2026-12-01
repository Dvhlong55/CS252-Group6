"""Real-world data ingestion pipelines (RSS crawler & background scheduler)."""

from .rss_crawler import (
    DEFAULT_RSS_FEEDS,
    crawl_and_ingest,
    is_binh_thanh_flood_candidate,
    parse_rss_xml,
)
from .scheduler import BackgroundIngestionScheduler

__all__ = [
    "DEFAULT_RSS_FEEDS",
    "BackgroundIngestionScheduler",
    "crawl_and_ingest",
    "is_binh_thanh_flood_candidate",
    "parse_rss_xml",
]
