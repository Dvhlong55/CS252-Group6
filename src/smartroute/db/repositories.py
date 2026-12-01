"""Domain repositories backed by SQLite WAL with strict prod/dev data isolation."""

from __future__ import annotations

import difflib
import hashlib
import hmac
import json
import math
import secrets
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from smartroute.crowd_consensus.clearance import (
    DEFAULT_TIER_H_SAFE,
    VehicleProfile,
    normalize_name,
)
from smartroute.crowd_consensus.filter import CrowdConsensusFilter, HazardReport, haversine_distance_m

from .connection import Database


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_password(password: str, *, salt_hex: str | None = None) -> str:
    """Hash a password using stdlib scrypt (zero third-party native deps)."""
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_hex, expected_hex = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        actual = hash_password(password, salt_hex=salt_hex)
        return hmac.compare_digest(actual, stored_hash)
    except Exception:
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class UserRepository:
    """Manages user accounts, auth sessions, preferences, and saved places."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def create_user(
        self,
        username: str,
        password: str,
        *,
        role: str = "user",
        preferred_lang: str = "vi",
        default_vehicle_id: str | None = None,
    ) -> dict[str, Any]:
        clean_user = username.strip()
        if not clean_user or len(clean_user) < 3 or len(clean_user) > 64:
            raise ValueError("Tên tài khoản phải từ 3 đến 64 ký tự.")
        if len(password) < 6:
            raise ValueError("Mật khẩu phải có ít nhất 6 ký tự.")
        if role not in ("user", "moderator", "dev"):
            raise ValueError("Vai trò không hợp lệ.")
        if preferred_lang not in ("vi", "en"):
            preferred_lang = "vi"

        user_id = f"usr_{uuid.uuid4().hex[:16]}"
        now_iso = _utc_iso()
        pw_hash = hash_password(password)
        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT id FROM users WHERE lower(username) = lower(?)",
                (clean_user,),
            ).fetchone()
            if existing is not None:
                raise ValueError("Tên tài khoản đã tồn tại.")
            conn.execute(
                """
                INSERT INTO users (
                    id, username, password_hash, role, preferred_lang,
                    default_vehicle_id, trust_score, created_at, last_login_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0.80, ?, ?)
                """,
                (user_id, clean_user, pw_hash, role, preferred_lang, default_vehicle_id, now_iso, now_iso),
            )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._public_user(row)

    def authenticate(self, username: str, password: str) -> dict[str, Any] | None:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE lower(username) = lower(?)",
                (username.strip(),),
            ).fetchone()
            if row is None or not verify_password(password, row["password_hash"]):
                return None
            now_iso = _utc_iso()
            conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now_iso, row["id"]))
            refreshed = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
        return self._public_user(refreshed)

    def get_by_id(self, user_id: str) -> dict[str, Any] | None:
        with self.db.read_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._public_user(row) if row else None

    def get_by_username(self, username: str) -> dict[str, Any] | None:
        with self.db.read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE lower(username) = lower(?)",
                (username.strip(),),
            ).fetchone()
        return self._public_user(row) if row else None

    def create_session(self, user_id: str, ttl_seconds: float = 86400.0 * 7) -> tuple[str, float]:
        token = secrets.token_urlsafe(32)
        now = time.time()
        expires_at = now + ttl_seconds
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO sessions(token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                (hash_token(token), user_id, expires_at, now),
            )
        return token, expires_at

    def get_user_by_session(self, token: str | None) -> dict[str, Any] | None:
        if not token:
            return None
        now = time.time()
        t_hash = hash_token(token)
        with self.db.read_conn() as conn:
            row = conn.execute(
                """
                SELECT u.* FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ? AND s.expires_at > ?
                """,
                (t_hash, now),
            ).fetchone()
        return self._public_user(row) if row else None

    def revoke_session(self, token: str | None) -> None:
        if not token:
            return
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token),))

    def update_preferences(
        self,
        user_id: str,
        *,
        preferred_lang: str | None = None,
        default_vehicle_id: str | None = None,
    ) -> dict[str, Any] | None:
        updates: list[str] = []
        values: list[Any] = []
        if preferred_lang in ("vi", "en"):
            updates.append("preferred_lang = ?")
            values.append(preferred_lang)
        if default_vehicle_id is not None:
            updates.append("default_vehicle_id = ?")
            values.append(default_vehicle_id)
        if not updates:
            return self.get_by_id(user_id)
        values.append(user_id)
        with self.db.transaction() as conn:
            conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", values)
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._public_user(row) if row else None

    def list_saved_places(self, user_id: str) -> list[dict[str, Any]]:
        with self.db.read_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM saved_places WHERE user_id = ? ORDER BY id DESC",
                (user_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_saved_place(
        self,
        user_id: str,
        label: str,
        address: str,
        latitude: float,
        longitude: float,
    ) -> dict[str, Any]:
        if not label.strip():
            raise ValueError("Tên địa điểm không được để trống.")
        if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
            raise ValueError("Tọa độ không hợp lệ.")
        now_iso = _utc_iso()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO saved_places(user_id, label, address, latitude, longitude, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, label.strip(), address.strip(), float(latitude), float(longitude), now_iso),
            )
            row = conn.execute("SELECT * FROM saved_places WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)

    def delete_saved_place(self, user_id: str, place_id: int) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM saved_places WHERE id = ? AND user_id = ?",
                (place_id, user_id),
            )
        return cur.rowcount > 0

    @staticmethod
    def _public_user(row: Any) -> dict[str, Any]:
        return {
            "id": row["id"],
            "username": row["username"],
            "role": row["role"],
            "preferred_lang": row["preferred_lang"],
            "default_vehicle_id": row["default_vehicle_id"],
            "trust_score": float(row["trust_score"]),
            "created_at": row["created_at"],
            "last_login_at": row["last_login_at"],
        }


class VehicleRepository:
    """DB-backed vehicle catalog, per-user custom vehicles, and unlisted queue."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def list_vehicles(self, *, user_id: str | None = None, limit: int = 300) -> list[dict[str, Any]]:
        with self.db.read_conn() as conn:
            if user_id:
                rows = conn.execute(
                    """
                    SELECT * FROM vehicles
                    WHERE source = 'catalog' OR owner_user_id = ?
                    ORDER BY CASE WHEN source = 'user_custom' THEN 0 ELSE 1 END, brand, model
                    LIMIT ?
                    """,
                    (user_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM vehicles
                    WHERE source = 'catalog'
                    ORDER BY brand, model
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_by_id(self, vehicle_id: str) -> dict[str, Any] | None:
        with self.db.read_conn() as conn:
            row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
        return self._row_to_dict(row) if row else None

    def search(
        self,
        query: str,
        *,
        user_id: str | None = None,
    ) -> tuple[dict[str, Any] | None, list[str]]:
        key = normalize_name(query)
        if not key:
            return None, []
        vehicles = self.list_vehicles(user_id=user_id, limit=500)
        lookup: dict[str, dict[str, Any]] = {}
        for v in vehicles:
            full_key = normalize_name(f"{v['brand']} {v['model']}")
            model_key = normalize_name(v["model"])
            lookup[full_key] = v
            if model_key not in lookup:
                lookup[model_key] = v

        if key in lookup:
            return lookup[key], []
        for name, item in lookup.items():
            if key == name or key in name.split():
                return item, []

        all_keys = list(lookup.keys())
        matches = difflib.get_close_matches(key, all_keys, n=5, cutoff=0.6)
        suggestions = list(dict.fromkeys(lookup[m]["display_name"] for m in matches))
        if matches and difflib.SequenceMatcher(None, key, matches[0]).ratio() >= 0.85:
            return lookup[matches[0]], suggestions
        return None, suggestions

    def resolve_clearance(
        self,
        query: str,
        *,
        fallback_tier: str = "SCOOTER_AUTO",
        custom_h_safe_m: float | None = None,
        user_id: str | None = None,
        record_unlisted: bool = True,
    ) -> VehicleProfile:
        tier_upper = fallback_tier.strip().upper()
        if tier_upper not in DEFAULT_TIER_H_SAFE:
            tier_upper = "SCOOTER_AUTO"

        if custom_h_safe_m is not None:
            h_safe = max(0.05, min(1.50, float(custom_h_safe_m)))
            return VehicleProfile(
                brand="Custom",
                model=query or "Custom Vehicle",
                tier=tier_upper,
                h_safe_m=h_safe,
                ground_clearance_mm=int(h_safe * 1000 * 0.7),
                air_intake_mm=int(h_safe * 1000),
                is_custom=True,
            )

        matched, _ = self.search(query, user_id=user_id)
        if matched is not None:
            return VehicleProfile(
                brand=matched["brand"],
                model=matched["model"],
                tier=matched["tier"],
                h_safe_m=float(matched["h_safe_m"]),
                ground_clearance_mm=int(matched["ground_clearance_mm"]),
                air_intake_mm=int(matched["air_intake_mm"]),
                is_custom=(matched["source"] == "user_custom"),
            )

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

        h_safe = DEFAULT_TIER_H_SAFE[tier_upper]
        if record_unlisted and query.strip():
            self.record_unlisted_request(
                query_text=query.strip(),
                chosen_tier=tier_upper,
                h_safe_m=h_safe,
                requested_by=user_id,
            )
        return VehicleProfile(
            brand="Generic",
            model=f"{query} ({tier_upper})",
            tier=tier_upper,
            h_safe_m=h_safe,
            ground_clearance_mm=int(h_safe * 1000 * 0.7),
            air_intake_mm=int(h_safe * 1000),
            is_custom=True,
        )

    def add_custom_vehicle(
        self,
        *,
        brand: str,
        model: str,
        tier: str,
        h_safe_m: float,
        owner_user_id: str | None = None,
    ) -> dict[str, Any]:
        tier_upper = tier.strip().upper()
        if tier_upper not in DEFAULT_TIER_H_SAFE:
            raise ValueError("Loại phương tiện không hợp lệ.")
        if not model.strip():
            raise ValueError("Tên dòng xe không được để trống.")
        h_safe = float(h_safe_m)
        if not math.isfinite(h_safe) or not (0.05 <= h_safe <= 1.50):
            raise ValueError("Ngưỡng chịu ngập phải nằm trong khoảng 0.05m đến 1.50m.")

        veh_id = f"usrveh_{uuid.uuid4().hex[:16]}"
        now_iso = _utc_iso()
        clean_brand = brand.strip() or "Tự nhập"
        clean_model = model.strip()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO vehicles (
                    id, brand, model, tier, h_safe_m,
                    ground_clearance_mm, air_intake_mm,
                    source, owner_user_id, is_verified, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'user_custom', ?, 0, ?)
                """,
                (
                    veh_id,
                    clean_brand,
                    clean_model,
                    tier_upper,
                    h_safe,
                    int(h_safe * 1000 * 0.7),
                    int(h_safe * 1000),
                    owner_user_id,
                    now_iso,
                ),
            )
            row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (veh_id,)).fetchone()
        self.record_unlisted_request(
            query_text=f"{clean_brand} {clean_model}".strip(),
            chosen_tier=tier_upper,
            h_safe_m=h_safe,
            requested_by=owner_user_id,
        )
        return self._row_to_dict(row)

    def record_unlisted_request(
        self,
        *,
        query_text: str,
        chosen_tier: str,
        h_safe_m: float,
        requested_by: str | None = None,
    ) -> None:
        clean = query_text.strip()
        if not clean:
            return
        now = time.time()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO unlisted_vehicle_requests (
                    query_text, chosen_tier, h_safe_m, requested_by,
                    request_count, status, first_seen_at, last_seen_at
                ) VALUES (?, ?, ?, ?, 1, 'pending', ?, ?)
                ON CONFLICT(query_text) DO UPDATE SET
                    request_count = unlisted_vehicle_requests.request_count + 1,
                    last_seen_at = excluded.last_seen_at
                """,
                (clean, chosen_tier, float(h_safe_m), requested_by, now, now),
            )

    def list_unlisted_requests(self, status: str = "pending") -> list[dict[str, Any]]:
        with self.db.read_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM unlisted_vehicle_requests WHERE status = ? ORDER BY request_count DESC, last_seen_at DESC",
                (status,),
            ).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def _row_to_dict(row: Any) -> dict[str, Any]:
        brand = str(row["brand"])
        model = str(row["model"])
        return {
            "id": row["id"],
            "brand": brand,
            "model": model,
            "display_name": f"{brand} {model}".strip(),
            "tier": row["tier"],
            "h_safe_m": float(row["h_safe_m"]),
            "h_safe_cm": round(float(row["h_safe_m"]) * 100.0, 1),
            "ground_clearance_mm": int(row["ground_clearance_mm"]),
            "air_intake_mm": int(row["air_intake_mm"]),
            "source": row["source"],
            "owner_user_id": row["owner_user_id"],
            "is_verified": bool(row["is_verified"]),
        }


