"""CSRF protection: pre-auth double-submit token + session-bound token."""

from __future__ import annotations

import secrets
from typing import Optional
from urllib.parse import urlparse

from fastapi import HTTPException, Request, Response

from app.config import get_settings
from app.models import AuthSession
from app.security.sessions import verify_csrf

CSRF_HEADER = "X-CSRF-Token"


def _set_cookie(response: Response, name: str, value: str, *, max_age: int, http_only: bool) -> None:
    settings = get_settings()
    response.set_cookie(
        key=name,
        value=value,
        max_age=max_age,
        httponly=http_only,
        secure=settings.effective_cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )


def issue_pre_csrf(response: Response) -> str:
    settings = get_settings()
    token = secrets.token_urlsafe(32)
    _set_cookie(response, settings.pre_csrf_cookie_name, token, max_age=3600, http_only=False)
    return token


def clear_pre_csrf(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(settings.pre_csrf_cookie_name, path="/")


def issue_session_csrf(response: Response, token: str, max_age: int) -> None:
    settings = get_settings()
    _set_cookie(response, settings.csrf_cookie_name, token, max_age=max_age, http_only=False)


def clear_session_csrf(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(settings.csrf_cookie_name, path="/")


def validate_pre_csrf(request: Request) -> None:
    settings = get_settings()
    cookie_token = request.cookies.get(settings.pre_csrf_cookie_name)
    header_token = request.headers.get(CSRF_HEADER)
    if not cookie_token or not header_token or not secrets.compare_digest(cookie_token, header_token):
        raise HTTPException(status_code=403, detail="CSRF validation failed")


def validate_session_csrf(request: Request, session: AuthSession) -> None:
    header_token = request.headers.get(CSRF_HEADER)
    if not verify_csrf(session, header_token):
        raise HTTPException(status_code=403, detail="CSRF validation failed")


def enforce_same_origin(request: Request) -> None:
    """Reject obviously cross-origin unsafe requests when an Origin header is present."""
    origin = request.headers.get("origin")
    if not origin:
        return
    settings = get_settings()
    if origin in settings.allowed_origins_list:
        return
    host = request.headers.get("x-forwarded-host") or request.headers.get("host", "")
    parsed = urlparse(origin)
    if parsed.netloc == host:
        return
    raise HTTPException(status_code=403, detail="Cross-origin request rejected")
