"""Administration APIs: roles, active sessions, and effective app settings."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from app.config import get_settings
from app.db import get_db
from app.models import AuthSession, User, utcnow
from app.security.deps import AuthContext, get_auth_context, require_csrf, require_permission
from app.security.passwords import describe_policy
from app.security.rbac import (
    ROLE_LABELS,
    ROLE_PERMISSIONS,
    Permission,
    Role,
    as_role,
)
from app.security.sessions import revoke_session
from app.services.audit import log_event

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/roles")
def list_roles(
    auth: AuthContext = Depends(require_permission(Permission.USERS_READ)),
    db: DbSession = Depends(get_db),
) -> dict:
    counts = {
        role.value: db.query(User).filter(User.role == role.value).count()
        for role in Role
    }
    return {
        "roles": [
            {
                "role": role.value,
                "label": ROLE_LABELS[role],
                "permissions": sorted(permission.value for permission in ROLE_PERMISSIONS[role]),
                "user_count": counts.get(role.value, 0),
            }
            for role in Role
        ],
        "fixed_roles": True,
    }


@router.get("/sessions")
def list_sessions(
    auth: AuthContext = Depends(require_permission(Permission.SESSIONS_READ)),
    db: DbSession = Depends(get_db),
) -> dict:
    now = utcnow()
    query = db.query(AuthSession).filter(
        AuthSession.revoked_at.is_(None),
        AuthSession.idle_expires_at > now,
        AuthSession.absolute_expires_at > now,
    )
    if as_role(auth.user.role) != Role.SUPER_ADMIN:
        super_ids = [
            row[0]
            for row in db.query(User.id).filter(User.role == Role.SUPER_ADMIN.value).all()
        ]
        if super_ids:
            query = query.filter(AuthSession.user_id.notin_(super_ids))
    rows = query.order_by(AuthSession.last_seen_at.desc()).limit(500).all()
    user_ids = {row.user_id for row in rows}
    users = {
        user.id: user
        for user in db.query(User).filter(User.id.in_(user_ids)).all()
    } if user_ids else {}
    return {
        "sessions": [
            {
                "id": row.id,
                "user_id": row.user_id,
                "username": users[row.user_id].username if row.user_id in users else None,
                "full_name": users[row.user_id].full_name if row.user_id in users else None,
                "role": users[row.user_id].role if row.user_id in users else None,
                "ip": row.ip,
                "user_agent": row.user_agent,
                "created_at": row.created_at,
                "last_seen_at": row.last_seen_at,
                "idle_expires_at": row.idle_expires_at,
                "absolute_expires_at": row.absolute_expires_at,
                "current": row.id == auth.session.id,
            }
            for row in rows
        ],
        "total": len(rows),
    }


@router.delete("/sessions/{session_id}")
def delete_session(
    session_id: str,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    from app.security.rbac import has_permission

    if not has_permission(auth.user.role, Permission.SESSIONS_REVOKE):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    session = db.get(AuthSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    target_user = db.get(User, session.user_id)
    if target_user and as_role(target_user.role) == Role.SUPER_ADMIN and as_role(auth.user.role) != Role.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Only a Super Admin can revoke a Super Admin session")
    revoke_session(db, session)
    log_event(
        db,
        "session_revoked",
        user=auth.user,
        request=request,
        details={
            "session_id": session_id,
            "target_user_id": session.user_id,
            "self": session.user_id == auth.user.id,
        },
    )
    return {"message": "Session revoked", "session_id": session_id}


@router.get("/application-info")
def application_info(
    auth: AuthContext = Depends(require_permission(Permission.SETTINGS_READ)),
) -> dict:
    settings = get_settings()
    return {
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "session": {
            "idle_minutes": settings.session_idle_minutes,
            "absolute_hours": settings.session_absolute_hours,
            "remember_days": settings.session_remember_days,
            "cookie_secure": settings.effective_cookie_secure,
            "cookie_samesite": settings.cookie_samesite,
        },
        "login": {
            "max_failures": settings.login_max_failures,
            "failure_window_minutes": settings.login_failure_window_minutes,
            "lockout_minutes": settings.login_lockout_minutes,
        },
        "password_policy": describe_policy(),
        "security": {
            "argon2id": True,
            "csrf": True,
            "http_only_cookies": True,
            "audit_logging": True,
            "server_side_rbac": True,
        },
    }
