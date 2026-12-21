"""FastAPI application: authenticated Apstra Network Workspace portal."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db import SessionLocal, init_db
from app.models import User
from app.routers import admin, assistant, audit, auth, configuration, network, settings, setup, tools, users
from app.security.passwords import validate_password_policy
from app.security.rbac import Role
from app.services import settings_store
from app.services.audit import log_event
from app.services.users import UserValidationError, create_user

logger = logging.getLogger("apstra.workspace")


def bootstrap_from_env() -> None:
    settings_ = get_settings()
    username = settings_.bootstrap_admin_username
    password = settings_.bootstrap_admin_password
    email = settings_.bootstrap_admin_email
    if not (username and password and email):
        return

    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            return
        errors = validate_password_policy(
            password,
            username=username,
            email=email,
            full_name=settings_.bootstrap_admin_full_name or "",
        )
        if errors:
            logger.error("Bootstrap admin password rejected: %s", errors[0])
            return
        user = create_user(
            db,
            full_name=settings_.bootstrap_admin_full_name or "Initial Administrator",
            username=username,
            email=email,
            password=password,
            role=Role.SUPER_ADMIN,
        )
        log_event(db, "setup", user=user, details={"source": "environment"})
        logger.info("Bootstrapped initial Super Admin '%s' from environment", user.username)
    except UserValidationError as exc:
        logger.error("Bootstrap admin rejected: %s", exc)
    finally:
        db.close()


def apply_persisted_settings() -> None:
    db = SessionLocal()
    try:
        settings_store.apply_apstra_config(db)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings_ = get_settings()
    if settings_.is_production:
        if settings_.app_secret_key in {"change-me-in-production", "replace-with-a-long-random-secret"} or len(settings_.app_secret_key) < 32:
            raise RuntimeError(
                "APP_SECRET_KEY must be set to a random secret of at least 32 characters in production"
            )
    init_db()
    apply_persisted_settings()
    bootstrap_from_env()
    logger.info("Apstra Network Workspace started (env=%s)", settings_.app_env)
    yield


def create_app() -> FastAPI:
    settings_ = get_settings()
    app = FastAPI(
        title=settings_.app_name,
        version="1.0.0",
        docs_url=None if settings_.is_production else "/api/docs",
        openapi_url=None if settings_.is_production else "/api/openapi.json",
        redoc_url=None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings_.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "Accept"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; frame-ancestors 'none'",
        )
        if settings_.is_production:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    app.include_router(auth.router)
    app.include_router(setup.router)
    app.include_router(network.router)
    app.include_router(configuration.router)
    app.include_router(assistant.router)
    app.include_router(admin.router)
    app.include_router(users.router)
    app.include_router(tools.router)
    app.include_router(settings.router)
    app.include_router(audit.router)

    @app.get("/api/health")
    def health() -> dict:
        db = SessionLocal()
        try:
            setup_required = db.query(User).count() == 0
        finally:
            db.close()
        return {
            "status": "ok",
            "app": settings_.app_name,
            "setup_required": setup_required,
        }

    static_dir = Path(settings_.static_dir)
    assets_dir = static_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        index = static_dir / "index.html"
        if index.exists():
            return FileResponse(index)
        return JSONResponse(
            {
                "detail": "Frontend build not found. Run 'npm run build' in frontend/ "
                          "or use the Vite dev server at http://localhost:5173.",
                "api_health": "/api/health",
            },
            status_code=200,
        )

    return app


app = create_app()
