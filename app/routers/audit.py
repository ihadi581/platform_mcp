"""Audit log viewer (Admin and Super Admin)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.models import AuditLog
from app.security.deps import AuthContext, require_permission
from app.security.rbac import Permission

router = APIRouter(prefix="/api/audit", tags=["audit"])


def _parse(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


@router.get("")
def list_audit(
    event: Optional[str] = None,
    username: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    auth: AuthContext = Depends(require_permission(Permission.AUDIT_READ)),
    db: DbSession = Depends(get_db),
) -> dict:
    query = db.query(AuditLog)
    if event:
        query = query.filter(AuditLog.event == event)
    if username:
        query = query.filter(AuditLog.username.ilike(f"%{username}%"))
    start = _parse(date_from)
    end = _parse(date_to)
    if start:
        query = query.filter(AuditLog.created_at >= start)
    if end:
        query = query.filter(AuditLog.created_at <= end)

    total = query.count()
    rows = (
        query.order_by(AuditLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "entries": [
            {
                "id": row.id,
                "created_at": row.created_at,
                "user_id": row.user_id,
                "username": row.username,
                "event": row.event,
                "ip": row.ip,
                "user_agent": row.user_agent,
                "details": row.details,
            }
            for row in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }
