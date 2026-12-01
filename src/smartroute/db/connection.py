"""Thread-safe SQLite WAL database manager with migrations and catalog seeding."""

from __future__ import annotations

import os
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from smartroute.crowd_consensus.dataset import VEHICLE_CATALOG

SCHEMA_VERSION = "001_initial_schema"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
DEFAULT_DB_PATH = Path(__file__).resolve().parents[3] / "data" / "smartroute.db"


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower().strip()).strip("_")
    return slug or "item"


class Database:
    """Relational SQLite (WAL) database handle with explicit ACID transactions."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        raw_path = db_path or os.environ.get("SMARTROUTE_DB_PATH") or DEFAULT_DB_PATH
        self.db_path = Path(raw_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=10.0,
            isolation_level=None,  # Explicit transaction control
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    @contextmanager
    def read_conn(self) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Run a serialized write transaction using BEGIN IMMEDIATE."""
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        with self.transaction() as conn:
            # Execute DDL statements safely inside the connection
            for stmt in _split_sql_statements(schema_sql):
                conn.execute(stmt)
            row = conn.execute(
                "SELECT version FROM schema_migrations WHERE version = ?",
                (SCHEMA_VERSION,),
            ).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                    (SCHEMA_VERSION, _utc_iso()),
                )
        self.seed_vehicle_catalog()

    def seed_vehicle_catalog(self) -> int:
        """Idempotently populate the vehicles table from VEHICLE_CATALOG."""
        now_iso = _utc_iso()
        inserted = 0
        with self.transaction() as conn:
            for idx, item in enumerate(VEHICLE_CATALOG):
                brand = str(item["brand"]).strip()
                model = str(item["model"]).strip()
                veh_id = f"cat_{idx:03d}_{_slugify(brand)}_{_slugify(model)}"
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO vehicles (
                        id, brand, model, tier, h_safe_m,
                        ground_clearance_mm, air_intake_mm,
                        source, owner_user_id, is_verified, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'catalog', NULL, 1, ?)
                    """,
                    (
                        veh_id,
                        brand,
                        model,
                        str(item["tier"]),
                        float(item["h_safe_m"]),
                        int(item.get("ground_clearance_mm", 150)),
                        int(item.get("air_intake_mm", 350)),
                        now_iso,
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1
        return inserted


def _split_sql_statements(sql: str) -> list[str]:
    """Split a DDL file into individual statements while stripping comment lines."""
    lines = [ln for ln in sql.splitlines() if not ln.lstrip().startswith("--")]
    cleaned = "\n".join(lines)
    return [stmt.strip() for stmt in cleaned.split(";") if stmt.strip()]
