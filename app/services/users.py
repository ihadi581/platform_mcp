"""User lookup and mutation helpers shared by routers."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session as DbSession

from app.models import User, utcnow
from app.security.passwords import hash_password, validate_password_policy
from app.security.rbac import Role


class UserValidationError(ValueError):
    def __init__(self, message: str, errors: Optional[list] = None):
        super().__init__(message)
        self.errors = errors or [message]


def normalize_username(value: str) -> str:
    return (value or "").strip().lower()


def find_by_login(db: DbSession, value: str) -> Optional[User]:
    normalized = normalize_username(value)
    return (
        db.query(User)
        .filter(or_(func.lower(User.username) == normalized, func.lower(User.email) == normalized))
        .one_or_none()
    )


def find_by_username(db: DbSession, username: str) -> Optional[User]:
    return db.query(User).filter(func.lower(User.username) == normalize_username(username)).one_or_none()


def find_by_email(db: DbSession, email: str) -> Optional[User]:
    return db.query(User).filter(func.lower(User.email) == normalize_username(email)).one_or_none()


def ensure_unique(db: DbSession, *, username: str, email: str, exclude_id: Optional[str] = None) -> None:
    q_username = db.query(User).filter(func.lower(User.username) == normalize_username(username))
    q_email = db.query(User).filter(func.lower(User.email) == normalize_username(email))
    if exclude_id:
        q_username = q_username.filter(User.id != exclude_id)
        q_email = q_email.filter(User.id != exclude_id)
    if q_username.first():
        raise UserValidationError("Username is already in use.")
    if q_email.first():
        raise UserValidationError("Email is already in use.")


def create_user(
    db: DbSession,
    *,
    full_name: str,
    username: str,
    email: str,
    password: str,
    role: Role,
    must_change_password: bool = False,
) -> User:
    errors = validate_password_policy(password, username=username, email=email, full_name=full_name)
    if errors:
        raise UserValidationError(errors[0], errors)
    ensure_unique(db, username=username, email=email)

    user = User(
        full_name=full_name.strip(),
        username=username.strip(),
        email=email.strip().lower(),
        password_hash=hash_password(password),
        role=role.value,
        is_active=True,
        must_change_password=must_change_password,
        password_changed_at=utcnow(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def count_super_admins(db: DbSession, *, active_only: bool = True) -> int:
    query = db.query(User).filter(User.role == Role.SUPER_ADMIN.value)
    if active_only:
        query = query.filter(User.is_active.is_(True))
    return query.count()
