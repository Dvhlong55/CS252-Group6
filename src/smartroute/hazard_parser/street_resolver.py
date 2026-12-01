"""Ho Chi Minh City Street Resolver and Geocoding Normalizer.

Maps informal Vietnamese street mentions, colloquial abbreviations (e.g. 'D2', 'XVNT',
'ben xe Mien Dong') and city-wide HCMC addresses to canonical street records,
bounding coordinates, and OSM edge candidates.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .osm_reverse import (
    OSMReverseGeocoder,
    reverse_geocode_coords,
    teammate_forward_geocode,
)


def remove_accents(text: str) -> str:
    """Normalize Vietnamese text to lowercase ASCII without diacritics."""
    norm = unicodedata.normalize("NFD", text or "")
    shaved = "".join(c for c in norm if unicodedata.category(c) != "Mn")
    return shaved.replace("đ", "d").replace("Đ", "D").lower()


@dataclass(frozen=True)
class ResolvedLocation:
    """Geocoded and normalized street representation across Ho Chi Minh City."""

    canonical_name: str
    latitude: float
    longitude: float
    ward: str
    known_flood_risk: bool = True
    elevation_z_m: float = 1.35
    candidate_edge_ids: list[tuple[int, int, int]] = field(default_factory=list)
    district: str = "TP. Hồ Chí Minh"


class HCMCStreetResolver:
    """City-wide Ho Chi Minh City street resolver with fast local corridor cache + geocoder fallback."""

    # Curated fast-path knowledge base of flood-prone corridors across HCMC (zero-latency offline lookup)
    STREET_DATABASE: dict[str, dict] = {
        "Nguyễn Hữu Cảnh": {
            "aliases": ["nguyen huu canh", "nhc", "nguyen huu can", "ham nguyen huu canh", "landmark"],
            "lat": 10.7915,
            "lon": 106.7175,
            "ward": "Phường 22",
            "elevation_z_m": 1.15,
            "edges": [(1001, 1002, 0), (1002, 1003, 0), (1003, 1004, 0)],
        },
        "Ung Văn Khiêm": {
            "aliases": ["ung van khiem", "uvk", "doan ung van khiem", "nga ba ung van khiem"],
            "lat": 10.8062,
            "lon": 106.7165,
            "ward": "Phường 25",
            "elevation_z_m": 1.25,
            "edges": [(2001, 2002, 0), (2002, 2003, 0)],
        },
        "Bình Quới": {
            "aliases": ["binh quoi", "duong binh quoi", "thanh da", "ban dao thanh da"],
            "lat": 10.8226,
            "lon": 106.7308,
            "ward": "Phường 27",
            "elevation_z_m": 1.10,
            "edges": [(9201, 9202, 0), (9202, 9203, 0)],
        },
        "Đinh Bộ Lĩnh": {
            "aliases": ["dinh bo linh", "dbl", "truoc ben xe mien dong", "ben xe mien dong", "bx mien dong"],
            "lat": 10.8125,
            "lon": 106.7118,
            "ward": "Phường 26",
            "elevation_z_m": 1.30,
            "edges": [(3001, 3002, 0), (3002, 3003, 0), (3003, 3004, 0)],
        },
        "Xô Viết Nghệ Tĩnh": {
            "aliases": ["xo viet nghe tinh", "xvnt", "hang xanh", "nga tu hang xanh", "dai liet si"],
            "lat": 10.8016,
            "lon": 106.7110,
            "ward": "Phường 21",
            "elevation_z_m": 1.45,
            "edges": [(4001, 4002, 0), (4002, 4003, 0)],
        },
        "Bạch Đằng": {
            "aliases": ["bach dang", "bd", "cho ba chieu", "ba chieu"],
            "lat": 10.8012,
            "lon": 106.6995,
            "ward": "Phường 14",
            "elevation_z_m": 1.50,
            "edges": [(5001, 5002, 0), (5002, 5003, 0)],
        },
        "Nguyễn Gia Trí": {
            "aliases": [
                "nguyen gia tri",
                "duong d2",
                "d2",
                "khu d2",
                "hutech d2",
                "truoc hutech",
                "hutech",
                "dh ngoai thuong",
                "ngoai thuong cs2",
                "ftu2",
            ],
            "lat": 10.8035,
            "lon": 106.7152,
            "ward": "Phường 25",
            "elevation_z_m": 1.40,
            "edges": [(6001, 6002, 0), (6002, 6003, 0)],
        },
        "Võ Oanh": {
            "aliases": ["vo oanh", "duong d3", "d3", "d3 binh thanh"],
            "lat": 10.8051,
            "lon": 106.7180,
            "ward": "Phường 25",
            "elevation_z_m": 1.38,
            "edges": [(7001, 7002, 0)],
        },
        "Nơ Trang Long": {
            "aliases": ["no trang long", "ntl", "cau bang ky", "benh vien ung buou"],
            "lat": 10.8130,
            "lon": 106.6965,
            "ward": "Phường 13",
            "elevation_z_m": 1.32,
            "edges": [(8001, 8002, 0)],
        },
        "Điện Biên Phủ": {
            "aliases": ["dien bien phu", "dbp", "cau sai gon", "chan cau sai gon"],
            "lat": 10.7985,
            "lon": 106.7185,
            "ward": "Phường 22",
            "elevation_z_m": 1.65,
            "edges": [(9001, 9002, 0), (9002, 9003, 0)],
        },
        "Bùi Đình Túy": {
            "aliases": ["bui dinh tuy", "bdt"],
            "lat": 10.8090,
            "lon": 106.7035,
            "ward": "Phường 12",
            "district": "Bình Thạnh",
            "elevation_z_m": 1.35,
            "edges": [(9101, 9102, 0)],
        },
        # City-wide HCMC flood-prone corridors (extensible via register_corridors)
        "Huỳnh Tấn Phát": {
            "aliases": ["huynh tan phat", "htp"],
            "lat": 10.7325,
            "lon": 106.7362,
            "ward": "Phú Thuận",
            "district": "Quận 7",
            "elevation_z_m": 1.05,
            "edges": [(20001, 20002, 0), (20002, 20003, 0)],
        },
        "Võ Văn Ngân": {
            "aliases": ["vo van ngan", "cho thu duc"],
            "lat": 10.8505,
            "lon": 106.7580,
            "ward": "Linh Chiểu",
            "district": "TP. Thủ Đức",
            "elevation_z_m": 1.40,
            "edges": [(20101, 20102, 0), (20102, 20103, 0)],
        },
        "Thảo Điền": {
            "aliases": ["thao dien", "quoc huong", "nguyen van huong"],
            "lat": 10.8042,
            "lon": 106.7338,
            "ward": "Thảo Điền",
            "district": "TP. Thủ Đức",
            "elevation_z_m": 1.12,
            "edges": [(20201, 20202, 0), (20202, 20203, 0)],
        },
        "Phạm Thế Hiển": {
            "aliases": ["pham the hien"],
            "lat": 10.7418,
            "lon": 106.6652,
            "ward": "Phường 4",
            "district": "Quận 8",
            "elevation_z_m": 1.15,
            "edges": [(20301, 20302, 0)],
        },
        "Nguyễn Văn Quá": {
            "aliases": ["nguyen van qua"],
            "lat": 10.8350,
            "lon": 106.6295,
            "ward": "Đông Hưng Thuận",
            "district": "Quận 12",
            "elevation_z_m": 1.45,
            "edges": [(20401, 20402, 0)],
        },
        "Phan Huy Ích": {
            "aliases": ["phan huy ich"],
            "lat": 10.8315,
            "lon": 106.6380,
            "ward": "Phường 14",
            "district": "Gò Vấp",
            "elevation_z_m": 1.50,
            "edges": [(20501, 20502, 0)],
        },
        "Lê Văn Lương": {
            "aliases": ["le van luong"],
            "lat": 10.7205,
            "lon": 106.7042,
            "ward": "Phước Kiển",
            "district": "Nhà Bè",
            "elevation_z_m": 1.00,
            "edges": [(20601, 20602, 0)],
        },
        "Âu Cơ": {
            "aliases": ["au co"],
            "lat": 10.7865,
            "lon": 106.6430,
            "ward": "Phường 10",
            "district": "Tân Bình",
            "elevation_z_m": 1.55,
            "edges": [(20701, 20702, 0)],
        },
    }

    def __init__(
        self,
        custom_database: dict[str, dict] | None = None,
        *,
        geocoder_fn: Callable[[str], dict[str, Any]] | None = None,
        reverse_geocoder: OSMReverseGeocoder | None = None,
        default_use_geocoder: bool = False,
    ) -> None:
        self.db = dict(custom_database) if custom_database is not None else dict(self.STREET_DATABASE)
        self.geocoder_fn = geocoder_fn
        self.reverse_geocoder = reverse_geocoder
        self.default_use_geocoder = default_use_geocoder
        self._alias_map: list[tuple[str, str]] = []
        self._rebuild_alias_index()

    def _rebuild_alias_index(self) -> None:
        """Build greedy longest-match alias index across all registered corridors."""
        self._alias_map = []
        for canonical, info in self.db.items():
            canonical_clean = remove_accents(canonical)
            self._alias_map.append((canonical_clean, canonical))
            for alias in info.get("aliases", []):
                self._alias_map.append((remove_accents(alias), canonical))
        self._alias_map.sort(key=lambda item: len(item[0]), reverse=True)

    def register_corridors(self, extra_corridors: dict[str, dict]) -> None:
        """Dynamically register additional HCMC district corridors at runtime."""
        self.db.update(extra_corridors)
        self._rebuild_alias_index()

    def _build_resolved_location(self, canonical: str) -> ResolvedLocation:
        """Construct a ResolvedLocation value object from canonical DB entry."""
        info = self.db[canonical]
        return ResolvedLocation(
            canonical_name=canonical,
            latitude=info["lat"],
            longitude=info["lon"],
            ward=info["ward"],
            elevation_z_m=info.get("elevation_z_m", 1.35),
            candidate_edge_ids=list(info.get("edges", [])),
            district=info.get("district", "Bình Thạnh"),
        )

    @staticmethod
    def _strip_hazard_clause(text: str) -> str:
        """Strip trailing hazard/depth description so raw reports geocode cleanly city-wide."""
        cleaned = re.sub(
            r"(?:đang\s+)?(?:bị\s+)?(?:ngập|lụt|lũ|nước\s+ngập|triều\s+cường|ổ\s+gà|hố\s+sâu|lô\s+cốt|rào\s+chắn|kẹt\s+xe|tắc\s+đường|tai\s+nạn).*$",
            "",
            text or "",
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"^(?:đường|tại|ở|gần|khu\s+vực|ngã\s+tư|ngã\s+ba)\s+",
            "",
            cleaned.strip(),
            flags=re.IGNORECASE,
        )
        return cleaned.strip(" ,.;:-")

    def resolve(
        self, text: str, *, use_geocoder: bool | None = None
    ) -> ResolvedLocation | None:
        """Resolve any occurrence of a street name/alias in raw text across HCMC."""
        if not text:
            return None

        clean_text = remove_accents(text)

        # 1. Exact or regex-bounded alias match
        for alias, canonical in self._alias_map:
            # Use word boundary check
            pattern = r"(?:\b|^)" + re.escape(alias) + r"(?:\b|$)"
            if re.search(pattern, clean_text):
                return self._build_resolved_location(canonical)

        # 2. Fuzzy substring fallback
        for alias, canonical in self._alias_map:
            if len(alias) >= 4 and alias in clean_text:
                return self._build_resolved_location(canonical)

        # 3. City-wide HCMC forward-geocoding fallback (VietMap v3 / Photon / OSM / Wikidata)
        should_geocode = self.default_use_geocoder if use_geocoder is None else use_geocoder
        if should_geocode:
            query_text = self._strip_hazard_clause(text) or text.strip()
            geo = teammate_forward_geocode(query_text, geocoder_fn=self.geocoder_fn)
            if geo is not None:
                return ResolvedLocation(
                    canonical_name=geo["street_name"],
                    latitude=geo["latitude"],
                    longitude=geo["longitude"],
                    ward=geo.get("ward", ""),
                    candidate_edge_ids=[],
                    district=geo.get("district", "TP. Hồ Chí Minh"),
                )

        return None

    def resolve_from_coords(
        self, lat: float, lon: float
    ) -> ResolvedLocation | None:
        """Resolve GPS pin (lat, lon) into a street via OpenStreetMap Reverse API."""
        rev = reverse_geocode_coords(lat, lon, geocoder=self.reverse_geocoder)
        if rev is None:
            return None
        local = self.resolve(rev.street_name)
        if local is not None:
            return ResolvedLocation(
                canonical_name=local.canonical_name,
                latitude=rev.latitude,
                longitude=rev.longitude,
                ward=rev.ward or local.ward,
                elevation_z_m=local.elevation_z_m,
                candidate_edge_ids=local.candidate_edge_ids,
            )
        return ResolvedLocation(
            canonical_name=rev.street_name,
            latitude=rev.latitude,
            longitude=rev.longitude,
            ward=rev.ward,
            candidate_edge_ids=[],
        )

    def get_candidate_edges(self, street_name: str) -> list[tuple[int, int, int]]:
        """Return candidate OSM multigraph edge IDs for a given canonical street."""
        loc = self.resolve(street_name)
        return loc.candidate_edge_ids if loc else []


# Backwards-compatible alias for legacy pilot imports
BinhThanhStreetResolver = HCMCStreetResolver

_GLOBAL_RESOLVER = HCMCStreetResolver()


def resolve_street_to_coords(street_or_text: str) -> tuple[float, float] | None:
    """Convenience helper to resolve street name or text to (latitude, longitude)."""
    loc = _GLOBAL_RESOLVER.resolve(street_or_text)
    if loc:
        return loc.latitude, loc.longitude
    return None


def find_osm_edges_for_street(street_or_text: str) -> list[tuple[int, int, int]]:
    """Convenience helper to retrieve candidate OSM edges for street."""
    return _GLOBAL_RESOLVER.get_candidate_edges(street_or_text)
