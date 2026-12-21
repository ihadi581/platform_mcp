"""Admin-only user management endpoints with privilege-escalation guards."""

from __future__ import annotations

import secrets
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import or_
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.models import User, utcnow
from app.schemas import AdminPasswordReset, UserCreate, UserPublic, UserUpdate
from app.security.deps import AuthContext, require_csrf, require_permission
from app.security.passwords import hash_password, validate_password_policy
from app.security.rbac import Permission, Role, as_role, can_manage_role, has_permission
from app.security.sessions import revoke_all_for_user
from app.services.audit import log_event
from app.services.users import (
    UserValidationError,
    count_super_admins,
    create_user,
    ensure_unique,
)

router = APIRouter(prefix="/api/users", tags=["users"])


def _get_target(db: DbSession, user_id: str) -> User:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _guard_target(actor: User, target: User) -> None:
    if as_role(target.role) == Role.SUPER_ADMIN and as_role(actor.role) != Role.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Only a Super Admin can manage a Super Admin account")
    if not can_manage_role(actor.role, target.role):
        raise HTTPException(status_code=403, detail="Insufficient permissions for this account")


def _guard_last_super_admin(db: DbSession, target: User, *, disabling: bool = True) -> None:
    if as_role(target.role) == Role.SUPER_ADMIN and target.is_active:
        if disabling and count_super_admins(db, active_only=True) <= 1:
            raise HTTPException(status_code=400, detail="Cannot remove the last active Super Admin")


