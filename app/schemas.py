"""Pydantic request/response schemas. Responses never include hashes or secrets."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.security.rbac import Role

USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{3,50}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginRequest(BaseModel):
    username_or_email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=1024)
    remember_me: bool = False


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    username: str
    email: str
    role: Role
    is_active: bool
    must_change_password: bool
    created_at: datetime
    last_login_at: Optional[datetime] = None


class UserProfile(UserPublic):
    permissions: list[str] = []
    csrf_token: Optional[str] = None


class UserCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    username: str
    email: str
    password: str
    role: Role = Role.VIEWER

    @field_validator("username")
    @classmethod
    def _valid_username(cls, value: str) -> str:
        value = value.strip()
        if not USERNAME_RE.match(value):
            raise ValueError("Username must be 3-50 characters (letters, numbers, dot, dash, underscore).")
        return value

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_RE.match(value):
            raise ValueError("Invalid email address.")
        return value


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    username: Optional[str] = None
    email: Optional[str] = None
    role: Optional[Role] = None
    is_active: Optional[bool] = None

    @field_validator("username")
    @classmethod
    def _valid_username(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = value.strip()
        if not USERNAME_RE.match(value):
            raise ValueError("Username must be 3-50 characters (letters, numbers, dot, dash, underscore).")
        return value

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = value.strip().lower()
        if not EMAIL_RE.match(value):
            raise ValueError("Invalid email address.")
        return value


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=1, max_length=1024)


class AdminPasswordReset(BaseModel):
    new_password: Optional[str] = Field(default=None, max_length=1024)


class SetupRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    username: str
    email: str
    password: str

    @field_validator("username")
    @classmethod
    def _valid_username(cls, value: str) -> str:
        value = value.strip()
        if not USERNAME_RE.match(value):
            raise ValueError("Username must be 3-50 characters (letters, numbers, dot, dash, underscore).")
        return value

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_RE.match(value):
            raise ValueError("Invalid email address.")
        return value


class ToolExecuteRequest(BaseModel):
    args: Dict[str, Any] = Field(default_factory=dict)


class ApstraSettingsIn(BaseModel):
    server: str = Field(min_length=1, max_length=253)
    port: int = Field(default=443, ge=1, le=65535)
    username: str = Field(min_length=1, max_length=150)
    password: Optional[str] = Field(default=None, max_length=1024)
    verify_tls: bool = False


class AISettingsIn(BaseModel):
    provider: str = Field(default="openai-compatible", max_length=100)
    base_url: str = Field(default="", max_length=500)
    model: str = Field(default="", max_length=200)
    api_key: Optional[str] = Field(default=None, max_length=1024)


class MessageResponse(BaseModel):
    message: str
    detail: Optional[str] = None
