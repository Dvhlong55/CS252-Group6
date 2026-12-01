"""Lightweight background ingestion scheduler for live weather, KTTV tide, RSS news, and TTL cleanup."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Any

from .rss_crawler import crawl_and_ingest

logger = logging.getLogger(__name__)


class BackgroundIngestionScheduler:
    """Daemon thread periodically refreshing real-world data feeds into SQLite."""

    def __init__(
        self,
        resources: Any,
        *,
        weather_interval_s: float = 900.0,
        rss_interval_s: float = 600.0,
        cleanup_interval_s: float = 300.0,
    ) -> None:
        self.resources = resources
        self.weather_interval_s = weather_interval_s
        self.rss_interval_s = rss_interval_s
        self.cleanup_interval_s = cleanup_interval_s

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self.last_weather_run: float | None = None
        self.last_rss_run: float | None = None
        self.last_cleanup_run: float | None = None
        self.last_rss_summary: dict[str, Any] | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        with self._lock:
            if self.is_running:
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_loop,
                name="smartroute-ingestion-scheduler",
                daemon=True,
            )
            self._thread.start()

    def stop(self, timeout: float = 3.0) -> None:
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def run_once(self, *, include_rss: bool = True, include_weather: bool = True) -> dict[str, Any]:
        """Run one synchronous ingestion pass (also callable on demand from Dev/Admin API)."""
        with self._lock:
            now = time.time()
            purged = 0
            try:
                purged = self.resources.hazards.purge_expired(now)
                self.last_cleanup_run = now
            except Exception as exc:
                self.last_cleanup_run = now
                logger.warning("Cleanup failed: %s", exc)

            weather_status = "skipped"
            if include_weather:
                if self.resources.settings.allow_live_network:
                    try:
                        now_vn = datetime.now(timezone.utc)
                        _, _, meta = self.resources.resolve_production_hydrology(now_vn, force_refresh=True)
                        weather_status = str(meta.get("freshness", "UNKNOWN"))
                    except Exception as exc:
                        weather_status = f"error: {exc}"
                self.last_weather_run = now

            rss_summary: dict[str, Any] | None = None
            if include_rss:
                if self.resources.settings.allow_live_network:
                    try:
                        rss_summary = crawl_and_ingest(self.resources, now_epoch=now)
                        self.last_rss_summary = rss_summary
                    except Exception as exc:
                        rss_summary = {"error": str(exc)}
                self.last_rss_run = now

            return {
                "purged_expired": purged,
                "weather_status": weather_status,
                "rss_summary": rss_summary,
                "ran_at_epoch": now,
            }

    def status_dict(self) -> dict[str, Any]:
        return {
            "running": self.is_running,
            "last_weather_run": self.last_weather_run,
            "last_rss_run": self.last_rss_run,
            "last_cleanup_run": self.last_cleanup_run,
            "last_rss_summary": self.last_rss_summary,
        }

    def _run_loop(self) -> None:
        # Stagger initial startup slightly so server becomes ready immediately
        if self._stop_event.wait(3.0):
            return
        while not self._stop_event.is_set():
            now = time.time()
            need_cleanup = self.last_cleanup_run is None or (now - self.last_cleanup_run) >= self.cleanup_interval_s
            need_weather = self.last_weather_run is None or (now - self.last_weather_run) >= self.weather_interval_s
            need_rss = self.last_rss_run is None or (now - self.last_rss_run) >= self.rss_interval_s
            if need_cleanup or need_weather or need_rss:
                self.run_once(include_rss=need_rss, include_weather=need_weather)
            self._stop_event.wait(15.0)