class HazardRepository:
    """Persistent, transaction-safe hazard storage with strict prod/dev isolation."""

    def __init__(
        self,
        db: Database,
        *,
        quorum_count: int = 2,
        max_distance_m: float = 50.0,
        max_time_window_s: float = 300.0,
        verified_ttl_s: float = 7200.0,
        decay_per_min: float = 0.005,
    ) -> None:
        self.db = db
        self.quorum_count = quorum_count
        self.max_distance_m = max_distance_m
        self.max_time_window_s = max_time_window_s
        self.verified_ttl_s = verified_ttl_s
        self.decay_per_min = decay_per_min

    def ingest_report(
        self,
        report: HazardReport,
        *,
        environment: str = "prod",
        sim_session_id: str | None = None,
        reporter_id: str = "anonymous",
        source_type: str = "crowd",
        raw_text: str = "",
        anomaly_flag: str | None = None,
        quorum_override: int | None = None,
        require_distinct_reporters: bool | None = None,
    ) -> dict[str, Any]:
        if environment not in ("prod", "dev"):
            raise ValueError("environment phải là 'prod' hoặc 'dev'.")
        if environment == "prod":
            sim_session_id = None
        else:
            sim_session_id = (sim_session_id or "default_dev").strip()

        now = float(report.timestamp or time.time())
        distinct = (environment == "prod") if require_distinct_reporters is None else require_distinct_reporters
        required_quorum = quorum_override if quorum_override is not None else (
            3 if anomaly_flag == "DRY_WEATHER_ANOMALY" else self.quorum_count
        )
        consensus = CrowdConsensusFilter(
            quorum_count=required_quorum,
            max_distance_m=self.max_distance_m,
            max_time_window_s=self.max_time_window_s,
        )

        with self.db.transaction() as conn:
            # Mark expired items cleanly inside the same transaction
            conn.execute(
                """
                UPDATE hazard_reports
                SET status = 'expired'
                WHERE environment = ?
                  AND status IN ('pending', 'verified')
                  AND expires_at_epoch <= ?
                """,
                (environment, now),
            )

            # Query candidate prior reports strictly within the same partition (prod OR same dev sim_session_id)
            if environment == "prod":
                prior_rows = conn.execute(
                    """
                    SELECT * FROM hazard_reports
                    WHERE environment = 'prod'
                      AND status IN ('pending', 'verified')
                      AND expires_at_epoch > ?
                      AND created_at_epoch >= ?
                    """,
                    (now, now - self.max_time_window_s),
                ).fetchall()
            else:
                prior_rows = conn.execute(
                    """
                    SELECT * FROM hazard_reports
                    WHERE environment = 'dev'
                      AND sim_session_id = ?
                      AND status IN ('pending', 'verified')
                      AND expires_at_epoch > ?
                      AND created_at_epoch >= ?
                    """,
                    (sim_session_id, now, now - self.max_time_window_s),
                ).fetchall()

            history = [self._row_to_hazard(r) for r in prior_rows]
            report.reporter_id = reporter_id
            is_verified, prob, agg_depth = consensus.evaluate(
                report,
                history,
                require_distinct_reporters=distinct,
            )

            status = "verified" if is_verified else "pending"
            ttl = self.verified_ttl_s if is_verified else self.max_time_window_s
            expires_at = now + ttl
            report_id = f"haz_{uuid.uuid4().hex[:16]}"
            corroborated = 1
            if is_verified:
                if report.is_official_bulletin:
                    corroborated = 1
                else:
                    # Count matching reporters
                    corroborated = max(required_quorum, 2)

            conn.execute(
                """
                INSERT INTO hazard_reports (
                    id, environment, sim_session_id, reporter_id, source_type,
                    raw_text, street_name, hazard_type, depth_m, severity,
                    latitude, longitude, edge_ids_json, confidence, consensus_probability,
                    status, is_official, corroborated_count, anomaly_flag,
                    created_at_epoch, expires_at_epoch
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report_id,
                    environment,
                    sim_session_id,
                    reporter_id,
                    source_type,
                    raw_text,
                    report.street,
                    str(report.hazard_type).upper(),
                    float(agg_depth),
                    str(report.severity).upper(),
                    report.latitude,
                    report.longitude,
                    json.dumps(list(report.edge_ids), ensure_ascii=False),
                    float(report.confidence),
                    float(prob),
                    status,
                    1 if report.is_official_bulletin else 0,
                    corroborated,
                    anomaly_flag,
                    now,
                    expires_at,
                ),
            )

            if is_verified and not report.is_official_bulletin and prior_rows:
                # Close out superseded pending rows in the corroborated cluster so pending_count stays accurate.
                superseded_ids: list[str] = []
                cand_kind = str(report.hazard_type).upper()
                cand_street = report.street.lower().strip()
                has_cand_geo = report.latitude is not None and report.longitude is not None
                for prow in prior_rows:
                    if prow["status"] != "pending":
                        continue
                    if str(prow["hazard_type"]).upper() != cand_kind:
                        continue
                    plat, plon = prow["latitude"], prow["longitude"]
                    if has_cand_geo and plat is not None and plon is not None:
                        if haversine_distance_m(float(report.latitude), float(report.longitude), float(plat), float(plon)) <= self.max_distance_m:
                            superseded_ids.append(str(prow["id"]))
                    elif cand_street and str(prow["street_name"]).lower().strip() == cand_street:
                        superseded_ids.append(str(prow["id"]))
                if superseded_ids:
                    placeholders = ",".join("?" for _ in superseded_ids)
                    conn.execute(
                        f"UPDATE hazard_reports SET status = 'expired' WHERE id IN ({placeholders}) AND status = 'pending'",
                        tuple(superseded_ids),
                    )

            counts = self._counts_in_conn(conn, environment, sim_session_id, now)

        return {
            "id": report_id,
            "environment": environment,
            "sim_session_id": sim_session_id,
            "verified": is_verified,
            "status": status,
            "depth_m": float(agg_depth),
            "consensus_probability": round(float(prob), 3),
            "required_quorum": required_quorum,
            "anomaly_flag": anomaly_flag,
            "pending_count": counts["pending"],
            "verified_count": counts["verified"],
        }

    def list_active_floods(
        self,
        now: float,
        *,
        environment: str = "prod",
        sim_session_id: str | None = None,
        include_prod_in_dev: bool = False,
        hold_last_known: bool = False,
        hold_max_s: float = 6 * 3600.0,
    ) -> dict[tuple[float, float], float]:
        """Return decayed active verified flood depths keyed by (lat, lon) strictly isolated by env.

        hold_last_known (QĐ11/QĐ13 fail-closed): when input feeds are degraded,
        verified floods whose TTL ran out within hold_max_s are kept at their last
        reported depth (no decay) instead of silently disappearing.
        """
        rows = self.list_reports(
            now=now,
            environment=environment,
            sim_session_id=sim_session_id,
            status="verified",
            hazard_type="FLOOD",
            include_prod_in_dev=include_prod_in_dev,
        )
        if hold_last_known:
            expired_rows = [
                r for r in self.list_reports(
                    now=now - hold_max_s,
                    environment=environment,
                    sim_session_id=sim_session_id,
                    status="expired",
                    hazard_type="FLOOD",
                    include_prod_in_dev=include_prod_in_dev,
                )
                if int(r.get("is_official") or 0) == 1 or int(r.get("corroborated_count") or 0) >= 2
            ]
            rows = rows + expired_rows + [
                r for r in self.list_reports(
                    now=now - hold_max_s,
                    environment=environment,
                    sim_session_id=sim_session_id,
                    status="verified",
                    hazard_type="FLOOD",
                    include_prod_in_dev=include_prod_in_dev,
                )
                if float(r["expires_at_epoch"]) <= now
            ]
        depths: dict[tuple[float, float], float] = {}
        for r in rows:
            age = now - float(r["created_at_epoch"])
            held = hold_last_known and (
                r.get("status") == "expired" or float(r["expires_at_epoch"]) <= now or age >= self.verified_ttl_s
            )
            if held:
                if not (0.0 <= age < hold_max_s):
                    continue
            elif not (0.0 <= age < self.verified_ttl_s):
                continue
            lat, lon = r["latitude"], r["longitude"]
            depth_m = float(r["depth_m"])
            if lat is None or lon is None or not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                continue
            if not math.isfinite(depth_m) or depth_m <= 0.0:
                continue
            decayed = depth_m if held else depth_m * math.exp(-self.decay_per_min * age / 60.0)
            point = (float(lat), float(lon))
            depths[point] = max(depths.get(point, 0.0), decayed)
        return depths

    def list_reports(
        self,
        *,
        now: float | None = None,
        environment: str = "prod",
        sim_session_id: str | None = None,
        status: str | None = None,
        hazard_type: str | None = None,
        include_prod_in_dev: bool = False,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        ts = now if now is not None else time.time()
        clauses: list[str] = ["expires_at_epoch > ?"]
        params: list[Any] = [ts]

        if environment == "prod":
            clauses.append("environment = 'prod'")
        elif include_prod_in_dev:
            clauses.append("(environment = 'prod' OR (environment = 'dev' AND sim_session_id = ?))")
            params.append((sim_session_id or "default_dev").strip())
        else:
            clauses.append("environment = 'dev' AND sim_session_id = ?")
            params.append((sim_session_id or "default_dev").strip())

        if status:
            clauses.append("status = ?")
            params.append(status)
        else:
            clauses.append("status IN ('pending', 'verified')")

        if hazard_type:
            clauses.append("hazard_type = ?")
            params.append(hazard_type.upper())

        params.append(limit)
        sql = f"SELECT * FROM hazard_reports WHERE {' AND '.join(clauses)} ORDER BY created_at_epoch DESC LIMIT ?"
        with self.db.read_conn() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def clear_dev_session(self, sim_session_id: str) -> int:
        """Delete simulated hazards for a specific dev session without touching prod."""
        with self.db.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM hazard_reports WHERE environment = 'dev' AND sim_session_id = ?",
                (sim_session_id.strip(),),
            )
        return cur.rowcount

    def purge_expired(self, now: float | None = None, *, dev_max_age_s: float = 21600.0) -> int:
        ts = now if now is not None else time.time()
        with self.db.transaction() as conn:
            cur1 = conn.execute(
                """
                UPDATE hazard_reports SET status = 'expired'
                WHERE status IN ('pending', 'verified') AND expires_at_epoch <= ?
                """,
                (ts,),
            )
            cur2 = conn.execute(
                "DELETE FROM hazard_reports WHERE environment = 'dev' AND created_at_epoch < ?",
                (ts - dev_max_age_s,),
            )
            # Also purge expired auth sessions and aged weather snapshots (>7 days) to prevent unbounded DB growth.
            conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (ts,))
            conn.execute("DELETE FROM weather_snapshots WHERE fetched_at_epoch < ?", (ts - 7 * 86400.0,))
        return cur1.rowcount + cur2.rowcount

    @staticmethod
    def _counts_in_conn(
        conn: Any,
        environment: str,
        sim_session_id: str | None,
        now: float,
    ) -> dict[str, int]:
        if environment == "prod":
            rows = conn.execute(
                """
                SELECT status, COUNT(*) AS cnt FROM hazard_reports
                WHERE environment = 'prod' AND status IN ('pending', 'verified') AND expires_at_epoch > ?
                GROUP BY status
                """,
                (now,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT status, COUNT(*) AS cnt FROM hazard_reports
                WHERE environment = 'dev' AND sim_session_id = ? AND status IN ('pending', 'verified') AND expires_at_epoch > ?
                GROUP BY status
                """,
                (sim_session_id, now),
            ).fetchall()
        out = {"pending": 0, "verified": 0}
        for r in rows:
            out[r["status"]] = int(r["cnt"])
        return out

    @staticmethod
    def _row_to_hazard(row: Any) -> HazardReport:
        try:
            edges = json.loads(row["edge_ids_json"] or "[]")
        except Exception:
            edges = []
        return HazardReport(
            street=str(row["street_name"]),
            depth_m=float(row["depth_m"]),
            severity=str(row["severity"]),
            timestamp=float(row["created_at_epoch"]),
            latitude=float(row["latitude"]) if row["latitude"] is not None else None,
            longitude=float(row["longitude"]) if row["longitude"] is not None else None,
            confidence=float(row["confidence"]),
            is_official_bulletin=bool(row["is_official"]),
            verified=(row["status"] == "verified"),
            consensus_probability=float(row["consensus_probability"]),
            edge_ids=edges,
            hazard_type=str(row["hazard_type"]).upper(),
            reporter_id=str(row["reporter_id"]),
        )


