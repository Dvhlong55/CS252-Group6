# SmartRoute (Group 06 - CS252 Computational Thinking, Lab 07)
# Author: Le Quang Nguyen Phuc, MSSV 25125070

import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("smartroute.hazard_parser.firebase_store")

def _load_env_file() -> None:
    """Simple KEY=VALUE line parser for local .env files without external dependencies."""
    try:
        current = Path(__file__).resolve()
        # Look upwards for a .env file in project root
        for parent in [current] + list(current.parents):
            env_path = parent / ".env"
            if env_path.is_file():
                with open(env_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith("#"):
                            continue
                        if "=" in line:
                            k, v = line.split("=", 1)
                            k = k.strip()
                            v = v.strip().strip('"\'').strip("'")
                            import os
                            if k and k not in os.environ:
                                os.environ[k] = v
                break
    except Exception as e:
        logger.debug(f"Could not load .env file: {e}")

_load_env_file()

class FirebaseHazardStore:
    def __init__(
        self,
        db_url: Optional[str] = None,
        auth_token: Optional[str] = None,
        namespace: str = "smartroute/hazards",
        timeout_s: float = 5.0,
    ) -> None:
        import os
        raw_url = (db_url or os.getenv("FIREBASE_DB_URL", "")).strip().rstrip("/")
        if raw_url and not raw_url.lower().startswith(("https://", "http://")):
            raise ValueError(f"Unsupported Firebase DB URL scheme: {raw_url!r}")
        self._db_url = raw_url
        self._auth_token = (auth_token or os.getenv("FIREBASE_AUTH_TOKEN", "")).strip()
        self._namespace = namespace.strip().strip("/")
        self._timeout_s = float(timeout_s)

    def _redact_error(self, exc: Exception) -> str:
        msg = str(exc)
        if self._auth_token:
            msg = msg.replace(self._auth_token, "[REDACTED]")
        msg = re.sub(r"([?&]auth=)[^&\s\"']+", r"\1[REDACTED]", msg)
        return msg

    @property
    def is_configured(self) -> bool:
        return bool(self._db_url)

    def _build_url(self, subpath: str = "") -> str:
        subpath = subpath if subpath.startswith("/") else ("/" + subpath if subpath else "")
        base = f"{self._db_url}/{self._namespace}{subpath}.json"
        if self._auth_token:
            params = urllib.parse.urlencode({"auth": self._auth_token})
            return f"{base}?{params}"
        return base

    @staticmethod
    def make_hazard_id(street: str, lat: float, lon: float) -> str:
        # Deterministic Firebase-safe key: alphanumeric + underscore
        clean_street = re.sub(r"[^a-zA-Z0-9]+", "_", street.lower()).strip("_")
        if not clean_street:
            clean_street = "unknown_street"
        lat_str = f"{float(lat):.5f}".replace(".", "").replace("-", "neg")
        lon_str = f"{float(lon):.5f}".replace(".", "").replace("-", "neg")
        return f"{clean_street}_{lat_str}_{lon_str}"

    def save_hazard(self, hazard: Dict[str, Any]) -> Dict[str, Any]:
        street = str(hazard.get("street") or hazard.get("street_name") or "unknown")
        coords = hazard.get("coordinates")
        try:
            if hazard.get("lat") is not None and hazard.get("lon") is not None:
                lat = float(hazard["lat"])
                lon = float(hazard["lon"])
            elif isinstance(coords, (list, tuple)) and len(coords) >= 2 and coords[0] is not None and coords[1] is not None:
                lat = float(coords[0])
                lon = float(coords[1])
            else:
                lat = float(hazard.get("latitude", 0.0) or 0.0)
                lon = float(hazard.get("longitude", 0.0) or 0.0)
        except (ValueError, TypeError):
            lat, lon = 0.0, 0.0

        hid = self.make_hazard_id(street, lat, lon)

        payload = {
            "hazard_id": hid,
            "street": street,
            "lat": lat,
            "lon": lon,
            "depth_m": float(hazard.get("depth_m", 0.0)),
            "hazard_type": str(hazard.get("hazard_type", "flood")),
            "timestamp": float(hazard.get("timestamp", time.time())),
            "source": str(hazard.get("source", "parser")),
            "confidence": float(hazard.get("confidence", 1.0)),
        }

        if not self.is_configured:
            return {
                "saved": False,
                "mode": "local_only",
                "hazard_id": hid,
                "error": None
            }

        url = self._build_url(f"/{hid}")
        try:
            data_bytes = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=data_bytes,
                headers={"Content-Type": "application/json"},
                method="PUT"
            )
            with urllib.request.urlopen(req, timeout=self._timeout_s) as resp:
                if 200 <= resp.status < 300:
                    return {
                        "saved": True,
                        "mode": "firebase_rtdb",
                        "hazard_id": hid,
                        "error": None
                    }
                else:
                    return {
                        "saved": False,
                        "mode": "firebase_rtdb",
                        "hazard_id": hid,
                        "error": f"HTTP Status {resp.status}"
                    }
        except Exception as exc:
            return {
                "saved": False,
                "mode": "firebase_rtdb",
                "hazard_id": hid,
                "error": self._redact_error(exc)
            }

    def load_active_hazards(
        self, ttl_s: float = 7200.0, now: Optional[float] = None
    ) -> Dict[str, Any]:
        if now is None:
            now = time.time()

        if not self.is_configured:
            return {
                "mode": "local_only",
                "connected": False,
                "hazards": [],
                "expired_skipped": 0,
                "error": None
            }

        url = self._build_url()
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=self._timeout_s) as resp:
                if resp.status != 200:
                    return {
                        "mode": "firebase_rtdb",
                        "connected": False,
                        "hazards": [],
                        "expired_skipped": 0,
                        "error": f"HTTP Status {resp.status}"
                    }
                raw_data = resp.read().decode("utf-8")
                if not raw_data or raw_data == "null":
                    return {
                        "mode": "firebase_rtdb",
                        "connected": True,
                        "hazards": [],
                        "expired_skipped": 0,
                        "error": None
                    }
                data = json.loads(raw_data)
                if not isinstance(data, dict):
                    return {
                        "mode": "firebase_rtdb",
                        "connected": True,
                        "hazards": [],
                        "expired_skipped": 0,
                        "error": "Invalid data format from RTDB"
                    }

                active_list: List[Dict[str, Any]] = []
                expired_skipped = 0
                for hid, item in data.items():
                    if not isinstance(item, dict):
                        continue
                    ts = float(item.get("timestamp", 0.0))
                    age = now - ts
                    if 0 <= age < ttl_s:
                        active_list.append(item)
                    else:
                        expired_skipped += 1

                return {
                    "mode": "firebase_rtdb",
                    "connected": True,
                    "hazards": active_list,
                    "expired_skipped": int(expired_skipped),
                    "error": None
                }
        except Exception as exc:
            return {
                "mode": "firebase_rtdb",
                "connected": False,
                "hazards": [],
                "expired_skipped": 0,
                "error": self._redact_error(exc)
            }

    def delete_hazard(self, hazard_id: str) -> bool:
        if not self.is_configured:
            return False
        clean_id = str(hazard_id or "").strip()
        if not clean_id or not re.fullmatch(r"[A-Za-z0-9_-]+", clean_id):
            return False
        url = self._build_url(f"/{clean_id}")
        try:
            req = urllib.request.Request(url, method="DELETE")
            with urllib.request.urlopen(req, timeout=self._timeout_s) as resp:
                return 200 <= resp.status < 300
        except Exception:
            return False

    def purge_expired(self, ttl_s: float = 7200.0, now: Optional[float] = None) -> int:
        if now is None:
            now = time.time()

        if not self.is_configured:
            return 0

        url = self._build_url()
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=self._timeout_s) as resp:
                if resp.status != 200:
                    return 0
                raw_data = resp.read().decode("utf-8")
                if not raw_data or raw_data == "null":
                    return 0
                data = json.loads(raw_data)
                if not isinstance(data, dict):
                    return 0

                deleted_count = 0
                for hid, item in data.items():
                    if not isinstance(item, dict):
                        continue
                    ts = float(item.get("timestamp", 0.0))
                    age = now - ts
                    if not (0 <= age < ttl_s):
                        if self.delete_hazard(hid):
                            deleted_count += 1
                return deleted_count
        except Exception:
            return 0

    def status(self, ttl_s: float = 7200.0) -> Dict[str, Any]:
        configured = self.is_configured
        mode = "firebase_rtdb" if configured else "local_only"
        connected = False
        active_count = 0
        error = None

        masked_url = ""
        if configured:
            parsed = urllib.parse.urlparse(self._db_url)
            masked_url = f"{parsed.scheme}://{parsed.netloc}/***"

        if configured:
            res = self.load_active_hazards(ttl_s=ttl_s)
            connected = res.get("connected", False)
            active_count = len(res.get("hazards", []))
            error = res.get("error")

        return {
            "configured": configured,
            "mode": mode,
            "connected": connected,
            "db_url": masked_url,
            "active_count": active_count,
            "error": error,
        }

_GLOBAL_STORE: Optional[FirebaseHazardStore] = None

def get_firebase_store() -> FirebaseHazardStore:
    global _GLOBAL_STORE
    if _GLOBAL_STORE is None:
        _GLOBAL_STORE = FirebaseHazardStore()
    return _GLOBAL_STORE