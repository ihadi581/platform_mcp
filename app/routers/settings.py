"""Super Admin settings for the Apstra connection and AI provider."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.schemas import AISettingsIn, ApstraSettingsIn
from app.security.deps import AuthContext, require_csrf, require_permission
from app.security.rbac import Permission, has_permission
from app.services import settings_store
from app.services.audit import log_event

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _require_write(auth: AuthContext) -> None:
    if not has_permission(auth.user.role, Permission.SETTINGS_WRITE):
        raise HTTPException(status_code=403, detail="Only a Super Admin can change global settings")


@router.get("/apstra")
def get_apstra_settings(
    auth: AuthContext = Depends(require_permission(Permission.SETTINGS_READ)),
    db: DbSession = Depends(get_db),
) -> dict:
    return settings_store.mask_apstra_settings(db)


@router.put("/apstra")
def update_apstra_settings(
    payload: ApstraSettingsIn,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _require_write(auth)
    settings_store.save_apstra_settings(db, payload.model_dump(), auth.user.id)
    log_event(
        db,
        "settings_updated",
        user=auth.user,
        request=request,
        details={"section": "apstra", "server": payload.server, "port": payload.port, "username": payload.username},
    )
    return settings_store.mask_apstra_settings(db)


@router.post("/apstra/test")
def test_apstra_connection(
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _require_write(auth)
    settings_store.apply_apstra_config(db)
    try:
        import apstra_core

        apstra_core._auth_headers = None
        headers = apstra_core.authenticate()
        success = headers is not None
    except Exception as exc:
        success = False
        log_event(db, "apstra_test_failed", user=auth.user, request=request, details={"error": type(exc).__name__})
    log_event(db, "apstra_test", user=auth.user, request=request, details={"success": success})
    return {
        "success": success,
        "message": "Connection successful" if success else "Unable to authenticate with Apstra",
    }


@router.get("/ai")
def get_ai_settings(
    auth: AuthContext = Depends(require_permission(Permission.SETTINGS_READ)),
    db: DbSession = Depends(get_db),
) -> dict:
    return settings_store.mask_ai_settings(db)


@router.put("/ai")
def update_ai_settings(
    payload: AISettingsIn,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _require_write(auth)
    settings_store.save_ai_settings(db, payload.model_dump(), auth.user.id)
    log_event(db, "settings_updated", user=auth.user, request=request, details={"section": "ai", "provider": payload.provider})
    return settings_store.mask_ai_settings(db)