@router.get("")
def list_users(
    search: str = "",
    role: Optional[str] = None,
    status: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(require_permission(Permission.USERS_READ)),
    db: DbSession = Depends(get_db),
) -> dict:
    query = db.query(User)
    if as_role(auth.user.role) != Role.SUPER_ADMIN:
        query = query.filter(User.role != Role.SUPER_ADMIN.value)

    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(User.full_name.ilike(like), User.username.ilike(like), User.email.ilike(like))
        )
    if role:
        try:
            role_value = Role(role).value
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid role filter")
        query = query.filter(User.role == role_value)
    if status:
        if status == "active":
            query = query.filter(User.is_active.is_(True))
        elif status == "disabled":
            query = query.filter(User.is_active.is_(False))
        else:
            raise HTTPException(status_code=400, detail="Invalid status filter")

    total = query.count()
    users = (
        query.order_by(User.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "users": [UserPublic.model_validate(user).model_dump(mode="json") for user in users],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("")
def create_new_user(
    payload: UserCreate,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    if not has_permission(auth.user.role, Permission.USERS_WRITE):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    if payload.role == Role.SUPER_ADMIN and as_role(auth.user.role) != Role.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Only a Super Admin can create a Super Admin")
    if not can_manage_role(auth.user.role, payload.role):
        raise HTTPException(status_code=403, detail="Cannot create a user with this role")

    try:
        user = create_user(
            db,
            full_name=payload.full_name,
            username=payload.username,
            email=payload.email,
            password=payload.password,
            role=payload.role,
            must_change_password=True,
        )
    except UserValidationError as exc:
        raise HTTPException(status_code=400, detail={"message": str(exc), "errors": exc.errors})

    log_event(
        db,
        "user_created",
        user=auth.user,
        request=request,
        details={"target_id": user.id, "target_username": user.username, "role": user.role},
    )
    return UserPublic.model_validate(user).model_dump(mode="json")


@router.patch("/{user_id}")
def update_user(
    user_id: str,
    payload: UserUpdate,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    if not has_permission(auth.user.role, Permission.USERS_WRITE):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    target = _get_target(db, user_id)
    _guard_target(auth.user, target)

    changes: dict = {}
    if payload.role is not None and payload.role.value != target.role:
        if payload.role == Role.SUPER_ADMIN and as_role(auth.user.role) != Role.SUPER_ADMIN:
            raise HTTPException(status_code=403, detail="Only a Super Admin can assign the Super Admin role")
        if not can_manage_role(auth.user.role, payload.role):
            raise HTTPException(status_code=403, detail="Cannot assign this role")
        if target.id == auth.user.id:
            raise HTTPException(status_code=400, detail="You cannot change your own role")
        _guard_last_super_admin(db, target, disabling=True)
        changes["role"] = {"from": target.role, "to": payload.role.value}
        target.role = payload.role.value

    if payload.is_active is not None and payload.is_active != target.is_active:
        if not payload.is_active:
            if target.id == auth.user.id:
                raise HTTPException(status_code=400, detail="You cannot disable your own account")
            _guard_last_super_admin(db, target, disabling=True)
            revoke_all_for_user(db, target.id)
        changes["is_active"] = payload.is_active
        target.is_active = payload.is_active

    if payload.username is not None and payload.username != target.username:
        ensure_unique(db, username=payload.username, email=target.email, exclude_id=target.id)
        changes["username"] = {"from": target.username, "to": payload.username}
        target.username = payload.username.strip()

    if payload.email is not None and payload.email != target.email:
        ensure_unique(db, username=target.username, email=payload.email, exclude_id=target.id)
        changes["email"] = {"from": target.email, "to": payload.email}
        target.email = payload.email.strip().lower()

    if payload.full_name is not None and payload.full_name != target.full_name:
        changes["full_name"] = {"from": target.full_name, "to": payload.full_name}
        target.full_name = payload.full_name.strip()

    target.updated_at = utcnow()
    db.commit()
    db.refresh(target)

    if changes:
        log_event(
            db,
            "user_updated",
            user=auth.user,
            request=request,
            details={"target_id": target.id, "target_username": target.username, "changes": changes},
        )
    return UserPublic.model_validate(target).model_dump(mode="json")


def _generate_temp_password(username: str, full_name: str, email: str) -> str:
    while True:
        candidate = secrets.token_urlsafe(12) + "aA1!"
        if not validate_password_policy(candidate, username=username, email=email, full_name=full_name):
            return candidate


@router.post("/{user_id}/reset-password")
def reset_password(
    user_id: str,
    payload: AdminPasswordReset,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    if not has_permission(auth.user.role, Permission.USERS_WRITE):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    target = _get_target(db, user_id)
    _guard_target(auth.user, target)
    if target.id == auth.user.id:
        raise HTTPException(status_code=400, detail="Use the change password page for your own account")

    temp_password = payload.new_password or _generate_temp_password(
        target.username, target.full_name, target.email
    )
    if payload.new_password:
        errors = validate_password_policy(
            payload.new_password,
            username=target.username,
            email=target.email,
            full_name=target.full_name,
        )
        if errors:
            raise HTTPException(status_code=400, detail={"message": errors[0], "errors": errors})

    target.password_hash = hash_password(temp_password)
    target.must_change_password = True
    target.password_changed_at = utcnow()
    target.updated_at = utcnow()
    db.commit()
    revoke_all_for_user(db, target.id)

    log_event(
        db,
        "password_reset",
        user=auth.user,
        request=request,
        details={"target_id": target.id, "target_username": target.username},
    )
    return {
        "message": "Password reset successfully. All active sessions were invalidated.",
        "temporary_password": temp_password,
        "must_change_password": True,
    }


@router.post("/{user_id}/enable")
def enable_user(
    user_id: str,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    if not has_permission(auth.user.role, Permission.USERS_WRITE):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    target = _get_target(db, user_id)
    _guard_target(auth.user, target)
    target.is_active = True
    target.updated_at = utcnow()
    db.commit()
    log_event(db, "user_enabled", user=auth.user, request=request, details={"target_id": target.id, "target_username": target.username})
    return UserPublic.model_validate(target).model_dump(mode="json")


@router.post("/{user_id}/disable")
def disable_user(
    user_id: str,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    if not has_permission(auth.user.role, Permission.USERS_WRITE):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    target = _get_target(db, user_id)
    _guard_target(auth.user, target)
    if target.id == auth.user.id:
        raise HTTPException(status_code=400, detail="You cannot disable your own account")
    _guard_last_super_admin(db, target, disabling=True)

    target.is_active = False
    target.updated_at = utcnow()
    db.commit()
    revoke_all_for_user(db, target.id)
    log_event(db, "user_disabled", user=auth.user, request=request, details={"target_id": target.id, "target_username": target.username})
    return UserPublic.model_validate(target).model_dump(mode="json")


@router.delete("/{user_id}")
def delete_user(
    user_id: str,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    if not has_permission(auth.user.role, Permission.USERS_DELETE):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    target = _get_target(db, user_id)
    _guard_target(auth.user, target)
    if target.id == auth.user.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account")
    _guard_last_super_admin(db, target, disabling=True)

    target_id = target.id
    target_username = target.username
    log_event(db, "user_deleted", user=auth.user, request=request, details={"target_id": target_id, "target_username": target_username})
    db.delete(target)
    db.commit()
    return {"message": "User deleted", "user_id": target_id}
