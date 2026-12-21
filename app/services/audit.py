"""Append-only audit logging."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import Request
from sqlalchemy.orm import Session as DbSession

from app.models import AuditLog, User
from app.security.deps import get_client_ip


def log_event(
    db: DbSession,
    event: str,
    *,
    user: Optional[User] = None,
    username: Optional[str] = None,
    request: Optional[Request] = None,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    ip = get_client_ip(request) if request else None
    user_agent = request.headers.get("user-agent") if request else None
    entry = AuditLog(
        user_id=user.id if user else None,
        username=username or (user.username if user else None),
        event=event,
        ip=ip,
        user_agent=(user_agent or "")[:512] or None,
        details=details or None,
    )
    db.add(entry)
    db.commit()
