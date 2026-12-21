"""Read-only AI network assistant endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.schemas_network import ChatRequest
from app.security.deps import AuthContext, get_auth_context, require_csrf
from app.services.assistant_service import chat
from app.services.audit import log_event
from app.services.network_service import NetworkService
from app.services.settings_store import get_ai_settings

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.get("/status")
def assistant_status(
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    settings = get_ai_settings(db)
    return {
        "provider_configured": bool(settings.get("base_url") and settings.get("model")),
        "provider": settings.get("provider") or "openai-compatible",
        "model": settings.get("model") or None,
        "fallback_available": True,
    }


@router.post("/chat")
def assistant_chat(
    payload: ChatRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    service = NetworkService(db, auth.user, request)
    result = chat(
        db,
        auth.user,
        service,
        [message.model_dump() for message in payload.messages],
        payload.blueprint_id,
    )
    log_event(
        db,
        "assistant_query",
        user=auth.user,
        request=request,
        details={
            "mode": result.get("mode"),
            "blueprint_id": payload.blueprint_id,
            "message_count": len(payload.messages),
        },
    )
    return result