class WeatherSnapshotRepository:
    """Stores live weather/tide fetches for provenance & stale-data fallback."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def save_snapshot(
        self,
        *,
        provider: str,
        area_id: str = "binh_thanh",
        fetched_at_epoch: float,
        valid_at_epoch: float,
        rainfall_1h_mm: float | None,
        tide_level_m: float | None,
        effective_drainage_mm_h: float | None,
        model_status: str | None,
        is_stale: bool = False,
        raw_payload: dict[str, Any] | None = None,
    ) -> int:
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO weather_snapshots (
                    provider, area_id, fetched_at_epoch, valid_at_epoch,
                    rainfall_1h_mm, tide_level_m, effective_drainage_mm_h,
                    model_status, is_stale, raw_payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    provider,
                    area_id,
                    float(fetched_at_epoch),
                    float(valid_at_epoch),
                    rainfall_1h_mm,
                    tide_level_m,
                    effective_drainage_mm_h,
                    model_status,
                    1 if is_stale else 0,
                    json.dumps(raw_payload or {}, ensure_ascii=False),
                ),
            )
            return int(cur.lastrowid)

    def get_latest(self, *, provider: str | None = None, area_id: str = "binh_thanh") -> dict[str, Any] | None:
        with self.db.read_conn() as conn:
            if provider:
                row = conn.execute(
                    """
                    SELECT * FROM weather_snapshots
                    WHERE provider = ? AND area_id = ?
                    ORDER BY fetched_at_epoch DESC LIMIT 1
                    """,
                    (provider, area_id),
                ).fetchone()
            else:
                row = conn.execute(
                    """
                    SELECT * FROM weather_snapshots
                    WHERE area_id = ?
                    ORDER BY fetched_at_epoch DESC LIMIT 1
                    """,
                    (area_id,),
                ).fetchone()
        return dict(row) if row else None


class RssArticleRepository:
    """Stores real crawled flood news articles deduplicated by GUID."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def upsert_article(self, article: dict[str, Any]) -> str:
        art_id = str(article.get("id") or f"rss_{uuid.uuid4().hex[:12]}")
        guid = str(article["guid"])
        now = float(article.get("fetched_at_epoch") or time.time())
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO rss_articles (
                    id, source_name, guid, url, title, published_at, fetched_at_epoch,
                    parsed_street, parsed_hazard_type, parsed_depth_m,
                    latitude, longitude, confidence, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(guid) DO UPDATE SET
                    title = excluded.title,
                    parsed_street = COALESCE(excluded.parsed_street, rss_articles.parsed_street),
                    parsed_hazard_type = COALESCE(excluded.parsed_hazard_type, rss_articles.parsed_hazard_type),
                    parsed_depth_m = COALESCE(excluded.parsed_depth_m, rss_articles.parsed_depth_m),
                    latitude = COALESCE(excluded.latitude, rss_articles.latitude),
                    longitude = COALESCE(excluded.longitude, rss_articles.longitude),
                    confidence = MAX(excluded.confidence, rss_articles.confidence),
                    status = excluded.status
                """,
                (
                    art_id,
                    str(article["source_name"]),
                    guid,
                    str(article.get("url", "")),
                    str(article["title"]),
                    str(article.get("published_at", "")),
                    now,
                    article.get("parsed_street"),
                    article.get("parsed_hazard_type"),
                    article.get("parsed_depth_m"),
                    article.get("latitude"),
                    article.get("longitude"),
                    float(article.get("confidence", 0.0)),
                    str(article.get("status", "new")),
                ),
            )
            row = conn.execute("SELECT id FROM rss_articles WHERE guid = ?", (guid,)).fetchone()
        return str(row["id"])

    def list_recent(self, *, statuses: tuple[str, ...] = ("matched", "published"), limit: int = 20) -> list[dict[str, Any]]:
        placeholders = ",".join("?" for _ in statuses)
        with self.db.read_conn() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM rss_articles
                WHERE status IN ({placeholders})
                ORDER BY fetched_at_epoch DESC LIMIT ?
                """,
                (*statuses, limit),
            ).fetchall()
        return [dict(r) for r in rows]


class TripFeedbackRepository:
    """Stores post-trip ground-truth flood verifications for model calibration."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def create_feedback(
        self,
        *,
        user_id: str | None,
        environment: str,
        origin_lat: float,
        origin_lon: float,
        dest_lat: float,
        dest_lon: float,
        vehicle_tier: str,
        h_safe_m: float,
        predicted_max_depth_m: float,
        actual_condition: str,
        actual_depth_cm: float | None = None,
        comment: str = "",
        edge_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        if environment not in ("prod", "dev"):
            raise ValueError("environment không hợp lệ.")
        if actual_condition not in ("dry", "shallow", "deep", "impassable"):
            raise ValueError("actual_condition phải là dry, shallow, deep hoặc impassable.")
        now = time.time()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO trip_feedback (
                    user_id, environment, origin_lat, origin_lon, dest_lat, dest_lon,
                    vehicle_tier, h_safe_m, predicted_max_depth_m, actual_condition,
                    actual_depth_cm, comment, edge_ids_json, created_at_epoch
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    environment,
                    float(origin_lat),
                    float(origin_lon),
                    float(dest_lat),
                    float(dest_lon),
                    vehicle_tier,
                    float(h_safe_m),
                    float(predicted_max_depth_m),
                    actual_condition,
                    float(actual_depth_cm) if actual_depth_cm is not None else None,
                    comment.strip(),
                    json.dumps(edge_ids or [], ensure_ascii=False),
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM trip_feedback WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)

    def list_recent(self, *, environment: str = "prod", limit: int = 50) -> list[dict[str, Any]]:
        with self.db.read_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM trip_feedback WHERE environment = ? ORDER BY created_at_epoch DESC LIMIT ?",
                (environment, limit),
            ).fetchall()
        return [dict(r) for r in rows]
