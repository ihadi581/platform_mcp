"""FastAPI dependencies for authentication, authorization, and CSRF."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from app.config import get_settings
from app.db import get_db
from app.models import AuthSession, User
from app.security.csrf import validate_session_csrf
from app.security.rbac import Permission, Role, has_permission
from app.security.sessions import validate_session


@dataclass
class AuthContext:
    session: AuthSession
    user: User


def get_client_ip(request: Request) -> Optional[str]:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host if request.client else None


def _extract_token(request: Request) -> Optional[str]:
    settings = get_settings()
    token = request.cookies.get(settings.cookie_name)
    if token:
        return token
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


def get_auth_context(request: Request, db: DbSession = Depends(get_db)) -> AuthContext:
    session, user, reason = validate_session(db, _extract_token(request))
    if not session or not user:
        detail = "Session expired" if reason == "expired" else "Not authenticated"
        raise HTTPException(status_code=401, detail=detail)
    return AuthContext(session=session, user=user)


def get_current_user(auth: AuthContext = Depends(get_auth_context)) -> User:
    return auth.user


def require_permission(permission: Permission):
    def dependency(auth: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if not has_permission(auth.user.role, permission):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return auth

    return dependency


def require_roles(*roles: Role):
    allowed = {role.value if isinstance(role, Role) else str(role) for role in roles}

    def dependency(auth: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if auth.user.role not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return auth

    return dependency


def require_csrf(request: Request, auth: AuthContext = Depends(get_auth_context)) -> AuthContext:
    validate_session_csrf(request, auth.session)
    return auth
