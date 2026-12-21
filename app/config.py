"""Application configuration loaded from environment variables."""

from __future__ import annotations

import base64
import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Apstra Network Workspace"
    app_env: str = "development"
    app_secret_key: str = "change-me-in-production"
    database_url: str = "sqlite:///./data/apstra.db"

    cookie_name: str = "apstra_session"
    csrf_cookie_name: str = "apstra_csrf"
    pre_csrf_cookie_name: str = "apstra_csrf_pre"
    cookie_secure: Optional[bool] = None
    cookie_samesite: str = "lax"

    session_idle_minutes: int = 30
    session_absolute_hours: int = 8
    session_remember_days: int = 30

    allowed_origins: str = "http://localhost:5173,http://localhost:8000"

    login_max_failures: int = 5
    login_failure_window_minutes: int = 15
    login_lockout_minutes: int = 15
    login_ip_max_failures: int = 20

    password_min_length: int = 12

    bootstrap_admin_username: Optional[str] = None
    bootstrap_admin_email: Optional[str] = None
    bootstrap_admin_password: Optional[str] = None
    bootstrap_admin_full_name: Optional[str] = "Initial Administrator"

    static_dir: Path = BASE_DIR / "app" / "static"

    @property
    def allowed_origins_list(self):
        return [item.strip() for item in self.allowed_origins.split(",") if item.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}

    @property
    def effective_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.is_production

    @property
    def fernet_key(self) -> bytes:
        digest = hashlib.sha256(self.app_secret_key.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)


@lru_cache
def get_settings() -> Settings:
    return Settings()
