"""Vehicle Clearance Profiler and User Profile Persistence Engine.

Provides:
- Exact & fuzzy vehicle model matching across ~138 models.
- Standard 4-tier safe clearance thresholds (H_safe).
- User vehicle profile persistence (user_profile.json).
- Unlisted vehicle local outbox queue (unlisted_vehicles_queue.json) for self-learning sync.
"""

from __future__ import annotations

import difflib
import json
import math
import os
import re
import tempfile
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .dataset import VEHICLE_CATALOG

_QUEUE_LOCK = threading.Lock()


def _atomic_write_json(path: Path, payload: Any) -> None:
    """Write JSON atomically via temp file in same directory + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise

# 4 baseline design tiers agreed in course report & cross-module contracts
DEFAULT_TIER_H_SAFE: dict[str, float] = {
    "SCOOTER_AUTO": 0.20,
    "SEDAN": 0.25,
    "MOTORBIKE_MANUAL": 0.30,
    "SUV": 0.50,
}

DEFAULT_PROFILE_FILE = Path("user_profile.json")
DEFAULT_QUEUE_FILE = Path("unlisted_vehicles_queue.json")


def normalize_name(text: str) -> str:
    """Normalize vehicle name for robust matching: lowercase, strip punctuation."""
    text = text.lower().strip()
    return re.sub(r"[^\w\s]", "", text)


@dataclass(frozen=True)
class VehicleProfile:
    """Vehicle clearance profile for route safety pruning."""

    brand: str
    model: str
    tier: str
    h_safe_m: float
    ground_clearance_mm: int
    air_intake_mm: int
    is_custom: bool = False

    @property
    def display_name(self) -> str:
        return f"{self.brand} {self.model}".strip()


class VehicleDatabase:
    """In-memory index of vehicles with exact and fuzzy matching."""

    def __init__(self, catalog: list[dict[str, Any]] | None = None) -> None:
        self._catalog = catalog or VEHICLE_CATALOG
        self._profiles: list[VehicleProfile] = []
        self._lookup: dict[str, VehicleProfile] = {}

        for item in self._catalog:
            prof = VehicleProfile(
                brand=item["brand"],
                model=item["model"],
                tier=item["tier"],
                h_safe_m=float(item["h_safe_m"]),
                ground_clearance_mm=int(item.get("ground_clearance_mm", 150)),
                air_intake_mm=int(item.get("air_intake_mm", 350)),
            )
            self._profiles.append(prof)
            # Index by full name, model only, and normalized keys
            full_key = normalize_name(f"{prof.brand} {prof.model}")
            model_key = normalize_name(prof.model)
            self._lookup[full_key] = prof
            if model_key not in self._lookup:
                self._lookup[model_key] = prof

    @property
    def count(self) -> int:
        return len(self._profiles)

    def search(self, query: str) -> tuple[VehicleProfile | None, list[str]]:
        """Search by query. Returns (matched_profile, list_of_close_suggestions)."""
        key = normalize_name(query)
        if not key:
            return None, []

        # 1. Exact match
        if key in self._lookup:
            return self._lookup[key], []

        # 2. Substring/token match (avoid single generic brand/displacement tokens matching arbitrarily)
        token_hits = [
            prof for name, prof in self._lookup.items()
            if key == name or key in name.split()
        ]
        if len(token_hits) == 1:
            return token_hits[0], []
        if len(token_hits) > 1 and " " in key:
            return token_hits[0], [p.display_name for p in token_hits[:5]]

        # 3. Fuzzy match suggestions
        all_keys = list(self._lookup.keys())
        matches = difflib.get_close_matches(key, all_keys, n=5, cutoff=0.6)
        suggestions = [self._lookup[m].display_name for m in matches]
        # Deduplicate suggestions preserving order
        unique_suggestions = list(dict.fromkeys(suggestions))

        if matches and difflib.SequenceMatcher(None, key, matches[0]).ratio() >= 0.85:
            return self._lookup[matches[0]], unique_suggestions

        return None, unique_suggestions


# Global singleton instance
_GLOBAL_DB = VehicleDatabase()


def get_vehicle_clearance(
    query: str,
    fallback_tier: str = "SCOOTER_AUTO",
    custom_h_safe_m: float | None = None,
    log_if_unlisted: bool = True,
    queue_path: Path | str | None = None,
) -> VehicleProfile:
    """Retrieve vehicle clearance profile by model name, tier, or custom depth.

    If the model is not found, falls back to the specified tier (or custom depth)
    and logs the unknown query into the unlisted vehicles queue for system learning.
    """
    if custom_h_safe_m is not None:
        val = float(custom_h_safe_m)
        if not math.isfinite(val) or val < 0.0:
            raise ValueError(f"Invalid custom_h_safe_m: {custom_h_safe_m!r}")
        clamped = min(1.50, max(0.05, val))
        return VehicleProfile(
            brand="Custom",
            model=query or "Custom Vehicle",
            tier=fallback_tier,
            h_safe_m=clamped,
            ground_clearance_mm=int(clamped * 1000 * 0.7),
            air_intake_mm=int(clamped * 1000),
            is_custom=True,
        )

    # Check database
    matched, _ = _GLOBAL_DB.search(query)
    if matched is not None:
        return matched

    # Check if query is directly one of the 4 agreed tier keywords
    norm_tier = query.strip().upper()
    if norm_tier in DEFAULT_TIER_H_SAFE:
        h_safe = DEFAULT_TIER_H_SAFE[norm_tier]
        return VehicleProfile(
            brand="Standard",
            model=norm_tier,
            tier=norm_tier,
            h_safe_m=h_safe,
            ground_clearance_mm=int(h_safe * 1000 * 0.7),
            air_intake_mm=int(h_safe * 1000),
            is_custom=False,
        )

    # Fallback to tier
    tier_key = fallback_tier.upper()
    h_safe = DEFAULT_TIER_H_SAFE.get(tier_key, 0.20)
    profile = VehicleProfile(
        brand="Generic",
        model=f"{query} ({tier_key})",
        tier=tier_key,
        h_safe_m=h_safe,
        ground_clearance_mm=int(h_safe * 1000 * 0.7),
        air_intake_mm=int(h_safe * 1000),
        is_custom=True,
    )

    if log_if_unlisted and query.strip():
        record_unlisted_vehicle(
            query=query.strip(),
            chosen_tier=tier_key,
            h_safe_m=h_safe,
            queue_path=queue_path,
        )

    return profile


def save_user_vehicle_profile(
    profile: VehicleProfile,
    filepath: Path | str | None = None,
) -> None:
    """Persist user's selected vehicle to JSON for seamless default reuse."""
    path = Path(filepath or DEFAULT_PROFILE_FILE)
    payload = asdict(profile)
    payload["saved_at"] = time.time()
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def load_user_vehicle_profile(
    filepath: Path | str | None = None,
) -> VehicleProfile | None:
    """Load previously saved vehicle profile. Returns None if absent or invalid."""
    path = Path(filepath or DEFAULT_PROFILE_FILE)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return VehicleProfile(
            brand=data.get("brand", "Unknown"),
            model=data.get("model", "Unknown"),
            tier=data.get("tier", "SCOOTER_AUTO"),
            h_safe_m=float(data.get("h_safe_m", 0.20)),
            ground_clearance_mm=int(data.get("ground_clearance_mm", 150)),
            air_intake_mm=int(data.get("air_intake_mm", 300)),
            is_custom=bool(data.get("is_custom", False)),
        )
    except Exception:
        return None


