"""
User request/response schemas with Pydantic validation.
Prevents injection attacks and enforces data constraints.
"""
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field, validator
import re


class UserCreate(BaseModel):
    """Schema for user registration."""

    username: str = Field(
        ...,
        min_length=3,
        max_length=32,
        description="Alphanumeric username with underscores/hyphens only",
        example="john_doe",
    )
    email: EmailStr = Field(..., description="Valid email address")
    password: str = Field(
        ...,
        min_length=12,
        description="Strong password (12+ chars, uppercase, digit, special char)",
        example="SecurePass123!",
    )
    full_name: Optional[str] = Field(
        None,
        max_length=100,
        description="User's full name",
        example="John Doe",
    )

    @validator("username")
    def validate_username(cls, v):
        """Ensure username contains only safe characters."""
        if not re.match(r"^[a-zA-Z0-9_-]+$", v):
            raise ValueError("Username must contain only letters, numbers, underscores, or hyphens")
        return v

    @validator("password")
    def validate_password_strength(cls, v):
        """Enforce strong password policy."""
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[0-9]", v):
            raise ValueError("Password must contain at least one digit")
        if not re.search(r"[!@#$%^&*()_+\-=\[\]{};':'\\|,.<>\/?]", v):
            raise ValueError("Password must contain at least one special character")
        return v

    class Config:
        example = {
            "username": "john_doe",
            "email": "john@example.com",
            "password": "SecurePass123!",
            "full_name": "John Doe",
        }


class UserUpdate(BaseModel):
    """Schema for user profile updates."""

    email: Optional[EmailStr] = Field(None, description="New email address")
    full_name: Optional[str] = Field(None, max_length=100, description="Full name")
    phone: Optional[str] = Field(
        None,
        max_length=20,
        description="Phone number",
        example="+251911223344",
    )


class UserResponse(BaseModel):
    """Schema for user response (no password)."""

    id: str
    username: str
    email: str
    full_name: Optional[str] = None
    phone: Optional[str] = None
    is_active: bool
    mfa_enabled: bool
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class LoginRequest(BaseModel):
    """Schema for login request."""

    username: str = Field(..., min_length=1, max_length=32)
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    """Schema for token response."""

    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int


class ChangePasswordRequest(BaseModel):
    """Schema for password change."""

    current_password: str = Field(..., min_length=1)
    new_password: str = Field(
        ...,
        min_length=12,
        description="New password must meet strength requirements",
    )

    @validator("new_password")
    def validate_new_password(cls, v):
        """Enforce strong password policy on new password."""
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[0-9]", v):
            raise ValueError("Password must contain at least one digit")
        if not re.search(r"[!@#$%^&*()_+\-=\[\]{};':'\\|,.<>\/?]", v):
            raise ValueError("Password must contain at least one special character")
        return v
