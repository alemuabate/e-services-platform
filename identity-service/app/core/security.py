"""
Identity Service — Security Utilities
Password hashing (Argon2), TOTP MFA, RBAC dependency injection.
"""
from __future__ import annotations

import logging
import uuid
from typing import Annotated

import pyotp
import qrcode
import qrcode.image.svg
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext

from app.core.config import settings
from app.core.jwt import decode_token, is_token_blacklisted

logger = logging.getLogger(__name__)

# ── Password Hashing ──────────────────────────────────────────────────────────

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against an Argon2 hash."""
    return pwd_context.verify(plain_password, hashed_password)


# ── TOTP / MFA ────────────────────────────────────────────────────────────────

def generate_totp_secret() -> str:
    """Generate a new TOTP secret key."""
    return pyotp.random_base32()


def get_totp_uri(secret: str, user_email: str) -> str:
    """Get the TOTP provisioning URI for QR code generation."""
    return pyotp.totp.TOTP(secret).provisioning_uri(
        name=user_email,
        issuer_name=settings.MFA_ISSUER_NAME,
    )


def generate_totp_qr_svg(secret: str, user_email: str) -> str:
    """Generate an SVG QR code for TOTP registration."""
    uri = get_totp_uri(secret, user_email)
    img = qrcode.make(uri, image_factory=qrcode.image.svg.SvgImage)
    import io
    buffer = io.BytesIO()
    img.save(buffer)
    return buffer.getvalue().decode()


def verify_totp(secret: str, code: str) -> bool:
    """
    Verify a TOTP code against the secret.
    Allows ±1 interval window to handle clock skew.
    """
    totp = pyotp.TOTP(secret, interval=settings.MFA_OTP_INTERVAL)
    return totp.verify(code, valid_window=1)


# ── JWT Bearer ────────────────────────────────────────────────────────────────

bearer_scheme = HTTPBearer(auto_error=False)


class TokenData:
    """Parsed JWT claims."""
    def __init__(self, payload: dict):
        self.user_id: str = payload["sub"]
        self.roles: list[str] = payload.get("roles", [])
        self.token_type: str = payload.get("type", "access")
        self.exp: int = payload.get("exp", 0)
        self.raw: dict = payload


async def get_current_user_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer_scheme)],
) -> TokenData:
    """
    FastAPI dependency: decode and validate the Bearer JWT.
    Raises 401 if missing, invalid, expired, or blacklisted.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_token(credentials.credentials)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Expected an access token.",
        )

    jti = payload.get("jti") or credentials.credentials[-16:]
    if await is_token_blacklisted(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked.",
        )

    return TokenData(payload)


def require_roles(*required_roles: str):
    """
    FastAPI dependency factory: require the current user to have at least
    one of the specified roles.

    Usage:
        @router.get("/admin", dependencies=[Depends(require_roles("admin", "superadmin"))])
    """
    async def checker(
        token: Annotated[TokenData, Depends(get_current_user_token)],
    ) -> TokenData:
        if not any(role in token.roles for role in required_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required: {required_roles}",
            )
        return token

    return checker


# ── Convenience Aliases ───────────────────────────────────────────────────────
CurrentUser = Annotated[TokenData, Depends(get_current_user_token)]
AdminUser = Annotated[TokenData, Depends(require_roles("admin", "superadmin"))]
