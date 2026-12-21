"""Server-side opaque session management with hashed tokens at rest."""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from typing import Optional, Tuple

from sqlalchemy.orm import Session as DbSession

from app.config import get_settings
from app.models import AuthSession, User, utcnow


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def create_session(
    db: DbSession,
    user: User,
    *,
    remember: bool = False,
    ip: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Tuple[AuthSession, str, str]:
    settings = get_settings()
    now = utcnow()
    token = secrets.token_urlsafe(48)
    csrf_token = secrets.token_urlsafe(32)

    if remember:
        absolute = now + timedelta(days=settings.session_remember_days)
    else:
        absolute = now + timedelta(hours=settings.session_absolute_hours)
    idle = min(now + timedelta(minutes=settings.session_idle_minutes), absolute)

    session = AuthSession(
        user_id=user.id,
        token_hash=_sha256(token),
        csrf_hash=_sha256(csrf_token),
        created_at=now,
        last_seen_at=now,
        idle_expires_at=idle,
        absolute_expires_at=absolute,
        ip=ip,
        user_agent=(user_agent or "")[:512] or None,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session, token, csrf_token


def find_session(db: DbSession, token: Optional[str]) -> Optional[AuthSession]:
    if not token:
        return None
    return (
        db.query(AuthSession)
        .filter(AuthSession.token_hash == _sha256(token))
        .one_or_none()
    )


def validate_session(db: DbSession, token: Optional[str]) -> Tuple[Optional[AuthSession], Optional[User], Optional[str]]:
    """Return (session, user, reason). reason is one of expired/revoked/disabled."""
    session = find_session(db, token)
    if not session:
        return None, None, "invalid"
    if session.revoked_at is not None:
        return None, None, "revoked"

    now = utcnow()
    if now >= session.absolute_expires_at or now >= session.idle_expires_at:
        session.revoked_at = now
        db.commit()
        return None, None, "expired"

    user = db.get(User, session.user_id)
    if not user or not user.is_active:
        session.revoked_at = now
        db.commit()
        return None, None, "disabled"

    settings = get_settings()
    session.last_seen_at = now
    session.idle_expires_at = min(
        now + timedelta(minutes=settings.session_idle_minutes),
        session.absolute_expires_at,
    )
    db.commit()
    return session, user, None


def verify_csrf(session: AuthSession, csrf_token: Optional[str]) -> bool:
    if not csrf_token:
        return False
    return secrets.compare_digest(session.csrf_hash, _sha256(csrf_token))


def revoke_session(db: DbSession, session: AuthSession) -> None:
    if session.revoked_at is None:
        session.revoked_at = utcnow()
        db.commit()


def revoke_all_for_user(db: DbSession, user_id: str, *, except_session_id: Optional[str] = None) -> int:
    query = db.query(AuthSession).filter(
        AuthSession.user_id == user_id,
        AuthSession.revoked_at.is_(None),
    )
    if except_session_id:
        query = query.filter(AuthSession.id != except_session_id)
    count = 0
    now = utcnow()
    for item in query.all():
        item.revoked_at = now
        count += 1
    db.commit()
    return count