def record_unlisted_vehicle(
    query: str,
    chosen_tier: str,
    h_safe_m: float,
    queue_path: Path | str | None = None,
) -> None:
    """Enqueue unlisted vehicle query locally with lock + atomic write (F-0012)."""
    path = Path(queue_path or DEFAULT_QUEUE_FILE)
    with _QUEUE_LOCK:
        items: list[dict[str, Any]] = []
        if path.is_file():
            try:
                items = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(items, list):
                    items = []
            except Exception:
                items = []

        # Avoid duplicate identical queries within the unlisted queue
        for existing in items:
            if existing.get("query", "").lower() == query.lower():
                existing["count"] = existing.get("count", 1) + 1
                existing["last_seen"] = time.time()
                _atomic_write_json(path, items)
                return

        now = time.time()
        items.append({
            "query": query,
            "chosen_tier": chosen_tier,
            "h_safe_m": h_safe_m,
            "first_seen": now,
            "last_seen": now,
            "count": 1,
        })
        _atomic_write_json(path, items)


def sync_unlisted_queue(
    queue_path: Path | str | None = None,
    mock_server_ack: bool = True,
) -> dict[str, Any]:
    """Simulate or execute synchronization of locally accumulated unlisted vehicles."""
    path = Path(queue_path or DEFAULT_QUEUE_FILE)
    with _QUEUE_LOCK:
        if not path.is_file():
            return {"status": "empty", "synced_count": 0}

        try:
            items = json.loads(path.read_text(encoding="utf-8"))
            if not items:
                return {"status": "empty", "synced_count": 0}

            count = len(items)
            if mock_server_ack:
                _atomic_write_json(path, [])
                return {"status": "success", "synced_count": count, "message": "Batch synced successfully"}
            return {"status": "pending", "synced_count": count}
        except Exception as exc:
            return {"status": "error", "message": str(exc), "synced_count": 0}
