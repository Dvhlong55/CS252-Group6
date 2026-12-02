-- SmartRoute Production Relational Schema (SQLite WAL / PostgreSQL-compatible SQL)
-- Version: 001_initial_schema

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'moderator', 'dev')),
    preferred_lang TEXT NOT NULL DEFAULT 'vi' CHECK (preferred_lang IN ('vi', 'en')),
    default_vehicle_id TEXT,
    trust_score REAL NOT NULL DEFAULT 0.80,
    created_at TEXT NOT NULL,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at REAL NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS vehicles (
    id TEXT PRIMARY KEY,
    brand TEXT NOT NULL,
    model TEXT NOT NULL,
    tier TEXT NOT NULL CHECK (tier IN ('SCOOTER_AUTO', 'MOTORBIKE_MANUAL', 'SEDAN', 'SUV')),
    h_safe_m REAL NOT NULL CHECK (h_safe_m >= 0.05 AND h_safe_m <= 1.50),
    ground_clearance_mm INTEGER NOT NULL DEFAULT 150,
    air_intake_mm INTEGER NOT NULL DEFAULT 300,
    source TEXT NOT NULL DEFAULT 'catalog' CHECK (source IN ('catalog', 'user_custom')),
    owner_user_id TEXT REFERENCES users(id) ON DELETE CASCADE,
    is_verified INTEGER NOT NULL DEFAULT 1 CHECK (is_verified IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS unlisted_vehicle_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query_text TEXT NOT NULL UNIQUE,
    chosen_tier TEXT NOT NULL CHECK (chosen_tier IN ('SCOOTER_AUTO', 'MOTORBIKE_MANUAL', 'SEDAN', 'SUV')),
    h_safe_m REAL NOT NULL,
    requested_by TEXT REFERENCES users(id) ON DELETE SET NULL,
    request_count INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    first_seen_at REAL NOT NULL,
    last_seen_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS hazard_reports (
    id TEXT PRIMARY KEY,
    environment TEXT NOT NULL DEFAULT 'prod' CHECK (environment IN ('prod', 'dev')),
    sim_session_id TEXT,
    reporter_id TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'crowd' CHECK (source_type IN ('crowd', 'official', 'rss', 'sim')),
    raw_text TEXT NOT NULL DEFAULT '',
    street_name TEXT NOT NULL,
    hazard_type TEXT NOT NULL DEFAULT 'FLOOD',
    depth_m REAL NOT NULL DEFAULT 0.0,
    severity TEXT NOT NULL DEFAULT 'MEDIUM',
    latitude REAL,
    longitude REAL,
    edge_ids_json TEXT NOT NULL DEFAULT '[]',
    confidence REAL NOT NULL DEFAULT 0.80,
    consensus_probability REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'verified', 'expired', 'rejected')),
    is_official INTEGER NOT NULL DEFAULT 0 CHECK (is_official IN (0, 1)),
    corroborated_count INTEGER NOT NULL DEFAULT 1,
    anomaly_flag TEXT,
    created_at_epoch REAL NOT NULL,
    expires_at_epoch REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS weather_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL,
    area_id TEXT NOT NULL DEFAULT 'binh_thanh',
    fetched_at_epoch REAL NOT NULL,
    valid_at_epoch REAL NOT NULL,
    rainfall_1h_mm REAL,
    tide_level_m REAL,
    effective_drainage_mm_h REAL,
    model_status TEXT,
    is_stale INTEGER NOT NULL DEFAULT 0 CHECK (is_stale IN (0, 1)),
    raw_payload_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS rss_articles (
    id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    guid TEXT NOT NULL UNIQUE,
    url TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    published_at TEXT NOT NULL DEFAULT '',
    fetched_at_epoch REAL NOT NULL,
    parsed_street TEXT,
    parsed_hazard_type TEXT,
    parsed_depth_m REAL,
    latitude REAL,
    longitude REAL,
    confidence REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'matched', 'ignored', 'published'))
);

CREATE TABLE IF NOT EXISTS trip_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    environment TEXT NOT NULL DEFAULT 'prod' CHECK (environment IN ('prod', 'dev')),
    origin_lat REAL NOT NULL,
    origin_lon REAL NOT NULL,
    dest_lat REAL NOT NULL,
    dest_lon REAL NOT NULL,
    vehicle_tier TEXT NOT NULL,
    h_safe_m REAL NOT NULL,
    predicted_max_depth_m REAL NOT NULL DEFAULT 0.0,
    actual_condition TEXT NOT NULL CHECK (actual_condition IN ('dry', 'shallow', 'deep', 'impassable')),
    actual_depth_cm REAL,
    comment TEXT NOT NULL DEFAULT '',
    edge_ids_json TEXT NOT NULL DEFAULT '[]',
    created_at_epoch REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS saved_places (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    address TEXT NOT NULL DEFAULT '',
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    created_at TEXT NOT NULL
);

-- Performance & data-isolation indexes
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id, expires_at);
CREATE INDEX IF NOT EXISTS idx_vehicles_search ON vehicles(brand, model, tier);
CREATE INDEX IF NOT EXISTS idx_vehicles_owner ON vehicles(owner_user_id, source);
CREATE INDEX IF NOT EXISTS idx_hazard_active ON hazard_reports(environment, status, expires_at_epoch, hazard_type);
CREATE INDEX IF NOT EXISTS idx_hazard_geo ON hazard_reports(environment, sim_session_id, latitude, longitude, created_at_epoch);
CREATE INDEX IF NOT EXISTS idx_hazard_reporter ON hazard_reports(environment, reporter_id, created_at_epoch);
CREATE INDEX IF NOT EXISTS idx_weather_latest ON weather_snapshots(provider, area_id, valid_at_epoch DESC);
CREATE INDEX IF NOT EXISTS idx_rss_status ON rss_articles(status, fetched_at_epoch DESC);
CREATE INDEX IF NOT EXISTS idx_feedback_env ON trip_feedback(environment, created_at_epoch DESC);
CREATE INDEX IF NOT EXISTS idx_saved_places_user ON saved_places(user_id);
CREATE TABLE IF NOT EXISTS shared_rain (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    intensity REAL NOT NULL,
    expires_at REAL NOT NULL
);
