"""Authentication routes: login, logout, profile, session, password change."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session as DbSession

from app.config import get_settings
from app.db import get_db
from app.models import utcnow
from app.schemas import LoginRequest, PasswordChange, UserProfile
from app.security.csrf import (
    clear_pre_csrf,
    clear_session_csrf,
    enforce_same_origin,
    issue_pre_csrf,
    issue_session_csrf,
    validate_pre_csrf,
    validate_session_csrf,
)
from app.security.deps import AuthContext, get_auth_context, get_client_ip, require_csrf
from app.security.passwords import (
    hash_password,
    needs_rehash,
    validate_password_policy,
    verify_dummy_password,
    verify_password,
)
from app.security.rate_limit import lockout_seconds, record_attempt
from app.security.rbac import ROLE_PERMISSIONS, as_role
from app.security.sessions import (
    create_session,
    revoke_all_for_user,
    revoke_session,
    validate_session,
)
from app.services.audit import log_event
from app.services.users import find_by_login

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _profile(user, extra: Optional[dict] = None) -> dict:
    permissions = sorted(permission.value for permission in ROLE_PERMISSIONS.get(as_role(user.role), set()))
    data = UserProfile.model_validate(user).model_dump(mode="json")
    data["permissions"] = permissions
    if extra:
        data.update(extra)
    return data


def set_session_cookies(response: Response, token: str, csrf_token: str, remember: bool) -> None:
    settings = get_settings()
    if remember:
        max_age = settings.session_remember_days * 24 * 3600
    else:
        max_age = settings.session_absolute_hours * 3600
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        max_age=max_age,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
    issue_session_csrf(response, csrf_token, max_age)


def clear_session_cookies(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(settings.cookie_name, path="/")
    clear_session_csrf(response)


@router.get("/csrf")
def get_csrf_token(response: Response) -> dict:
    token = issue_pre_csrf(response)
    return {"csrf_token": token}


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response, db: DbSession = Depends(get_db)) -> dict:
    enforce_same_origin(request)
    validate_pre_csrf(request)

    ip = get_client_ip(request)
    username = payload.username_or_email.strip()
    normalized = username.lower()

    remaining = lockout_seconds(db, normalized, ip)
    if remaining > 0:
        log_event(
            db,
            "login_locked",
            username=normalized,
            request=request,
            details={"retry_after_seconds": remaining},
        )
        raise HTTPException(
            status_code=429,
            detail="Too many failed attempts. Please try again later.",
            headers={"Retry-After": str(remaining)},
        )

    user = find_by_login(db, username)
    valid_password = False
    if user:
        valid_password = verify_password(payload.password, user.password_hash)
    else:
        verify_dummy_password(payload.password)

    if not user or not valid_password:
        record_attempt(db, normalized, ip, False)
        log_event(
            db,
            "login_failure",
            username=normalized,
            request=request,
            details={"reason": "invalid_credentials"},
        )
        raise HTTPException(status_code=401, detail="Invalid username or password")

    if not user.is_active:
        record_attempt(db, normalized, ip, False)
        log_event(
            db,
            "login_failure",
            user=user,
            request=request,
            details={"reason": "account_disabled"},
        )
        raise HTTPException(status_code=403, detail="This account is disabled. Contact an administrator.")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    user.last_login_at = utcnow()
    db.commit()
    record_attempt(db, normalized, ip, True)

    session, token, csrf_token = create_session(
        db,
        user,
        remember=payload.remember_me,
        ip=ip,
        user_agent=request.headers.get("user-agent"),
    )
    log_event(db, "login_success", user=user, request=request, details={"session_id": session.id})

    clear_pre_csrf(response)
    set_session_cookies(response, token, csrf_token, payload.remember_me)
    return _profile(user, {"csrf_token": csrf_token, "remember_me": payload.remember_me})


@router.post("/logout")
def logout(request: Request, response: Response, db: DbSession = Depends(get_db)) -> dict:
    settings = get_settings()
    token = request.cookies.get(settings.cookie_name)
    session, user, _ = validate_session(db, token)
    if session:
        validate_session_csrf(request, session)
        revoke_session(db, session)
        if user:
            log_event(db, "logout", user=user, request=request)
    clear_session_cookies(response)
    return {"message": "Logged out"}


@router.get("/me")
def me(request: Request, auth: AuthContext = Depends(get_auth_context)) -> dict:
    settings = get_settings()
    return _profile(auth.user, {"csrf_token": request.cookies.get(settings.csrf_cookie_name)})


@router.get("/session")
def session_status(auth: AuthContext = Depends(get_auth_context)) -> dict:
    return {
        "authenticated": True,
        "user_id": auth.user.id,
        "role": auth.user.role,
        "session_expires_at": auth.session.absolute_expires_at,
        "idle_expires_at": auth.session.idle_expires_at,
    }


@router.post("/change-password")
def change_password(
    payload: PasswordChange,
    request: Request,
    response: Response,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    user = auth.user
    if not verify_password(payload.current_password, user.password_hash):
        log_event(db, "password_change_failed", user=user, request=request)
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="New password must be different from the current password")

    errors = validate_password_policy(
        payload.new_password,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
    )
    if errors:
        raise HTTPException(status_code=400, detail={"message": errors[0], "errors": errors})

    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    user.password_changed_at = utcnow()
    db.commit()

    revoke_all_for_user(db, user.id, except_session_id=auth.session.id)
    revoke_session(db, auth.session)
    session, token, csrf_token = create_session(
        db,
        user,
        remember=False,
        ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    log_event(db, "password_change", user=user, request=request, details={"session_id": session.id})
    set_session_cookies(response, token, csrf_token, False)
    return {"message": "Password changed successfully", "csrf_token": csrf_token}
