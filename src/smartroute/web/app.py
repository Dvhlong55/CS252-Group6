"""SmartRoute Production FastAPI Application with strict User Mode vs. Dev Mode isolation."""

from __future__ import annotations

import hashlib
import hmac
import math
import mimetypes
import re
import secrets
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from smartroute.crowd_consensus.filter import HazardReport
from smartroute.ingestion import BackgroundIngestionScheduler
from smartroute.routing.types import Vehicle

from .config import ROOT_DIR, WebSettings
from .rate_limit import SlidingWindowRateLimiter
from .services import (
    LANDMARKS,
    VN_TZ,
    RuntimeResources,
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
    date: str = "2026-11-21"
    time: str = "17:30"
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


# --- Helpers ---

def _parse_local_dt(date_str: str | None, time_str: str | None, *, default_now: bool) -> datetime:
    if default_now and not date_str and not time_str:
        return datetime.now(VN_TZ)
    now_vn = datetime.now(VN_TZ)
    eff_date = (date_str or "").strip() or (now_vn.strftime("%Y-%m-%d") if default_now else "2026-11-21")
    eff_time = (time_str or "").strip() or (now_vn.strftime("%H:%M") if default_now else "17:30")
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

    @app.middleware("http")
    async def security_and_device_cookie(request: Request, call_next):
        response: Response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if DEVICE_COOKIE not in request.cookies:
            response.set_cookie(
                key=DEVICE_COOKIE,
                value=secrets.token_hex(16),
                httponly=True,
                samesite="lax",
                max_age=86400 * 365,
            )
        return response

    # Always ensure static directory exists and mount strictly scoped static directories
    cfg.static_dir.mkdir(parents=True, exist_ok=True)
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
        explicit_dev = request.headers.get("X-Device-Id", "").strip()
        cookie_dev = request.cookies.get(DEVICE_COOKIE, "").strip()
        raw = explicit_dev or cookie_dev or (request.client.host if request.client else "unknown")
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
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

        supplied_key = (
            request.headers.get("X-Dev-Key", "").strip()
            or request.cookies.get(DEV_KEY_COOKIE, "").strip()
        )
        if cfg.dev_key:
            if supplied_key and hmac.compare_digest(supplied_key, cfg.dev_key):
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
        client_key = request.headers.get("X-Device-Id") or request.cookies.get(DEVICE_COOKIE) or (
            request.client.host if request.client else "unknown"
        )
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
        user_html = cfg.static_dir / "user.html"
        if user_html.is_file():
            return FileResponse(
                user_html,
                headers={"X-SmartRoute-Mode": "user", "Cache-Control": "no-store"},
            )
        fallback = ROOT_DIR / "smartroute_demo.html"
        if fallback.is_file():
            return FileResponse(
                fallback,
                headers={"X-SmartRoute-Mode": "user", "Cache-Control": "no-store"},
            )
        raise HTTPException(status_code=404, detail="Frontend chưa được khởi tạo.")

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
    def unlock_dev_mode(body: DevUnlockRequest, response: Response):
        if not cfg.enable_dev_mode:
            raise HTTPException(status_code=403, detail="Dev Simulation Mode đang tắt trên máy chủ này.")
        if body.dev_key and cfg.dev_key and hmac.compare_digest(body.dev_key.strip(), cfg.dev_key):
            response.set_cookie(DEV_KEY_COOKIE, body.dev_key.strip(), httponly=True, samesite="lax", max_age=86400)
            return {"unlocked": True, "via": "dev_key", "redirect": "/dev"}
        if body.username and body.password:
            user = res.users.authenticate(body.username, body.password)
            if user is not None and user.get("role") == "dev":
                token, _ = res.users.create_session(user["id"])
                response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax", max_age=86400 * 7)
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

    @app.get("/api/v1/health")
    def health_check():
        return {
            "status": "OK",
            "mode": "user",
            "env": cfg.env,
            "dev_mode_enabled": cfg.enable_dev_mode,
            "db_ready": True,
            "db_path_name": cfg.db_path.name,
            "router_available": res.router_available,
            "m5_available": res.m5_available,
            "scheduler": scheduler.status_dict(),
            "server_time_vn": datetime.now(VN_TZ).isoformat(),
        }

    # =========================================================================
    # AUTHENTICATION & USER PROFILE (DB-Backed)
    # =========================================================================

    @app.post("/api/v1/auth/register", status_code=201)
    def register_user(body: RegisterRequest, response: Response):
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
        response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax", max_age=86400 * 7)
        return {"user": user, "token": token, "expires_at": expires_at}

    @app.post("/api/v1/auth/login")
    def login_user(body: LoginRequest, response: Response):
        user = res.users.authenticate(body.username, body.password)
        if user is None:
            raise HTTPException(status_code=401, detail="Sai tên tài khoản hoặc mật khẩu.")
        token, expires_at = res.users.create_session(user["id"])
        response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax", max_age=86400 * 7)
        return {"user": user, "token": token, "expires_at": expires_at}

    @app.post("/api/v1/auth/logout")
    def logout_user(request: Request, response: Response):
        res.users.revoke_session(_extract_session_token(request))
        response.delete_cookie(SESSION_COOKIE)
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
        body: CustomVehicleRequest,
        user: dict[str, Any] | None = Depends(get_optional_user),
    ):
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
    def geocode(q: str = Query(..., min_length=2, max_length=250), limit: int = Query(default=5, ge=1, le=10)):
        return res.geocode_address(q, limit=limit)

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
            )
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"status": "INVALID_INPUT", "coords": [], "explanation": str(exc)})

    @app.get("/api/v1/flood-map")
    def user_flood_map(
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
        horizon_min: int = Query(default=120, ge=15, le=240),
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
        return {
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
        date: str = Query(default="2026-11-21"),
        time_str: str = Query(default="17:30", alias="time"),
        rain_surge_mm_h: float = Query(default=0.0, ge=0.0, le=500.0),
        surge_pre_min: float = Query(default=25.0, ge=0.0, le=180.0),
        use_demo_scenario: bool = Query(default=True),
        sim_session_id: str = Query(default="default_dev", min_length=1, max_length=64),
        include_prod: bool = Query(default=False),
        alternatives: bool = Query(default=True),
        inspect_algo: bool = Query(default=True),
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
        date: str = Query(default="2026-11-21"),
        time_str: str = Query(default="17:30", alias="time"),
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
            max_dh = raw.get("max_dh_dt_mps")
            escape_branches: list[dict[str, Any]] = []
            for eid in raw.get("escape_edge_ids", ()):
                pts = _edge_coords_latlon(res.graph, eid)
                if pts:
                    escape_branches.append({"edge_id": eid, "coords": pts})

            return {
                "status": "OK",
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
        date: str = Query(default="2026-11-21"),
        time_str: str = Query(default="17:30", alias="time"),
        veh: str = Query(default="SCOOTER_AUTO"),
        tier: str = Query(default="SCOOTER_AUTO"),
        custom_h: float | None = Query(default=None),
        horizon_min: int = Query(default=120, ge=15, le=240),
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

    return app
