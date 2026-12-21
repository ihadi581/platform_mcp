"""First-run bootstrap: create the initial Super Admin exactly once."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.models import User
from app.routers.auth import set_session_cookies
from app.schemas import SetupRequest
from app.security.csrf import enforce_same_origin, issue_pre_csrf, validate_pre_csrf
from app.security.deps import get_client_ip
from app.security.rbac import Role
from app.security.sessions import create_session
from app.services.audit import log_event
from app.services.users import UserValidationError, create_user

router = APIRouter(prefix="/api/setup", tags=["setup"])


@router.get("/status")
def setup_status(response: Response, db: DbSession = Depends(get_db)) -> dict:
    count = db.query(User).count()
    return {
        "required": count == 0,
        "bootstrapped": count > 0,
        "csrf_token": issue_pre_csrf(response) if count == 0 else None,
    }


@router.post("")
def perform_setup(
    payload: SetupRequest,
    request: Request,
    response: Response,
    db: DbSession = Depends(get_db),
) -> dict:
    enforce_same_origin(request)
    validate_pre_csrf(request)

    if db.query(User).count() > 0:
        raise HTTPException(status_code=403, detail="Setup has already been completed")

    try:
        user = create_user(
            db,
            full_name=payload.full_name,
            username=payload.username,
            email=payload.email,
            password=payload.password,
            role=Role.SUPER_ADMIN,
        )
    except UserValidationError as exc:
        raise HTTPException(status_code=400, detail={"message": str(exc), "errors": exc.errors})

    log_event(db, "setup", user=user, request=request, details={"role": Role.SUPER_ADMIN.value})
    session, token, csrf_token = create_session(
        db,
        user,
        remember=False,
        ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    set_session_cookies(response, token, csrf_token, False)
    return {
        "message": "Initial Super Admin created",
        "user_id": user.id,
        "csrf_token": csrf_token,
    }
