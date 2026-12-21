"""Argon2id password hashing and password policy enforcement."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import List

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.config import get_settings

_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

_COMMON_PASSWORDS = {
    "password", "password1", "password123", "qwerty", "qwerty123",
    "admin", "admin123", "administrator", "letmein", "welcome",
    "welcome1", "changeme", "apstra", "apstra123", "network", "cisco",
    "juniper", "12345678", "123456789", "1234567890", "iloveyou",
}


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, Exception):
        return False


def needs_rehash(password_hash: str) -> bool:
    try:
        return _hasher.check_needs_rehash(password_hash)
    except Exception:
        return True


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return hash_password("dummy-password-for-timing-equalization-93f!")


def verify_dummy_password(password: str) -> None:
    """Consume comparable time when a username does not exist."""
    verify_password(password, _dummy_hash())


def validate_password_policy(
    password: str,
    *,
    username: str = "",
    email: str = "",
    full_name: str = "",
) -> List[str]:
    settings = get_settings()
    errors: List[str] = []

    if len(password) < settings.password_min_length:
        errors.append(f"Password must be at least {settings.password_min_length} characters long.")
    if not re.search(r"[A-Z]", password):
        errors.append("Password must contain an uppercase letter.")
    if not re.search(r"[a-z]", password):
        errors.append("Password must contain a lowercase letter.")
    if not re.search(r"[0-9]", password):
        errors.append("Password must contain a digit.")
    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("Password must contain a symbol.")
    if password.lower() in _COMMON_PASSWORDS:
        errors.append("Password is too common.")
    if re.search(r"(.)\1{3,}", password):
        errors.append("Password must not contain repeated characters.")

    lowered = password.lower()
    identity_parts = [
        part for part in re.split(r"[^a-z0-9]+", f"{username} {email} {full_name}".lower())
        if len(part) >= 3
    ]
    for part in identity_parts:
        if part in lowered:
            errors.append("Password must not contain your username, email, or name.")
            break

    return errors


def password_is_strong(password: str, **kwargs) -> bool:
    return not validate_password_policy(password, **kwargs)


def describe_policy() -> dict:
    settings = get_settings()
    return {
        "min_length": settings.password_min_length,
        "requires_uppercase": True,
        "requires_lowercase": True,
        "requires_digit": True,
        "requires_symbol": True,
        "disallows_identity": True,
    }
