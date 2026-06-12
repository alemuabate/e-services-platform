"""
Identity Service — User Pydantic Schemas
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    phone: str | None = Field(default=None, pattern=r"^\+?[1-9]\d{6,14}$")
    password: str = Field(min_length=10, max_length=128)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit.")
        return v


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone: str | None = Field(default=None, pattern=r"^\+?[1-9]\d{6,14}$")


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    fayda_national_id: str | None
    fayda_verified: bool
    is_active: bool
    is_verified: bool
    mfa_enabled: bool
    role_names: list[str]
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class UserListRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    is_verified: bool
    role_names: list[str]
    created_at: datetime


class AdminUserUpdate(BaseModel):
    """Admin-only user update schema."""
    is_active: bool | None = None
    is_verified: bool | None = None
    is_superadmin: bool | None = None
    role_ids: list[uuid.UUID] | None = None
