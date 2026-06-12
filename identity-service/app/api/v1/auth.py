"""
Identity Service — Auth API Router (v1)
Endpoints: register, login, MFA, refresh, logout, password management.
"""
from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.security import CurrentUser
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    MFALoginRequest,
    MFASetupResponse,
    MFAVerifyRequest,
    PasswordChangeRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshTokenRequest,
    TokenResponse,
)
from app.services.auth.auth_service import AuthService

router = APIRouter()
logger = logging.getLogger(__name__)


def _get_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    return forwarded.split(",")[0].strip() if forwarded else request.client.host if request.client else None


# ── Registration ──────────────────────────────────────────────────────────────

@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    payload: dict,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Register a new citizen account."""
    from app.schemas.user import UserCreate, UserRead
    data = UserCreate(**payload)
    svc = AuthService(db)
    user = await svc.register(
        email=data.email,
        full_name=data.full_name,
        password=data.password,
        phone=data.phone,
    )
    return {"success": True, "message": "Registration successful. Please verify your email.", "data": UserRead.model_validate(user)}


# ── Login ─────────────────────────────────────────────────────────────────────

@router.post("/login", response_model=TokenResponse)
async def login(
    credentials: LoginRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Authenticate with email + password.
    Returns token pair, or 403 MFA_REQUIRED if MFA is enabled.
    """
    svc = AuthService(db)
    return await svc.authenticate(credentials, ip_address=_get_ip(request))


@router.post("/login/mfa", response_model=TokenResponse)
async def login_mfa(
    payload: MFALoginRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Complete login with TOTP MFA code (called after /login returns MFA_REQUIRED)."""
    svc = AuthService(db)
    return await svc.authenticate_with_mfa(
        user_id=payload.session_token,
        totp_code=payload.code,
        ip_address=_get_ip(request),
    )


# ── Token Refresh ─────────────────────────────────────────────────────────────

@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    payload: RefreshTokenRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Rotate a refresh token and return a new token pair."""
    svc = AuthService(db)
    return await svc.refresh_tokens(payload.refresh_token)


# ── Logout ────────────────────────────────────────────────────────────────────

@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: LogoutRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Revoke the current session or all sessions."""
    svc = AuthService(db)
    await svc.logout(
        user_id=current_user.user_id,
        refresh_token=payload.refresh_token,
        logout_all=payload.logout_all,
    )


# ── MFA Management ────────────────────────────────────────────────────────────

@router.post("/mfa/setup", response_model=MFASetupResponse)
async def mfa_setup(
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Generate TOTP secret and QR code for MFA enrollment."""
    svc = AuthService(db)
    return await svc.setup_mfa(current_user.user_id)


@router.post("/mfa/verify", status_code=status.HTTP_200_OK)
async def mfa_verify(
    payload: MFAVerifyRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Verify first TOTP code to activate MFA on the account."""
    svc = AuthService(db)
    await svc.confirm_mfa(current_user.user_id, payload.code)
    return {"success": True, "message": "MFA enabled successfully."}


@router.delete("/mfa/disable", status_code=status.HTTP_200_OK)
async def mfa_disable(
    payload: MFAVerifyRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Disable MFA by verifying the current TOTP code."""
    svc = AuthService(db)
    await svc.disable_mfa(current_user.user_id, payload.code)
    return {"success": True, "message": "MFA disabled."}


# ── Password Management ───────────────────────────────────────────────────────

@router.post("/password/change", status_code=status.HTTP_200_OK)
async def password_change(
    payload: PasswordChangeRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Change the authenticated user's password."""
    from app.models.user import User
    from app.core.security import hash_password, verify_password

    user = await db.get(User, current_user.user_id)
    if not verify_password(payload.current_password, user.hashed_password):
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Current password is incorrect.")

    user.hashed_password = hash_password(payload.new_password)
    await db.commit()
    return {"success": True, "message": "Password updated successfully."}


@router.post("/password/reset-request", status_code=status.HTTP_200_OK)
async def password_reset_request(
    payload: PasswordResetRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Request a password reset email (always returns 200 to prevent enumeration)."""
    # TODO: generate reset token, store in Redis, send email via notification-service
    logger.info("Password reset requested for: %s", payload.email)
    return {"success": True, "message": "If this email is registered, a reset link has been sent."}


@router.post("/password/reset-confirm", status_code=status.HTTP_200_OK)
async def password_reset_confirm(
    payload: PasswordResetConfirm,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Confirm a password reset using the token from the email."""
    # TODO: validate reset token from Redis, update password
    return {"success": True, "message": "Password reset successfully. Please log in."}
