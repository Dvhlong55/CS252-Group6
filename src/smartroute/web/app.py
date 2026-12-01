"""SmartRoute Production FastAPI Application with strict User Mode vs. Dev Mode isolation."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import mimetypes
import re
import secrets
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any
from urllib.parse import parse_qs

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from flood_predictor.demo_hydrology import compute_hydrology_snapshot
from smartroute.crowd_consensus.clearance import DEFAULT_TIER_H_SAFE
from smartroute.crowd_consensus.filter import HazardReport
from smartroute.ingestion import BackgroundIngestionScheduler
from smartroute.routing.types import Vehicle


def _routing_area_id() -> str | None:
    try:
        from smartroute.routing.areas import default_area_id

        return default_area_id()
    except Exception:
        return None

from .config import ROOT_DIR, WebSettings
from .rate_limit import SlidingWindowRateLimiter
from .services import (
    CITYWIDE_GEOCODER_AVAILABLE,
    LANDMARKS,
    VN_TZ,
    RuntimeResources,
    _path_coverage,
    _qualify_safety,
    parse_local_datetime,
    resolve_endpoint,
)

# Ensure Windows Registry never overrides .css/.js MIME types under X-Content-Type-Options: nosniff
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/json", ".json")
mimetypes.add_type("application/manifest+json", ".webmanifest")

SESSION_COOKIE = "sr_session"
DEVICE_COOKIE = "sr_device"
DEV_KEY_COOKIE = "sr_dev_key"

DEV_MOCK_RSS_ARTICLES: list[dict[str, Any]] = [
    {
        "id": "sim_rss_1",
        "source": "Tuổi Trẻ Online (DEV MOCK)",
        "timestamp": "17:15 · 21/11/2026",
        "headline": "Đường D2 (Nguyễn Gia Trí) ngập sâu hơn 30cm, sinh viên bì bõm dắt xe chết máy",
        "street": "Nguyễn Gia Trí (D2)",
        "depth_cm": 32.0,
        "hazard_type": "FLOOD",
        "lat": 10.8033,
        "lon": 106.7161,
        "verified": True,
    },
    {
        "id": "sim_rss_2",
        "source": "VnExpress (DEV MOCK)",
        "timestamp": "17:20 · 21/11/2026",
        "headline": "Tuyến Ung Văn Khiêm ngập sâu nửa bánh xe giờ tan tầm, giao thông ùn tắc kéo dài",
        "street": "Ung Văn Khiêm",
        "depth_cm": 35.0,
        "hazard_type": "FLOOD",
        "lat": 10.8068,
        "lon": 106.7180,
        "verified": True,
    },
    {
        "id": "sim_rss_3",
        "source": "Thanh Niên (DEV MOCK)",
        "timestamp": "16:50 · 21/11/2026",
        "headline": "Triều cường dâng cao gây ngập 40cm dưới chân cầu Bình Triệu (Quốc lộ 13)",
        "street": "Quốc lộ 13",
        "depth_cm": 40.0,
        "hazard_type": "FLOOD",
        "lat": 10.8166,
        "lon": 106.7118,
        "verified": True,
    },
]


# --- Pydantic Schemas ---

class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)
    preferred_lang: str = Field(default="vi")


class LoginRequest(BaseModel):
    username: str
    password: str


class PreferencesUpdateRequest(BaseModel):
    preferred_lang: str | None = None
    default_vehicle_id: str | None = None


class SavedPlaceRequest(BaseModel):
    label: str = Field(..., min_length=1, max_length=80)
    address: str = Field(default="", max_length=240)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class CustomVehicleRequest(BaseModel):
    brand: str = Field(default="Tự nhập", max_length=60)
    model: str = Field(..., min_length=1, max_length=80)
    tier: str = Field(default="SCOOTER_AUTO")
    h_safe_cm: float = Field(..., ge=5.0, le=150.0)


class HazardSubmitRequest(BaseModel):
    text: str = Field(..., min_length=2, max_length=500)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    is_official: bool = Field(default=False)


class DevHazardSubmitRequest(BaseModel):
    text: str | None = None
    street: str | None = None
    hazard_type: str = Field(default="FLOOD")
    depth_cm: float = Field(default=35.0, ge=0.0, le=200.0)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    is_official: bool = Field(default=False)
    sim_session_id: str = Field(default="default_dev", min_length=1, max_length=64)


class DevSafetyBufferRequest(BaseModel):
    orig: str = "hang_xanh"
    dest: str = "ftu2"
    orig_lat: float | None = None
    orig_lon: float | None = None
    dest_lat: float | None = None
    dest_lon: float | None = None
    date: str = ""
    time: str = ""
    veh: str = "SCOOTER_AUTO"
    tier: str = "SCOOTER_AUTO"
    custom_h: float | None = None
    rain_surge_mm_h: float = Field(default=120.0, ge=0.0, le=500.0)
    surge_pre_min: float = Field(default=30.0, ge=0.0, le=180.0)
    surge_duration_min: float = Field(default=120.0, ge=1.0, le=360.0)
    lookahead_distance_m: float = Field(default=1500.0, ge=100.0, le=10000.0)
    progress_ratio: float | None = Field(default=None, ge=0.0, le=0.95)
    edges: list[str] = Field(default_factory=list)
    arrival_times: list[float] = Field(default_factory=list)


class TripFeedbackRequest(BaseModel):
    origin_lat: float = Field(..., ge=-90.0, le=90.0)
    origin_lon: float = Field(..., ge=-180.0, le=180.0)
    dest_lat: float = Field(..., ge=-90.0, le=90.0)
    dest_lon: float = Field(..., ge=-180.0, le=180.0)
    vehicle_tier: str = "SCOOTER_AUTO"
    h_safe_m: float = Field(default=0.20, ge=0.05, le=1.50)
    predicted_max_depth_m: float = Field(default=0.0, ge=0.0, le=5.0)
    actual_condition: str = Field(..., pattern="^(dry|shallow|deep|impassable)$")
    actual_depth_cm: float | None = Field(default=None, ge=0.0, le=200.0)
    comment: str = Field(default="", max_length=500)
    edge_ids: list[str] = Field(default_factory=list)


class ParseQueryRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=400)


class DevUnlockRequest(BaseModel):
    dev_key: str | None = None
    username: str | None = None
    password: str | None = None


class TranslateRequest(BaseModel):
    text: str = Field(default="")
    texts: list[str] | None = None
    source: str = Field(default="vi")
    target: str = Field(default="en")


class HfAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)
    mode: str = Field(default="auto")


async def _extract_request_params(request: Request) -> dict[str, Any]:
    """Merge query parameters with optional JSON or form-urlencoded request body."""
    params: dict[str, Any] = dict(request.query_params)
    if request.method in ("POST", "PUT", "PATCH"):
        raw_bytes = await request.body()
        raw_text = raw_bytes.decode("utf-8", errors="ignore").strip()
        if raw_text:
            if raw_text.startswith("{"):
                try:
                    body = json.loads(raw_text)
                    if isinstance(body, dict):
                        params.update(body)
                        return params
                except json.JSONDecodeError:
                    pass
            parsed_qs = parse_qs(raw_text, keep_blank_values=True)
            for k, v in parsed_qs.items():
                params[k] = v[0] if len(v) == 1 else v
    return params


def _param_str(params: dict[str, Any], key: str, default: str = "") -> str:
    val = params.get(key, default)
    if isinstance(val, list):
        return str(val[0]) if val else default
    return default if val is None else str(val)


def _param_opt_float(params: dict[str, Any], key: str) -> float | None:
    raw = _param_str(params, key, "").strip()
    if not raw:
        return None
    return float(raw)


# --- Helpers ---

def _parse_local_dt(date_str: str | None, time_str: str | None, *, default_now: bool) -> datetime:
    if default_now and not date_str and not time_str:
        return datetime.now(VN_TZ)
    now_vn = datetime.now(VN_TZ)
    eff_date = (date_str or "").strip() or now_vn.strftime("%Y-%m-%d")
    eff_time = (time_str or "").strip() or now_vn.strftime("%H:%M")
    day = datetime.strptime(eff_date, "%Y-%m-%d").date()
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", eff_time):
        raise ValueError("Giờ khởi hành phải có dạng HH:MM.")
    h, m = map(int, eff_time.split(":"))
    return datetime(day.year, day.month, day.day, h, m, tzinfo=VN_TZ)


def _extract_session_token(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        tok = auth[7:].strip()
        if tok:
            return tok
    return request.cookies.get(SESSION_COOKIE)


def _normalize_custom_h(raw_h: float | None) -> float | None:
    if raw_h is None:
        return None
    if not math.isfinite(raw_h) or raw_h < 0.05:
        raise ValueError("Ngưỡng ngập cần là số hữu hạn từ 0.05 m (5 cm).")
    return raw_h / 100.0 if raw_h > 2.0 else raw_h


def _edge_coords_latlon(graph: Any, edge_id: str | None) -> list[list[float]] | None:
    if not edge_id or graph is None or not hasattr(graph, "edges") or not hasattr(graph, "nodes"):
        return None
    try:
        parts = str(edge_id).split(":")
        if len(parts) != 3:
            return None
        u, v, k = int(parts[0]), int(parts[1]), int(parts[2])
        if (u, v, k) not in graph.edges:
            return None
        geom = graph.edges[u, v, k].get("geometry")
        if geom is not None:
            return [[round(float(y), 6), round(float(x), 6)] for x, y in geom.coords]
        return [
            [round(float(graph.nodes[u]["y"]), 6), round(float(graph.nodes[u]["x"]), 6)],
            [round(float(graph.nodes[v]["y"]), 6), round(float(graph.nodes[v]["x"]), 6)],
        ]
    except Exception:
        return None


def _edge_midpoint_latlon(graph: Any, edge_id: str | None) -> list[float] | None:
    coords = _edge_coords_latlon(graph, edge_id)
    if not coords:
        return None
    return coords[len(coords) // 2]


def _node_latlon(graph: Any, node_id: int | None) -> list[float] | None:
    if node_id is None or graph is None or not hasattr(graph, "nodes"):
        return None
    if node_id in graph.nodes:
        node = graph.nodes[node_id]
        return [round(float(node["y"]), 6), round(float(node["x"]), 6)]
    return None


def create_app(
    settings: WebSettings | None = None,
    resources: RuntimeResources | None = None,
) -> FastAPI:
    cfg = settings or WebSettings.from_env()
    res = resources or RuntimeResources(cfg)
    limiter = SlidingWindowRateLimiter()
    scheduler = BackgroundIngestionScheduler(res)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if cfg.enable_scheduler:
            # Warm up OSMnx graph in background so first route request responds fast
            threading.Thread(
                target=lambda: (res.graph, res.m5_available),
                name="smartroute-warmup",
                daemon=True,
            ).start()
            scheduler.start()
        try:
            yield
        finally:
            scheduler.stop()

    app = FastAPI(
        title="SmartRoute Urban Flood Navigation API",
        version="2.0.0",
        lifespan=lifespan,
        docs_url="/api/dev/docs" if cfg.enable_dev_mode else None,
        redoc_url=None,
        openapi_url="/api/dev/openapi.json" if cfg.enable_dev_mode else None,
    )
    app.state.settings = cfg
    app.state.resources = res
    app.state.limiter = limiter
    app.state.scheduler = scheduler

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Dev-Key", "X-Device-Id"],
    )

    _cookie_secret = (cfg.dev_key or secrets.token_hex(32)).encode("utf-8")

    def _is_secure_request(request: Request) -> bool:
        forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        return request.url.scheme == "https" or forwarded_proto == "https"

    def _dev_cookie_token() -> str:
        if not cfg.dev_key:
            return ""
        return hmac.new(
            cfg.dev_key.encode("utf-8"),
            b"smartroute-dev-cookie-v1",
            hashlib.sha256,
        ).hexdigest()

    def _is_valid_dev_credential(request: Request) -> bool:
        if not cfg.dev_key:
            return False
        header_key = request.headers.get("X-Dev-Key", "").strip()
        if header_key and hmac.compare_digest(header_key, cfg.dev_key):
            return True
        cookie_val = request.cookies.get(DEV_KEY_COOKIE, "").strip()
        expected_cookie = _dev_cookie_token()
        if cookie_val and expected_cookie and hmac.compare_digest(cookie_val, expected_cookie):
            return True
        return False

    def _sign_device_cookie(raw_id: str) -> str:
        sig = hmac.new(_cookie_secret, f"dev:{raw_id}".encode("utf-8"), hashlib.sha256).hexdigest()[:16]
        return f"{raw_id}.{sig}"

    def _verify_device_cookie(val: str) -> str | None:
        if "." not in val:
            return None
        raw_id, sig = val.rsplit(".", 1)
        if not raw_id or not sig:
            return None
        expected = hmac.new(_cookie_secret, f"dev:{raw_id}".encode("utf-8"), hashlib.sha256).hexdigest()[:16]
        return raw_id if hmac.compare_digest(sig, expected) else None

    @app.middleware("http")
    async def security_and_device_cookie(request: Request, call_next):
        response: Response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        existing_cookie = request.cookies.get(DEVICE_COOKIE, "")
        if _verify_device_cookie(existing_cookie) is None:
            response.set_cookie(
                key=DEVICE_COOKIE,
                value=_sign_device_cookie(secrets.token_hex(16)),
                httponly=True,
                secure=_is_secure_request(request),
                samesite="lax",
                max_age=86400 * 365,
            )
        return response

    # Always ensure static directory exists and mount strictly scoped static directories
    cfg.static_dir.mkdir(parents=True, exist_ok=True)

    @app.get("/sw.js", include_in_schema=False)
    @app.get("/static/sw.js", include_in_schema=False)
    def serve_service_worker():
        sw_path = cfg.static_dir / "sw.js"
        if sw_path.is_file():
            return FileResponse(
                sw_path,
                media_type="application/javascript",
                headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"},
            )
        raise HTTPException(status_code=404, detail="Service worker unavailable.")

    app.mount("/static", StaticFiles(directory=str(cfg.static_dir)), name="static")
    if cfg.assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(cfg.assets_dir)), name="assets")

    # --- Auth & Access Dependencies ---

    def get_optional_user(request: Request) -> dict[str, Any] | None:
        return res.users.get_user_by_session(_extract_session_token(request))

    def get_current_user(user: dict[str, Any] | None = Depends(get_optional_user)) -> dict[str, Any]:
        if user is None:
            raise HTTPException(status_code=401, detail="Vui lòng đăng nhập để sử dụng tính năng này.")
        return user

    def get_reporter_fingerprint(request: Request, user: dict[str, Any] | None = Depends(get_optional_user)) -> str:
        if user is not None:
            return f"user:{user['id']}"
        client_ip = request.client.host if request.client else "unknown"
        explicit_dev = request.headers.get("X-Device-Id", "").strip()
        cookie_dev = _verify_device_cookie(request.cookies.get(DEVICE_COOKIE, "").strip()) or ""
        if explicit_dev:
            raw = f"{client_ip}:{explicit_dev}"
        elif cookie_dev:
            raw = f"cookie:{cookie_dev}"
        else:
            raw = f"ip:{client_ip}"
        digest = hmac.new(_cookie_secret, raw.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
        return f"devfp:{digest}"

    def require_dev_access(
        request: Request,
        user: dict[str, Any] | None = Depends(get_optional_user),
    ) -> dict[str, Any]:
        """Dual-gate Dev Mode access: requires enable_dev_mode + (role=='dev' OR valid X-Dev-Key)."""
        if not cfg.enable_dev_mode:
            raise HTTPException(
                status_code=403,
                detail="Dev Simulation Mode đang tắt trên máy chủ này.",
            )
        if user is not None and user.get("role") == "dev":
            return {"via": "role", "user": user}

        if cfg.dev_key:
            if _is_valid_dev_credential(request):
                return {"via": "dev_key", "user": user}
            raise HTTPException(
                status_code=403,
                detail="Cần tài khoản role 'dev' hoặc X-Dev-Key hợp lệ để truy cập Dev Mode.",
            )

        if cfg.env == "development":
            return {"via": "local_development", "user": user}

        raise HTTPException(
            status_code=403,
            detail="Cần tài khoản role 'dev' hoặc cấu hình SMARTROUTE_DEV_KEY để truy cập Dev Mode.",
        )

    def enforce_rate_limit(request: Request, bucket: str, limit: int, window_s: float) -> None:
        # Always key rate limits by client IP so rotating X-Device-Id headers cannot bypass throttling.
        client_key = request.client.host if request.client else "unknown"
        allowed, retry_after = limiter.allow(bucket, client_key, limit=limit, window_seconds=window_s)
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail=f"Quá nhiều yêu cầu. Vui lòng thử lại sau {retry_after} giây.",
                headers={"Retry-After": str(retry_after)},
            )

    # =========================================================================
    # HTML ENTRYPOINTS (Strictly Scoped — No Repo Root Leakage)
    # =========================================================================

    @app.get("/", include_in_schema=False)
    def serve_user_ui():
        integrated_html = ROOT_DIR / "smartroute_demo.html"
        if integrated_html.is_file():
            return FileResponse(
                integrated_html,
                headers={"X-SmartRoute-Mode": "user", "Cache-Control": "no-store"},
            )
        user_html = cfg.static_dir / "user.html"
        if user_html.is_file():
            return FileResponse(
                user_html,
                headers={"X-SmartRoute-Mode": "user", "Cache-Control": "no-store"},
            )
        raise HTTPException(status_code=404, detail="Frontend chưa được khởi tạo.")

    @app.get("/smartroute_demo.html", include_in_schema=False)
    def serve_integrated_demo_html():
        integrated_html = ROOT_DIR / "smartroute_demo.html"
        if integrated_html.is_file():
            return FileResponse(
                integrated_html,
                headers={"X-SmartRoute-Mode": "user", "Cache-Control": "no-store"},
            )
        raise HTTPException(status_code=404, detail="Integrated frontend chưa được khởi tạo.")

    @app.get("/user-legacy", include_in_schema=False)
    def serve_legacy_user_ui():
        user_html = cfg.static_dir / "user.html"
        if user_html.is_file():
            return FileResponse(
                user_html,
                headers={"X-SmartRoute-Mode": "user", "Cache-Control": "no-store"},
            )
        raise HTTPException(status_code=404, detail="Legacy user frontend chưa được khởi tạo.")

    @app.get("/manifest.json", include_in_schema=False)
    def serve_pwa_manifest():
        manifest = ROOT_DIR / "manifest.json"
        if manifest.is_file():
            return FileResponse(manifest, media_type="application/manifest+json")
        raise HTTPException(status_code=404, detail="Manifest unavailable.")

    @app.get("/smartroute_icon.svg", include_in_schema=False)
    def serve_pwa_icon():
        icon = ROOT_DIR / "smartroute_icon.svg"
        if icon.is_file():
            return FileResponse(icon, media_type="image/svg+xml")
        raise HTTPException(status_code=404, detail="Icon unavailable.")

    @app.get("/favicon.ico", include_in_schema=False)
    def serve_favicon():
        for cand, media in (
            (ROOT_DIR / "favicon.ico", "image/x-icon"),
            (ROOT_DIR / "smartroute_icon.svg", "image/svg+xml"),
        ):
            if cand.is_file():
                return FileResponse(cand, media_type=media)
        raise HTTPException(status_code=404, detail="Favicon unavailable.")

    @app.get("/dev", include_in_schema=False)
    def serve_dev_ui(_gate: dict[str, Any] = Depends(require_dev_access)):
        dev_html = cfg.static_dir / "dev.html"
        if dev_html.is_file():
            return FileResponse(
                dev_html,
                headers={"X-SmartRoute-Mode": "dev", "Cache-Control": "no-store"},
            )
        fallback = ROOT_DIR / "smartroute_demo.html"
        if fallback.is_file():
            return FileResponse(
                fallback,
                headers={"X-SmartRoute-Mode": "dev", "Cache-Control": "no-store"},
            )
        raise HTTPException(status_code=404, detail="Dev frontend chưa được khởi tạo.")

    @app.get("/dev-login", include_in_schema=False)
    def serve_dev_login():
        if not cfg.enable_dev_mode:
            raise HTTPException(status_code=403, detail="Dev Simulation Mode đang tắt trên máy chủ này.")
        login_html = cfg.static_dir / "dev_login.html"
        if login_html.is_file():
            return FileResponse(login_html, headers={"Cache-Control": "no-store"})
        raise HTTPException(status_code=404, detail="Dev login page chưa sẵn sàng.")

    @app.post("/api/dev/auth/unlock")
    def unlock_dev_mode(request: Request, body: DevUnlockRequest, response: Response):
        enforce_rate_limit(request, "dev_unlock", 10, 600.0)
        if not cfg.enable_dev_mode:
            raise HTTPException(status_code=403, detail="Dev Simulation Mode đang tắt trên máy chủ này.")
        if body.dev_key and cfg.dev_key and hmac.compare_digest(body.dev_key.strip(), cfg.dev_key):
            response.set_cookie(
                DEV_KEY_COOKIE,
                _dev_cookie_token(),
                httponly=True,
                secure=_is_secure_request(request),
                samesite="lax",
                max_age=86400,
            )
            return {"unlocked": True, "via": "dev_key", "redirect": "/dev"}
        if body.username and body.password:
            user = res.users.authenticate(body.username, body.password)
            if user is not None and user.get("role") == "dev":
                token, _ = res.users.create_session(user["id"])
                response.set_cookie(
                    SESSION_COOKIE,
                    token,
                    httponly=True,
                    secure=_is_secure_request(request),
                    samesite="lax",
                    max_age=86400 * 7,
                )
                return {"unlocked": True, "via": "role", "user": user, "redirect": "/dev"}
        raise HTTPException(status_code=403, detail="Sai Dev Key hoặc tài khoản không có quyền dev.")

    @app.get("/api/v1/offline-graph", include_in_schema=False)
    def serve_offline_graph():
        """Lazy-loaded compact road graph strictly for offline PWA fallback."""
        graph_file = ROOT_DIR / "data" / "graph_compact.json"
        if graph_file.is_file():
            return FileResponse(graph_file, media_type="application/json")
        raise HTTPException(status_code=404, detail="Offline graph unavailable.")

    # =========================================================================
    # HEALTH & SYSTEM STATUS
    # =========================================================================

    @app.get("/healthz", include_in_schema=False)
    def hosting_health():
        # The app has initialized SQLite. Keep probes independent of optional models and network services.
        return {"status": "OK", "server": "fastapi"}

    @app.get("/api/v1/routing/area")
    def routing_area():
        """Which offline routing graph this server uses, for the map's initial view."""
        from smartroute.routing.areas import get_area

        spec = get_area()
        return {
            "area_id": spec.area_id,
            "label": spec.label,
            "map_center": list(spec.map_center),
            "map_zoom": spec.map_zoom,
            "elevation_available": spec.elevation_graph is not None,
            "m5_flood_area": "binh_thanh",
        }

    @app.get("/api/v1/health")
    def health_check():
        return {
            "status": "OK",
            "mode": "user",
            "ui_mode": "integrated_demo" if (ROOT_DIR / "smartroute_demo.html").is_file() else "legacy_user",
            "env": cfg.env,
            "dev_mode_enabled": cfg.enable_dev_mode,
            "db_ready": True,
            "db_path_name": cfg.db_path.name,
            "router_available": res.router_available,
            "routing_area": _routing_area_id(),
            "m5_available": res.m5_available,
            "citywide_geocoder_available": CITYWIDE_GEOCODER_AVAILABLE,
            "hf_analyzer_available": res.hf_analyzer is not None,
            "firebase_configured": res.firebase_configured,
            "scheduler": scheduler.status_dict(),
            "server_time_vn": datetime.now(VN_TZ).isoformat(),
        }

    # =========================================================================
    # AUTHENTICATION & USER PROFILE (DB-Backed)
    # =========================================================================

    @app.post("/api/v1/auth/register", status_code=201)
    def register_user(request: Request, body: RegisterRequest, response: Response):
        enforce_rate_limit(request, "auth_register", 10, 600.0)
        try:
            user = res.users.create_user(
                body.username,
                body.password,
                role="user",
                preferred_lang=body.preferred_lang,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        token, expires_at = res.users.create_session(user["id"])
        response.set_cookie(
            SESSION_COOKIE,
            token,
            httponly=True,
            secure=_is_secure_request(request),
            samesite="lax",
            max_age=86400 * 7,
        )
        return {"user": user, "token": token, "expires_at": expires_at}

    @app.post("/api/v1/auth/login")
    def login_user(request: Request, body: LoginRequest, response: Response):
        enforce_rate_limit(request, "auth_login", 20, 600.0)
        user = res.users.authenticate(body.username, body.password)
        if user is None:
            raise HTTPException(status_code=401, detail="Sai tên tài khoản hoặc mật khẩu.")
        token, expires_at = res.users.create_session(user["id"])
        response.set_cookie(
            SESSION_COOKIE,
            token,
            httponly=True,
            secure=_is_secure_request(request),
            samesite="lax",
            max_age=86400 * 7,
        )
        return {"user": user, "token": token, "expires_at": expires_at}

    @app.post("/api/v1/auth/logout")
    def logout_user(request: Request, response: Response):
        res.users.revoke_session(_extract_session_token(request))
        response.delete_cookie(SESSION_COOKIE)
        response.delete_cookie(DEV_KEY_COOKIE)
        return {"status": "LOGGED_OUT"}

    @app.post("/api/dev/auth/logout")
    def logout_dev(request: Request, response: Response):
        res.users.revoke_session(_extract_session_token(request))
        response.delete_cookie(SESSION_COOKIE)
        response.delete_cookie(DEV_KEY_COOKIE)
        return {"status": "LOGGED_OUT"}

    @app.get("/api/v1/me")
    def get_me(user: dict[str, Any] | None = Depends(get_optional_user)):
        if user is None:
            return {"authenticated": False, "user": None, "can_access_dev": False}
        return {
            "authenticated": True,
            "user": user,
            "can_access_dev": bool(cfg.enable_dev_mode and user.get("role") == "dev"),
            "saved_places": res.users.list_saved_places(user["id"]),
        }

    @app.put("/api/v1/me/preferences")
    def update_me_preferences(
        body: PreferencesUpdateRequest,
        user: dict[str, Any] = Depends(get_current_user),
    ):
        updated = res.users.update_preferences(
            user["id"],
            preferred_lang=body.preferred_lang,
            default_vehicle_id=body.default_vehicle_id,
        )
        return {"user": updated}

    @app.get("/api/v1/me/places")
    def list_my_places(user: dict[str, Any] = Depends(get_current_user)):
        return {"places": res.users.list_saved_places(user["id"])}

    @app.post("/api/v1/me/places", status_code=201)
    def add_my_place(body: SavedPlaceRequest, user: dict[str, Any] = Depends(get_current_user)):
        try:
            place = res.users.add_saved_place(
                user["id"], body.label, body.address, body.latitude, body.longitude
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"place": place}

    @app.delete("/api/v1/me/places/{place_id}")
    def delete_my_place(place_id: int, user: dict[str, Any] = Depends(get_current_user)):
        deleted = res.users.delete_saved_place(user["id"], place_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Không tìm thấy địa điểm.")
        return {"deleted": True}

    # =========================================================================
    # USER MODE API (/api/v1/*) — STRICT REAL DATA & PROD DB ONLY
    # =========================================================================

    @app.get("/api/v1/vehicles")
    def list_or_search_vehicles(
        q: str = Query(default=""),
        tier: str = Query(default="SCOOTER_AUTO"),
        user: dict[str, Any] | None = Depends(get_optional_user),
    ):
        uid = user["id"] if user else None
        if q.strip():
            matched, suggestions = res.vehicles.search(q, user_id=uid)
            if matched is None:
                res.vehicles.record_unlisted_request(
                    query_text=q.strip(),
                    chosen_tier=tier.upper() if tier.upper() in Vehicle._value2member_map_ else "SCOOTER_AUTO",
                    h_safe_m=0.20,
                    requested_by=uid,
                )
            return {
                "query": q,
                "matched": matched,
                "suggestions": suggestions,
            }
        items = res.vehicles.list_vehicles(user_id=uid)
        return {"total_vehicles": len(items), "vehicles": items}

    @app.post("/api/v1/vehicles", status_code=201)
    def create_custom_vehicle(
        request: Request,
        body: CustomVehicleRequest,
        user: dict[str, Any] | None = Depends(get_optional_user),
    ):
        enforce_rate_limit(request, "vehicles_create", 20, 600.0)
        try:
            created = res.vehicles.add_custom_vehicle(
                brand=body.brand,
                model=body.model,
                tier=body.tier,
                h_safe_m=body.h_safe_cm / 100.0,
                owner_user_id=user["id"] if user else None,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"vehicle": created}

    @app.get("/api/v1/geocode")
    def geocode(
        q: str = Query(..., min_length=2, max_length=250),
        lat: float | None = Query(default=None),
        lon: float | None = Query(default=None),
        limit: int = Query(default=5, ge=1, le=15),
    ):
        return res.geocode_address(q, bias_lat=lat, bias_lon=lon, limit=limit)

    @app.get("/api/v1/reverse-geocode")
    def reverse_geocode_v1(
        lat: float = Query(..., ge=-90.0, le=90.0),
        lon: float = Query(..., ge=-180.0, le=180.0),
    ):
        return res.reverse_geocode(lat, lon)

    @app.post("/api/v1/translate")
    def translate_v1(request: Request, body: TranslateRequest):
        enforce_rate_limit(request, "translate", 60, 60.0)
        items = [str(t) for t in body.texts] if isinstance(body.texts, list) else ([body.text] if body.text else [])
        return res.translate_texts(items, source=body.source, target=body.target)

    @app.post("/api/v1/hf-analyze")
    def hf_analyze_v1(body: HfAnalyzeRequest):
        return res.analyze_hf_hazard(body.text, mode=body.mode)

    @app.get("/api/v1/m5-forecast")
    def m5_forecast_v1(request: Request):
        return res.compute_m5_forecast(dict(request.query_params))

    @app.post("/api/v1/parse-query")
    def parse_query_user(
        body: ParseQueryRequest,
        user: dict[str, Any] | None = Depends(get_optional_user),
    ):
        return res.parse_natural_query(body.text, user_id=user["id"] if user else None)

    @app.get("/api/v1/route")
    def user_route(
        request: Request,
        orig: str | None = Query(default="hang_xanh"),
        dest: str | None = Query(default="ftu2"),
        orig_lat: float | None = Query(default=None),
        orig_lon: float | None = Query(default=None),
        dest_lat: float | None = Query(default=None),
        dest_lon: float | None = Query(default=None),
        veh: str = Query(default="SCOOTER_AUTO"),
        tier: str = Query(default="SCOOTER_AUTO"),
        custom_h: float | None = Query(default=None),
        date: str | None = Query(default=None),
        time_str: str | None = Query(default=None, alias="time"),
        alternatives: bool = Query(default=True),
        rain_surge_mm_h: float | None = Query(default=None),
        alpha: str | None = Query(default=None, description="QĐ5: SAFE/BALANCED/URGENT or a number in [0.20, 1]"),
        user: dict[str, Any] | None = Depends(get_optional_user),
    ):
        enforce_rate_limit(request, "route", cfg.rate_limit_routes_per_min, 60.0)
        if rain_surge_mm_h is not None and rain_surge_mm_h > 0:
            raise HTTPException(
                status_code=400,
                detail="Chế độ người dùng không chấp nhận bơm mưa mô phỏng. Vui lòng dùng /api/dev/route ở Dev Mode.",
            )
        try:
            orig_coord = resolve_endpoint(orig, orig_lat, orig_lon)
            dest_coord = resolve_endpoint(dest, dest_lat, dest_lon)
            depart_dt = _parse_local_dt(date, time_str, default_now=True)
            h_safe_m = _normalize_custom_h(custom_h)
            return res.plan_route_for_mode(
                mode="prod",
                orig_coord=orig_coord,
                dest_coord=dest_coord,
                depart_dt_vn=depart_dt,
                veh_query=veh,
                fallback_tier=tier,
                custom_h_safe_m=h_safe_m,
                user_id=user["id"] if user else None,
                want_alternatives=alternatives,
                alpha=alpha,
            )
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"status": "INVALID_INPUT", "coords": [], "explanation": str(exc)})

    @app.get("/api/v1/flood-map")
    def user_flood_map(
        request: Request,
        lat: float | None = Query(default=None),
        lon: float | None = Query(default=None),
        orig: str = Query(default="hang_xanh"),
        veh: str = Query(default="SCOOTER_AUTO"),
        custom_h: float | None = Query(default=None),
        radius_m: float = Query(default=5000.0, ge=200.0, le=15000.0),
        date: str | None = Query(default=None),
        time_str: str | None = Query(default=None, alias="time"),
        force_refresh: bool = Query(default=False),
    ):
        if force_refresh:
            enforce_rate_limit(request, "m5_refresh", 6, 60.0)
        try:
            center_lat, center_lon = resolve_endpoint(orig, lat, lon)
            depart_dt = _parse_local_dt(date, time_str, default_now=True)
            h_safe_m = _normalize_custom_h(custom_h)
            return res.build_flood_map(
                mode="prod",
                center_lat=center_lat,
                center_lon=center_lon,
                depart_dt_vn=depart_dt,
                veh_query=veh,
                fallback_tier=veh if veh in Vehicle._value2member_map_ else "SCOOTER_AUTO",
                custom_h_safe_m=h_safe_m,
                radius_m=radius_m,
                force_refresh=force_refresh,
            )
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"status": "INVALID_INPUT", "error": str(exc)})

    @app.get("/api/v1/departure-advisor")
    def user_departure_advisor(
        orig: str | None = Query(default="hang_xanh"),
        dest: str | None = Query(default="ftu2"),
        orig_lat: float | None = Query(default=None),
        orig_lon: float | None = Query(default=None),
        dest_lat: float | None = Query(default=None),
        dest_lon: float | None = Query(default=None),
        veh: str = Query(default="SCOOTER_AUTO"),
        tier: str = Query(default="SCOOTER_AUTO"),
        custom_h: float | None = Query(default=None),
        horizon_min: int = Query(default=120, ge=15, le=120),
        step_min: int = Query(default=15, ge=15, le=60),
    ):
        try:
            orig_coord = resolve_endpoint(orig, orig_lat, orig_lon)
            dest_coord = resolve_endpoint(dest, dest_lat, dest_lon)
            base_dt = datetime.now(VN_TZ)
            h_safe_m = _normalize_custom_h(custom_h)
            return res.compute_departure_advisor(
                mode="prod",
                orig_coord=orig_coord,
                dest_coord=dest_coord,
                base_dt_vn=base_dt,
                veh_query=veh,
                fallback_tier=tier,
                custom_h_safe_m=h_safe_m,
                horizon_min=horizon_min,
                step_min=step_min,
            )
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"status": "INVALID_INPUT", "error": str(exc)})

    @app.get("/api/v1/hazards")
    def list_prod_hazards(
        status: str | None = Query(default="verified"),
        hazard_type: str | None = Query(default=None),
    ):
        items = res.hazards.list_reports(environment="prod", status=status, hazard_type=hazard_type)
        return {"environment": "prod", "total": len(items), "hazards": items}

    @app.post("/api/v1/hazards")
    def submit_prod_hazard(
        request: Request,
        body: HazardSubmitRequest,
        user: dict[str, Any] | None = Depends(get_optional_user),
        reporter_id: str = Depends(get_reporter_fingerprint),
    ):
        enforce_rate_limit(request, "hazards", cfg.rate_limit_hazards_per_10m, 600.0)
        parsed = res.parse_hazard_text(body.text, gps_lat=body.lat, gps_lon=body.lon)
        if parsed.get("ignored"):
            return {
                "text": body.text,
                "ignored": True,
                "verified": False,
                "reason": parsed.get("reason", "Chưa nhận diện được địa điểm hoặc sự cố cụ thể."),
            }

        # Security: regular users can NEVER force is_official=True in production
        can_mark_official = bool(user and user.get("role") in ("moderator", "dev"))
        effective_official = bool(body.is_official and can_mark_official)

        anomaly_flag = (
            None
            if effective_official
            else res.cross_check_report_anomaly(
                hazard_type=parsed["hazard_type"],
                depth_m=parsed["depth_m"],
                latitude=parsed["latitude"],
                longitude=parsed["longitude"],
            )
        )

        rep = HazardReport(
            street=parsed["street"],
            depth_m=parsed["depth_m"],
            severity=parsed["severity"],
            timestamp=time.time(),
            latitude=parsed["latitude"],
            longitude=parsed["longitude"],
            confidence=0.95 if effective_official else parsed["confidence"],
            is_official_bulletin=effective_official,
            edge_ids=parsed["edge_ids"],
            hazard_type=parsed["hazard_type"],
            reporter_id=reporter_id,
        )
        ingested = res.hazards.ingest_report(
            rep,
            environment="prod",
            reporter_id=reporter_id,
            source_type="official" if effective_official else "crowd",
            raw_text=body.text,
            anomaly_flag=anomaly_flag,
            require_distinct_reporters=True,
        )
        if ingested["verified"]:
            rep.depth_m = float(ingested["depth_m"])
            rep.verified = True
            res.sync_hazard_to_firebase(rep)
        hf_payload = None
        if cfg.allow_live_network and res.hf_analyzer is not None and (body.text or "").strip():
            try:
                hf_payload = res.hf_analyzer.analyze(body.text, mode="auto").to_dict()
            except Exception:
                hf_payload = None
        out: dict[str, Any] = {
            "id": ingested["id"],
            "environment": "prod",
            "text": body.text,
            "parsed": {
                "street": parsed["street"],
                "hazard_type": parsed["hazard_type"],
                "depth_cm": round(ingested["depth_m"] * 100.0, 1),
                "severity": parsed["severity"],
                "confidence": round(parsed["confidence"], 2),
            },
            "lat": parsed["latitude"],
            "lon": parsed["longitude"],
            "is_official": effective_official,
            "verified": ingested["verified"],
            "consensus_probability": ingested["consensus_probability"],
            "required_quorum": ingested["required_quorum"],
            "anomaly_flag": ingested["anomaly_flag"],
            "pending_count": ingested["pending_count"],
            "verified_count": ingested["verified_count"],
        }
        if hf_payload is not None:
            out["hf_analysis"] = hf_payload
        return out

    @app.get("/api/v1/news")
    def list_real_news(limit: int = Query(default=20, ge=1, le=50)):
        """Returns ONLY real persisted RSS articles from DB (never hardcoded mock articles)."""
        articles = res.rss_repo.list_recent(statuses=("matched", "published"), limit=limit)
        return {
            "data_source_policy": "REAL_ONLY",
            "total": len(articles),
            "articles": articles,
        }

    @app.post("/api/v1/feedback", status_code=201)
    def submit_trip_feedback(
        body: TripFeedbackRequest,
        user: dict[str, Any] | None = Depends(get_optional_user),
    ):
        created = res.feedback_repo.create_feedback(
            user_id=user["id"] if user else None,
            environment="prod",
            origin_lat=body.origin_lat,
            origin_lon=body.origin_lon,
            dest_lat=body.dest_lat,
            dest_lon=body.dest_lon,
            vehicle_tier=body.vehicle_tier,
            h_safe_m=body.h_safe_m,
            predicted_max_depth_m=body.predicted_max_depth_m,
            actual_condition=body.actual_condition,
            actual_depth_cm=body.actual_depth_cm,
            comment=body.comment,
            edge_ids=body.edge_ids,
        )
        return {"feedback": created}

    @app.get("/api/v1/feedback")
    def list_trip_feedback(limit: int = Query(default=30, ge=1, le=100)):
        return {"items": res.feedback_repo.list_recent(environment="prod", limit=limit)}

    # =========================================================================
    # DEV MODE API (/api/dev/*) — GATED SANDBOX & SIMULATION ENGINE
    # =========================================================================

    @app.get("/api/dev/status")
    def dev_status(gate: dict[str, Any] = Depends(require_dev_access)):
        return {
            "mode": "dev",
            "authorized_via": gate["via"],
            "env": cfg.env,
            "router_available": res.router_available,
            "m5_available": res.m5_available,
            "landmarks": list(LANDMARKS.keys()),
        }

    @app.get("/api/dev/route")
    def dev_route(
        orig: str | None = Query(default="hang_xanh"),
        dest: str | None = Query(default="ftu2"),
        orig_lat: float | None = Query(default=None),
        orig_lon: float | None = Query(default=None),
        dest_lat: float | None = Query(default=None),
        dest_lon: float | None = Query(default=None),
        veh: str = Query(default="SCOOTER_AUTO"),
        tier: str = Query(default="SCOOTER_AUTO"),
        custom_h: float | None = Query(default=None),
        date: str = Query(default=""),
        time_str: str = Query(default="", alias="time"),
        rain_surge_mm_h: float = Query(default=0.0, ge=0.0, le=500.0),
        surge_pre_min: float = Query(default=25.0, ge=0.0, le=180.0),
        use_demo_scenario: bool = Query(default=True),
        sim_session_id: str = Query(default="default_dev", min_length=1, max_length=64),
        include_prod: bool = Query(default=False),
        alternatives: bool = Query(default=True),
        inspect_algo: bool = Query(default=True),
        alpha: str | None = Query(default=None),
        _gate: dict[str, Any] = Depends(require_dev_access),
    ):
        try:
            orig_coord = resolve_endpoint(orig, orig_lat, orig_lon)
            dest_coord = resolve_endpoint(dest, dest_lat, dest_lon)
            depart_dt = _parse_local_dt(date, time_str, default_now=False)
            h_safe_m = _normalize_custom_h(custom_h)
            return res.plan_route_for_mode(
                mode="dev",
                orig_coord=orig_coord,
                dest_coord=dest_coord,
                depart_dt_vn=depart_dt,
                veh_query=veh,
                fallback_tier=tier,
                custom_h_safe_m=h_safe_m,
                want_alternatives=alternatives,
                sim_session_id=sim_session_id,
                include_prod_in_dev=include_prod,
                rain_surge_mm_h=rain_surge_mm_h,
                surge_pre_min=surge_pre_min,
                use_demo_scenario=use_demo_scenario,
                inspect_algo=inspect_algo,
                alpha=alpha,
            )
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"status": "INVALID_INPUT", "coords": [], "explanation": str(exc)})

    @app.get("/api/dev/flood-map")
    def dev_flood_map(
        lat: float | None = Query(default=None),
        lon: float | None = Query(default=None),
        orig: str = Query(default="hang_xanh"),
        veh: str = Query(default="SCOOTER_AUTO"),
        custom_h: float | None = Query(default=None),
        radius_m: float = Query(default=5000.0, ge=200.0, le=15000.0),
        date: str = Query(default=""),
        time_str: str = Query(default="", alias="time"),
        rain_surge_mm_h: float = Query(default=0.0, ge=0.0, le=500.0),
        surge_pre_min: float = Query(default=25.0, ge=0.0, le=180.0),
        sim_session_id: str = Query(default="default_dev"),
        _gate: dict[str, Any] = Depends(require_dev_access),
    ):
        try:
            center_lat, center_lon = resolve_endpoint(orig, lat, lon)
            depart_dt = _parse_local_dt(date, time_str, default_now=False)
            h_safe_m = _normalize_custom_h(custom_h)
            return res.build_flood_map(
                mode="dev",
                center_lat=center_lat,
                center_lon=center_lon,
                depart_dt_vn=depart_dt,
                veh_query=veh,
                fallback_tier=veh if veh in Vehicle._value2member_map_ else "SCOOTER_AUTO",
                custom_h_safe_m=h_safe_m,
                radius_m=radius_m,
                sim_session_id=sim_session_id,
                rain_surge_mm_h=rain_surge_mm_h,
                surge_pre_min=surge_pre_min,
            )
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"status": "INVALID_INPUT", "error": str(exc)})

    @app.get("/api/dev/hazards")
    def list_dev_hazards(
        sim_session_id: str = Query(default="default_dev"),
        include_prod: bool = Query(default=False),
        _gate: dict[str, Any] = Depends(require_dev_access),
    ):
        items = res.hazards.list_reports(
            environment="dev",
            sim_session_id=sim_session_id,
            include_prod_in_dev=include_prod,
        )
        return {"environment": "dev", "sim_session_id": sim_session_id, "total": len(items), "hazards": items}

    @app.post("/api/dev/hazards")
    def submit_dev_hazard(
        body: DevHazardSubmitRequest,
        _gate: dict[str, Any] = Depends(require_dev_access),
    ):
        """Inject simulated hazards strictly into dev sandbox partition (never touches prod)."""
        if body.text:
            parsed = res.parse_hazard_text(body.text, gps_lat=body.lat, gps_lon=body.lon)
            if parsed.get("ignored"):
                return {"ignored": True, "verified": False, "reason": parsed.get("reason")}
            street = parsed["street"]
            hazard_type = parsed["hazard_type"]
            depth_m = parsed["depth_m"]
            severity = parsed["severity"]
            lat, lon = parsed["latitude"], parsed["longitude"]
            conf = 0.95 if body.is_official else parsed["confidence"]
            edge_ids = parsed["edge_ids"]
        else:
            if body.lat is None or body.lon is None:
                raise HTTPException(status_code=400, detail="Cần cung cấp text hoặc cặp tọa độ lat/lon.")
            street = (body.street or "Điểm mô phỏng Dev").strip()
            hazard_type = body.hazard_type.upper()
            depth_m = body.depth_cm / 100.0
            severity = "CRITICAL" if depth_m >= 0.40 else ("HIGH" if depth_m >= 0.25 else "MEDIUM")
            lat, lon = float(body.lat), float(body.lon)
            conf = 0.95 if body.is_official else 0.85
            edge_ids = []

        rep = HazardReport(
            street=street,
            depth_m=depth_m,
            severity=severity,
            timestamp=time.time(),
            latitude=lat,
            longitude=lon,
            confidence=conf,
            is_official_bulletin=body.is_official,
            edge_ids=edge_ids,
            hazard_type=hazard_type,
            reporter_id=f"sim_{secrets.token_hex(6)}",
        )
        ingested = res.hazards.ingest_report(
            rep,
            environment="dev",
            sim_session_id=body.sim_session_id,
            reporter_id=rep.reporter_id or "sim",
            source_type="sim",
            raw_text=body.text or f"[DEV SIM] {street} {body.depth_cm}cm",
            require_distinct_reporters=False,
        )
        return {
            "id": ingested["id"],
            "environment": "dev",
            "sim_session_id": body.sim_session_id,
            "street": street,
            "hazard_type": hazard_type,
            "depth_cm": round(ingested["depth_m"] * 100.0, 1),
            "lat": lat,
            "lon": lon,
            "verified": ingested["verified"],
            "consensus_probability": ingested["consensus_probability"],
            "pending_count": ingested["pending_count"],
            "verified_count": ingested["verified_count"],
        }

    @app.delete("/api/dev/session/{sim_session_id}")
    def reset_dev_session(
        sim_session_id: str,
        _gate: dict[str, Any] = Depends(require_dev_access),
    ):
        cleared = res.hazards.clear_dev_session(sim_session_id)
        return {"sim_session_id": sim_session_id, "cleared_hazards": cleared}

    @app.post("/api/dev/safety-buffer")
    def dev_safety_buffer(
        body: DevSafetyBufferRequest,
        _gate: dict[str, Any] = Depends(require_dev_access),
    ):
        """Run M5 sudden-rain / Point-of-No-Return simulation strictly in Dev Mode."""
        started = time.perf_counter()
        if not res.router_available:
            return {"status": "M5_UNAVAILABLE", "error": "Đồ thị chưa sẵn sàng."}
        try:
            eval_dt = _parse_local_dt(body.date, body.time, default_now=False)
            h_safe_m = _normalize_custom_h(body.custom_h)
            veh_prof = res.vehicles.resolve_clearance(
                body.veh,
                fallback_tier=body.tier,
                custom_h_safe_m=h_safe_m,
                record_unlisted=False,
            )
            fc, query_dt, weather_meta, _ = res.resolve_dev_hydrology(
                eval_dt,
                rain_surge_mm_h=body.rain_surge_mm_h,
                surge_pre_minutes=body.surge_pre_min,
                surge_duration_minutes=body.surge_duration_min,
            )
            if fc is None:
                return {"status": "M5_UNAVAILABLE", "error": "M5 forecaster không khả dụng."}

            edge_list = list(body.edges)
            if not edge_list:
                orig_coord = resolve_endpoint(body.orig, body.orig_lat, body.orig_lon)
                dest_coord = resolve_endpoint(body.dest, body.dest_lat, body.dest_lon)
                from smartroute.routing.api import plan_route

                route_obj = plan_route(
                    orig_coord,
                    dest_coord,
                    eval_dt.timestamp(),
                    Vehicle(veh_prof.tier),
                    clearance_m=veh_prof.h_safe_m,
                    graph=res.graph,
                    k_alternatives=0,
                )
                edge_list = [f"{u}:{v}:{k}" for u, v, k in route_obj.edges]

            if not edge_list:
                return {"status": "NO_EDGES", "error": "Không có cạnh đường để đánh giá."}

            cur_idx = (
                min(len(edge_list) - 1, int(body.progress_ratio * len(edge_list)))
                if body.progress_ratio is not None
                else 0
            )
            upcoming = edge_list[cur_idx:]
            sliced_arr = body.arrival_times[cur_idx:] if len(body.arrival_times) >= len(edge_list) else None
            assessment = fc.evaluate_route_safety(
                upcoming,
                query_dt,
                veh_prof,
                arrival_times=sliced_arr,
                lookahead_distance_m=body.lookahead_distance_m,
                graph=res.graph,
            )
            raw = assessment.to_dict()
            coverage = _path_coverage(fc, upcoming, "OK")
            _qualify_safety(raw, coverage["flood_coverage"])
            max_dh = raw.get("max_dh_dt_mps")
            escape_branches: list[dict[str, Any]] = []
            for eid in raw.get("escape_edge_ids", ()):
                pts = _edge_coords_latlon(res.graph, eid)
                if pts:
                    escape_branches.append({"edge_id": eid, "coords": pts})

            return {
                **coverage,
                "mode": "dev",
                "weather_forecast": weather_meta,
                "alert_level": raw["alert_level"],
                "point_of_no_return": raw["point_of_no_return"],
                "reroute_suggested": raw["reroute_suggested"],
                "threat_status": raw["threat_status"],
                "first_threat_edge_id": raw["first_threat_edge_id"],
                "threat_point": _edge_midpoint_latlon(res.graph, raw["first_threat_edge_id"]),
                "decision_node_id": raw["decision_node_id"],
                "decision_point": _node_latlon(res.graph, raw["decision_node_id"]),
                "distance_to_threat_m": (
                    round(raw["distance_to_threat_m"], 1) if raw.get("distance_to_threat_m") is not None else None
                ),
                "distance_to_decision_node_m": (
                    round(raw["distance_to_decision_node_m"], 1)
                    if raw.get("distance_to_decision_node_m") is not None
                    else None
                ),
                "decision_window_s": (
                    round(raw["decision_window_s"], 1) if raw.get("decision_window_s") is not None else None
                ),
                "escape_edge_ids": raw["escape_edge_ids"],
                "escape_branches": escape_branches,
                "min_safety_buffer_s": round(raw["min_safety_buffer_s"], 1) if raw["min_safety_buffer_s"] is not None else None,
                "max_dh_dt_cm_per_min": round(float(max_dh) * 6000.0, 3) if isinstance(max_dh, (int, float)) and math.isfinite(max_dh) else None,
                "message_vi": raw["message_vi"],
                "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
            }
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"status": "INVALID_INPUT", "error": str(exc)})

    @app.get("/api/dev/departure-advisor")
    def dev_departure_advisor(
        orig: str | None = Query(default="hang_xanh"),
        dest: str | None = Query(default="ftu2"),
        orig_lat: float | None = Query(default=None),
        orig_lon: float | None = Query(default=None),
        dest_lat: float | None = Query(default=None),
        dest_lon: float | None = Query(default=None),
        date: str = Query(default=""),
        time_str: str = Query(default="", alias="time"),
        veh: str = Query(default="SCOOTER_AUTO"),
        tier: str = Query(default="SCOOTER_AUTO"),
        custom_h: float | None = Query(default=None),
        horizon_min: int = Query(default=120, ge=15, le=120),
        step_min: int = Query(default=15, ge=15, le=60),
        sim_session_id: str = Query(default="default_dev"),
        _gate: dict[str, Any] = Depends(require_dev_access),
    ):
        try:
            orig_coord = resolve_endpoint(orig, orig_lat, orig_lon)
            dest_coord = resolve_endpoint(dest, dest_lat, dest_lon)
            base_dt = _parse_local_dt(date, time_str, default_now=False)
            h_safe_m = _normalize_custom_h(custom_h)
            return res.compute_departure_advisor(
                mode="dev",
                orig_coord=orig_coord,
                dest_coord=dest_coord,
                base_dt_vn=base_dt,
                veh_query=veh,
                fallback_tier=tier,
                custom_h_safe_m=h_safe_m,
                horizon_min=horizon_min,
                step_min=step_min,
                sim_session_id=sim_session_id,
            )
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"status": "INVALID_INPUT", "error": str(exc)})

    @app.post("/api/dev/ingestion/run")
    def dev_trigger_ingestion(_gate: dict[str, Any] = Depends(require_dev_access)):
        """Manually trigger one ingestion & TTL cleanup cycle."""
        return scheduler.run_once(include_rss=True, include_weather=True)

    @app.get("/api/dev/rss-mock")
    def dev_rss_mock(_gate: dict[str, Any] = Depends(require_dev_access)):
        """Presentation-only mock RSS feed strictly confined to Dev Mode."""
        return {
            "mode": "dev",
            "data_source_policy": "DEV_SIMULATION",
            "total": len(DEV_MOCK_RSS_ARTICLES),
            "articles": DEV_MOCK_RSS_ARTICLES,
        }

    # =========================================================================
    # INTEGRATED UI COMPATIBILITY & MERGED SERVER.PY ENDPOINTS (/api/*)
    # =========================================================================

    @app.get("/api/route")
    def integrated_route(
        request: Request,
        user: dict[str, Any] | None = Depends(get_optional_user),
    ):
        enforce_rate_limit(request, "route", cfg.rate_limit_routes_per_min, 60.0)
        p = dict(request.query_params)
        try:
            orig_lat = _param_opt_float(p, "orig_lat")
            orig_lon = _param_opt_float(p, "orig_lon")
            dest_lat = _param_opt_float(p, "dest_lat")
            dest_lon = _param_opt_float(p, "dest_lon")
            custom_h = _param_opt_float(p, "custom_h")
            rain_surge = float(_param_str(p, "rain_surge_mm_h", "0") or 0.0)
            surge_pre = float(_param_str(p, "surge_pre_min", "25") or 25.0)
        except ValueError as exc:
            return {"status": "INVALID_INPUT", "coords": [], "explanation": str(exc)}

        if not cfg.enable_dev_mode and rain_surge > 0.0:
            return JSONResponse(
                status_code=400,
                content={
                    "status": "INVALID_INPUT",
                    "coords": [],
                    "explanation": "Chế độ production không chấp nhận bơm mưa mô phỏng (rain_surge_mm_h).",
                },
            )

        return res.plan_integrated_route(
            orig_key=_param_str(p, "orig", "hang_xanh") or "hang_xanh",
            dest_key=_param_str(p, "dest", "ftu2") or "ftu2",
            orig_lat=orig_lat,
            orig_lon=orig_lon,
            dest_lat=dest_lat,
            dest_lon=dest_lon,
            veh_str=_param_str(p, "veh", "SCOOTER_AUTO") or "SCOOTER_AUTO",
            tier_str=_param_str(p, "tier", "") or None,
            custom_h=custom_h,
            scen=_param_str(p, "scen", "flood") or "flood",
            date_str=_param_str(p, "date", ""),
            time_str=_param_str(p, "time", ""),
            rain_surge_mm_h=rain_surge,
            surge_pre_min=surge_pre,
            use_m5_overlay=_param_str(p, "m5_overlay", "0") == "1",
            want_alt=_param_str(p, "alternatives", "0") == "1",
            client_graph=_param_str(p, "client_graph", "0") == "1",
            user_id=user["id"] if user else None,
            alpha=_param_str(p, "alpha", "") or _param_str(p, "mode", "") or None,
        )

    @app.get("/api/vehicles")
    def integrated_vehicles(
        q: str = Query(default=""),
        chosen_tier: str | None = Query(default=None),
        tier: str = Query(default="SCOOTER_AUTO"),
        h_safe: float | None = Query(default=None),
        user: dict[str, Any] | None = Depends(get_optional_user),
    ):
        uid = user["id"] if user else None
        eff_tier = (chosen_tier or tier or "SCOOTER_AUTO").upper()
        if eff_tier not in Vehicle._value2member_map_:
            eff_tier = "SCOOTER_AUTO"
        h_safe_float = float(h_safe) if h_safe is not None else DEFAULT_TIER_H_SAFE.get(eff_tier, 0.20)
        if q.strip():
            matched, suggestions = res.vehicles.search(q, user_id=uid)
            if matched is None:
                res.vehicles.record_unlisted_request(
                    query_text=q.strip(),
                    chosen_tier=eff_tier,
                    h_safe_m=h_safe_float,
                    requested_by=uid,
                )
            return {
                "query": q,
                "matched": matched["display_name"] if matched else None,
                "h_safe_m": matched["h_safe_m"] if matched else h_safe_float,
                "tier": matched["tier"] if matched else eff_tier,
                "suggestions": suggestions,
            }
        items = res.vehicles.list_vehicles(user_id=uid)
        return {
            "total_vehicles": len(items),
            "sample": [item["display_name"] for item in items[:15]],
        }

    @app.get("/api/consensus")
    def integrated_consensus_get():
        # N-01: a GET must never write hazard state.
        return JSONResponse(
            status_code=405,
            content={"error": "Method Not Allowed: use POST /api/consensus to submit reports."},
        )

    @app.post("/api/consensus")
    async def integrated_consensus(
        request: Request,
        reporter_id: str = Depends(get_reporter_fingerprint),
    ):
        """Crowd flood report; same contract as server.py (audit N-01, F-0009, F-0010).

        Depth is depth_cm or depth_m; legacy `depth` is centimetres. Official
        reports need SMARTROUTE_DEV_KEY configured AND a matching X-Dev-Key.
        """
        enforce_rate_limit(request, "hazards", cfg.rate_limit_hazards_per_10m, 600.0)
        raw = (await request.body()).decode("utf-8", errors="replace").strip()
        if raw.startswith("{"):
            try:
                body = json.loads(raw)
            except json.JSONDecodeError as exc:
                return JSONResponse(status_code=400, content={"error": f"Invalid JSON payload: {exc}"})
            if not isinstance(body, dict):
                return JSONResponse(status_code=400, content={"error": "JSON body must be an object"})
        else:
            from urllib.parse import parse_qs

            body = {k: v[0] for k, v in parse_qs(raw or request.url.query).items() if v}

        def present(key: str) -> bool:
            return key in body and body[key] not in (None, "")

        if present("depth_cm") and present("depth_m"):
            return JSONResponse(status_code=400, content={"error": "Specify either depth_cm or depth_m, not both."})
        try:
            def number(value: Any) -> float:
                if isinstance(value, bool):
                    raise ValueError("boolean")
                return float(value)

            if present("depth_m"):
                depth_m = number(body["depth_m"])
            elif present("depth_cm"):
                depth_m = number(body["depth_cm"]) / 100.0
            elif present("depth"):
                depth_m = number(body["depth"]) / 100.0
            else:
                depth_m = 0.30
            lat = number(body.get("lat", 10.8062))
            lon = number(body.get("lon", 106.7165))
        except (TypeError, ValueError):
            return JSONResponse(status_code=400, content={"error": "Invalid numeric parameter for depth, lat, or lon."})
        if not all(math.isfinite(v) for v in (depth_m, lat, lon)):
            return JSONResponse(status_code=400, content={"error": "Parameters depth, lat, and lon must be finite numbers."})
        if not 0.0 <= depth_m <= 5.0 or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return JSONResponse(status_code=400, content={"error": "Depth (0-5 m) or coordinates out of range."})

        raw_official = body.get("official", False)
        requested_official = raw_official if isinstance(raw_official, bool) else str(raw_official).strip().lower() == "true"
        can_official = _is_valid_dev_credential(request)
        is_official = bool(requested_official and can_official)

        rep = HazardReport(
            street=str(body.get("street", "Ung Văn Khiêm")).strip() or "Ung Văn Khiêm",
            depth_m=round(depth_m, 4),
            timestamp=time.time(),
            latitude=lat,
            longitude=lon,
            confidence=0.95 if is_official else 0.80,
            is_official_bulletin=is_official,
            reporter_id=reporter_id,
        )
        ingested = res.hazards.ingest_report(
            rep,
            environment="prod",
            reporter_id=reporter_id,
            source_type="official" if is_official else "crowd",
            require_distinct_reporters=True,  # QĐ14: distinct accounts
        )
        if ingested["verified"]:
            rep.depth_m = float(ingested["depth_m"])
            rep.verified = True
            res.sync_hazard_to_firebase(rep)
        return {
            "verified": ingested["verified"],
            "consensus_probability": ingested["consensus_probability"],
            "depth_m": ingested["depth_m"],
            "depth_cm": round(ingested["depth_m"] * 100.0, 2),
            "is_official": is_official,
            "pending_count": ingested["pending_count"],
            "verified_count": ingested["verified_count"],
        }

    @app.get("/api/parse_hazard")
    def integrated_parse_hazard_get():
        return JSONResponse(
            status_code=405,
            content={"error": "Method Not Allowed: use POST /api/parse_hazard to submit hazard reports."},
        )

    @app.post("/api/parse_hazard")
    def integrated_parse_hazard(
        request: Request,
        params: dict[str, Any] = Depends(_extract_request_params),
        reporter_id: str = Depends(get_reporter_fingerprint),
    ):
        enforce_rate_limit(request, "hazards", cfg.rate_limit_hazards_per_10m, 600.0)
        text = _param_str(params, "text", "")
        raw_lat = _param_str(params, "lat", "").strip()
        raw_lon = _param_str(params, "lon", "").strip()
        gps_lat: float | None = None
        gps_lon: float | None = None
        if raw_lat or raw_lon:
            try:
                gps_lat = float(raw_lat)
                gps_lon = float(raw_lon)
                if not (-90.0 <= gps_lat <= 90.0 and -180.0 <= gps_lon <= 180.0):
                    raise ValueError
            except (TypeError, ValueError):
                return {"text": text, "ignored": True, "verified": False, "reason": "Tọa độ không hợp lệ."}

        parsed = res.parse_hazard_text(text, gps_lat=gps_lat, gps_lon=gps_lon)
        if parsed.get("ignored"):
            return {
                "text": text,
                "ignored": True,
                "reason": parsed.get("reason", "Chưa nhận diện được địa điểm hoặc sự cố cụ thể"),
                "verified": False,
            }

        anomaly_flag = res.cross_check_report_anomaly(
            hazard_type=parsed["hazard_type"],
            depth_m=parsed["depth_m"],
            latitude=parsed["latitude"],
            longitude=parsed["longitude"],
        )

        rep = HazardReport(
            street=parsed["street"],
            depth_m=parsed["depth_m"],
            severity=parsed["severity"],
            timestamp=time.time(),
            latitude=parsed["latitude"],
            longitude=parsed["longitude"],
            confidence=parsed["confidence"],
            is_official_bulletin=False,
            edge_ids=parsed["edge_ids"],
            hazard_type=parsed["hazard_type"],
            reporter_id=reporter_id,
        )
        ingested = res.hazards.ingest_report(
            rep,
            environment="prod",
            reporter_id=reporter_id,
            source_type="crowd",
            raw_text=text,
            anomaly_flag=anomaly_flag,
            require_distinct_reporters=True,  # QĐ14: distinct accounts
        )
        if ingested["verified"]:
            rep.depth_m = float(ingested["depth_m"])
            rep.verified = True
            res.sync_hazard_to_firebase(rep)

        hf_payload = None
        if res.hf_analyzer is not None and (text or "").strip():
            try:
                hf_mode = "auto" if cfg.allow_live_network else "offline"
                hf_payload = res.hf_analyzer.analyze(text, mode=hf_mode).to_dict()
            except Exception:
                hf_payload = None

        data: dict[str, Any] = {
            "text": text,
            "parsed": {
                "street": parsed["street"],
                "hazard_type": parsed["hazard_type"],
                "depth_cm": round(ingested["depth_m"] * 100.0, 1),
                "severity": parsed["severity"],
                "confidence": round(parsed["confidence"], 2),
            },
            "lat": parsed["latitude"],
            "lon": parsed["longitude"],
            "verified": ingested["verified"],
            "consensus_probability": ingested["consensus_probability"],
            "pending_count": ingested["pending_count"],
            "verified_count": ingested["verified_count"],
        }
        if hf_payload is not None:
            data["hf_analysis"] = hf_payload
        return data

    @app.get("/api/hydrology")
    def integrated_hydrology(
        date: str = Query(default=""),
        time_str: str = Query(default="", alias="time"),
    ):
        try:
            _, day, clock = parse_local_datetime(date, time_str)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"status": "INVALID_INPUT", "error": str(exc)})
        return compute_hydrology_snapshot(day, clock)

    @app.api_route("/api/translate", methods=["GET", "POST"])
    def integrated_translate(request: Request, params: dict[str, Any] = Depends(_extract_request_params)):
        enforce_rate_limit(request, "translate", 60, 60.0)
        source = _param_str(params, "source", "vi").strip() or "vi"
        target = _param_str(params, "target", "en").strip() or "en"
        texts = params.get("texts")
        if isinstance(texts, list):
            items = [str(t) for t in texts]
        else:
            single = _param_str(params, "text", "")
            items = [single] if single else []
        return res.translate_texts(items, source=source, target=target)

    @app.api_route("/api/parse_query", methods=["GET", "POST"])
    def integrated_parse_query(
        params: dict[str, Any] = Depends(_extract_request_params),
        user: dict[str, Any] | None = Depends(get_optional_user),
    ):
        text = _param_str(params, "text", "").strip()
        if not text:
            return {"error": "Missing query text", "parsed": False}
        return res.parse_natural_query(text, user_id=user["id"] if user else None, prefer_m6=True)

    @app.api_route("/api/departure_advisor", methods=["GET", "POST"])
    def integrated_departure_advisor(params: dict[str, Any] = Depends(_extract_request_params)):
        orig = _param_str(params, "orig", "hang_xanh") or "hang_xanh"
        dest = _param_str(params, "dest", "ftu2") or "ftu2"
        try:
            orig_lat = _param_opt_float(params, "orig_lat")
            orig_lon = _param_opt_float(params, "orig_lon")
            dest_lat = _param_opt_float(params, "dest_lat")
            dest_lon = _param_opt_float(params, "dest_lon")
            resolve_endpoint(orig, orig_lat, orig_lon)
            resolve_endpoint(dest, dest_lat, dest_lon)
            _, day, clock = parse_local_datetime(
                _param_str(params, "date"), _param_str(params, "time"), default_clock="17:30"
            )
            raw_h = _param_opt_float(params, "custom_h" if "custom_h" in params else "h_safe")
            custom_h = _normalize_custom_h(raw_h)
            horizon_min = int(float(_param_str(params, "horizon_min", "120") or 120))
            step_min = int(float(_param_str(params, "step_min", "15") or 15))
        except (ValueError, OverflowError) as exc:
            return JSONResponse(status_code=400, content={"status": "INVALID_INPUT", "error": str(exc)})

        return res.compute_integrated_departure_advisor(
            orig_key=orig,
            dest_key=dest,
            orig_lat=orig_lat,
            orig_lon=orig_lon,
            dest_lat=dest_lat,
            dest_lon=dest_lon,
            date_str=day,
            time_str=clock,
            veh_str=_param_str(params, "veh", _param_str(params, "vehicle", "Honda Vision")) or "Honda Vision",
            tier_str=_param_str(params, "tier", "") or None,
            custom_h=custom_h,
            horizon_min=horizon_min,
            step_min=step_min,
            use_live=_param_str(params, "live", "0") == "1",
        )

    @app.api_route("/api/safety_buffer", methods=["GET", "POST"])
    def integrated_safety_buffer(params: dict[str, Any] = Depends(_extract_request_params)):
        return res.compute_integrated_safety_buffer(params)

    @app.api_route("/api/m5_forecast", methods=["GET", "POST"])
    def integrated_m5_forecast(params: dict[str, Any] = Depends(_extract_request_params)):
        return res.compute_m5_forecast(params)

    @app.api_route("/api/m5_flood_map", methods=["GET", "POST"])
    def integrated_m5_flood_map(request: Request, params: dict[str, Any] = Depends(_extract_request_params)):
        force_refresh = _param_str(params, "force_refresh", "0") == "1"
        if force_refresh:
            enforce_rate_limit(request, "m5_refresh", 6, 60.0)
        try:
            lat = _param_opt_float(params, "lat")
            lon = _param_opt_float(params, "lon")
            raw_h = _param_str(params, "custom_h", _param_str(params, "h_safe", ""))
            custom_h = float(raw_h) if raw_h else None
            radius_m = float(_param_str(params, "radius_m", "5000") or 5000.0)
            min_depth_cm = float(_param_str(params, "min_depth_cm", "1.0") or 1.0)
            max_segments = int(float(_param_str(params, "max_segments", "1600") or 1600))
            rain_surge = float(_param_str(params, "rain_surge_mm_h", "0") or 0.0)
            raw_pre = _param_str(params, "surge_pre_min", "")
            surge_pre = float(raw_pre) if raw_pre else None
        except ValueError as exc:
            return {"status": "INVALID_INPUT", "error": str(exc)}

        live_param = _param_str(params, "live", "auto") or "auto"
        if not cfg.enable_dev_mode:
            if rain_surge > 0.0:
                return JSONResponse(
                    status_code=400,
                    content={"status": "INVALID_INPUT", "error": "Chế độ production không chấp nhận bơm mưa mô phỏng."},
                )
            if live_param.strip().lower() == "0":
                live_param = "auto"

        return res.build_integrated_flood_map(
            date_str=_param_str(params, "date", ""),
            time_str=_param_str(params, "time", ""),
            lat=lat,
            lon=lon,
            orig_key=_param_str(params, "orig", "hang_xanh") or "hang_xanh",
            veh_str=_param_str(params, "veh", "SCOOTER_AUTO") or "SCOOTER_AUTO",
            custom_h=custom_h,
            radius_m=radius_m,
            min_depth_cm=min_depth_cm,
            max_segments=max_segments,
            rain_surge_mm_h=rain_surge,
            surge_pre_min=surge_pre,
            live_param=live_param,
            force_refresh=force_refresh,
        )

    @app.get("/api/rss_flood_news")
    def integrated_rss_flood_news(
        request: Request,
        fallback: str = Query(default="0"),
        inject: str = Query(default="0"),
        force_refresh: str = Query(default="0"),
        user: dict[str, Any] | None = Depends(get_optional_user),
    ):
        allow_inject = False
        if inject == "1" and cfg.enable_dev_mode:
            if user is not None and user.get("role") == "dev":
                allow_inject = True
            elif cfg.dev_key and _is_valid_dev_credential(request):
                allow_inject = True
            elif not cfg.dev_key and cfg.env == "development":
                allow_inject = True
        return res.fetch_integrated_rss_news(
            force_fallback=(fallback == "1"),
            explicit_inject=allow_inject,
            force_refresh=(force_refresh == "1"),
        )

    @app.api_route("/api/hf_analyze", methods=["GET", "POST"])
    def integrated_hf_analyze(params: dict[str, Any] = Depends(_extract_request_params)):
        text = _param_str(params, "text", "").strip()
        mode = _param_str(params, "mode", "auto").strip() or "auto"
        return res.analyze_hf_hazard(text, mode=mode)

    @app.get("/api/geocode")
    def integrated_geocode(
        q: str = Query(default=""),
        lat: float | None = Query(default=None),
        lon: float | None = Query(default=None),
        limit: int = Query(default=8, ge=1, le=15),
    ):
        return res.geocode_citywide(q, bias_lat=lat, bias_lon=lon, limit=limit)

    @app.get("/api/reverse_geocode")
    def integrated_reverse_geocode(
        lat: str = Query(default=""),
        lon: str = Query(default=""),
    ):
        try:
            f_lat = float(lat)
            f_lon = float(lon)
        except ValueError:
            return {"ok": False, "error": "Invalid lat/lon"}
        return res.reverse_geocode(f_lat, f_lon)

    return app
