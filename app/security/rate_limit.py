"""Database-backed login rate limiting and brute-force protection."""

from __future__ import annotations

from datetime import timedelta
from typing import Optional

from sqlalchemy.orm import Session as DbSession

from app.config import get_settings
from app.models import LoginAttempt, utcnow


def normalize_username(value: str) -> str:
    return (value or "").strip().lower()


def record_attempt(db: DbSession, username: str, ip: Optional[str], success: bool) -> None:
    db.add(
        LoginAttempt(
            username_normalized=normalize_username(username),
            ip=ip,
            success=success,
        )
    )
    if success:
        window_start = utcnow() - timedelta(minutes=get_settings().login_failure_window_minutes)
        db.query(LoginAttempt).filter(
            LoginAttempt.username_normalized == normalize_username(username),
            LoginAttempt.success.is_(False),
            LoginAttempt.created_at >= window_start,
        ).delete(synchronize_session=False)
    db.commit()


def _remaining_for(query, threshold: int, lockout_minutes: int) -> int:
    if query.count() < threshold:
        return 0
    latest = query.order_by(LoginAttempt.created_at.desc()).first()
    if not latest:
        return 0
    unlock_at = latest.created_at + timedelta(minutes=lockout_minutes)
    remaining = int((unlock_at - utcnow()).total_seconds())
    return max(0, remaining)


def lockout_seconds(db: DbSession, username: str, ip: Optional[str]) -> int:
    settings = get_settings()
    window_start = utcnow() - timedelta(minutes=settings.login_failure_window_minutes)

    user_query = db.query(LoginAttempt).filter(
        LoginAttempt.username_normalized == normalize_username(username),
        LoginAttempt.success.is_(False),
        LoginAttempt.created_at >= window_start,
    )
    remaining = _remaining_for(user_query, settings.login_max_failures, settings.login_lockout_minutes)
    if remaining:
        return remaining

    if ip:
        ip_query = db.query(LoginAttempt).filter(
            LoginAttempt.ip == ip,
            LoginAttempt.success.is_(False),
            LoginAttempt.created_at >= window_start,
        )
        remaining = _remaining_for(ip_query, settings.login_ip_max_failures, settings.login_lockout_minutes)
    return remaining
