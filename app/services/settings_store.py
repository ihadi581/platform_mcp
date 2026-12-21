"""Encrypted application settings (Apstra connection, AI provider)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session as DbSession

from app.config import get_settings
from app.models import AppSetting, utcnow
from app.services.cache import apstra_cache

SETTING_APSTRA = "apstra_connection"
SETTING_AI = "ai_provider"


def _fernet() -> Fernet:
    return Fernet(get_settings().fernet_key)


def _encrypt(payload: Dict[str, Any]) -> str:
    return _fernet().encrypt(json.dumps(payload).encode("utf-8")).decode("utf-8")


def _decrypt(value: str) -> Dict[str, Any]:
    try:
        return json.loads(_fernet().decrypt(value.encode("utf-8")).decode("utf-8"))
    except (InvalidToken, ValueError):
        return {}


def set_json(db: DbSession, key: str, value: Dict[str, Any], updated_by: Optional[str] = None) -> None:
    existing = db.get(AppSetting, key)
    encrypted = _encrypt(value)
    if existing:
        existing.value_encrypted = encrypted
        existing.updated_by = updated_by
        existing.updated_at = utcnow()
    else:
        db.add(AppSetting(key=key, value_encrypted=encrypted, updated_by=updated_by))
    db.commit()


def get_json(db: DbSession, key: str) -> Dict[str, Any]:
    row = db.get(AppSetting, key)
    if not row:
        return {}
    return _decrypt(row.value_encrypted)


def _env_apstra() -> Dict[str, Any]:
    server = os.environ.get("APSTRA_SERVER")
    if not server:
        return {}
    return {
        "server": server,
        "port": int(os.environ.get("APSTRA_PORT", "443")),
        "username": os.environ.get("APSTRA_USERNAME", ""),
        "password": os.environ.get("APSTRA_PASSWORD", ""),
        "verify_tls": os.environ.get("APSTRA_VERIFY_TLS", "false").lower() == "true",
    }


def get_apstra_settings(db: DbSession) -> Dict[str, Any]:
    stored = get_json(db, SETTING_APSTRA)
    if stored:
        return stored
    return _env_apstra()


def save_apstra_settings(db: DbSession, data: Dict[str, Any], updated_by: Optional[str]) -> Dict[str, Any]:
    current = get_json(db, SETTING_APSTRA)
    payload = {
        "server": data["server"].strip(),
        "port": int(data.get("port", 443)),
        "username": data["username"].strip(),
        "password": data.get("password") or current.get("password", ""),
        "verify_tls": bool(data.get("verify_tls", False)),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    set_json(db, SETTING_APSTRA, payload, updated_by)
    apstra_cache.clear()
    apply_apstra_config(db)
    return payload


def apply_apstra_config(db: DbSession) -> None:
    """Apply stored/env Apstra settings to the existing apstra_core module."""
    data = get_apstra_settings(db)
    if not data:
        return
    try:
        import apstra_core

        update = {
            "server": data.get("server", apstra_core.get_config().get("server")),
            "port": str(data.get("port", 443)),
            "username": data.get("username", ""),
            "password": data.get("password", ""),
        }
        apstra_core._config.update(update)
        apstra_core._auth_headers = None
    except Exception:
        pass


def mask_apstra_settings(db: DbSession) -> Dict[str, Any]:
    data = get_apstra_settings(db)
    return {
        "server": data.get("server", ""),
        "port": int(data.get("port", 443)),
        "username": data.get("username", ""),
        "verify_tls": bool(data.get("verify_tls", False)),
        "has_password": bool(data.get("password")),
    }


def get_ai_settings(db: DbSession) -> Dict[str, Any]:
    stored = get_json(db, SETTING_AI)
    if stored:
        return stored
    return {
        "provider": os.environ.get("AI_PROVIDER", "openai-compatible"),
        "base_url": os.environ.get("AI_BASE_URL", ""),
        "model": os.environ.get("AI_MODEL", ""),
        "api_key": os.environ.get("AI_API_KEY", ""),
    }


def save_ai_settings(db: DbSession, data: Dict[str, Any], updated_by: Optional[str]) -> Dict[str, Any]:
    current = get_json(db, SETTING_AI)
    payload = {
        "provider": data.get("provider", "openai-compatible"),
        "base_url": data.get("base_url", ""),
        "model": data.get("model", ""),
        "api_key": data.get("api_key") or current.get("api_key", ""),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    set_json(db, SETTING_AI, payload, updated_by)
    return payload


def mask_ai_settings(db: DbSession) -> Dict[str, Any]:
    data = get_ai_settings(db)
    return {
        "provider": data.get("provider", ""),
        "base_url": data.get("base_url", ""),
        "model": data.get("model", ""),
        "has_api_key": bool(data.get("api_key")),
    }


def is_apstra_configured(db: DbSession) -> bool:
    """True only when a server, username, and password are available."""
    data = get_apstra_settings(db)
    if data.get("server") and data.get("username") and data.get("password"):
        return True
    try:
        import apstra_core

        config = apstra_core.get_config()
        return bool(config.get("server") and config.get("username") and config.get("password"))
    except Exception:
        return False
