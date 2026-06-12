"""
Identity Service — Auth Service (Production)
Handles: registration, login (with MFA), token refresh, logout, password operations.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.jwt import create_token_pair, decode_token
from app.core.security import (
    generate_totp_qr_svg,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    verify_password,
    verify_totp,
)
from app.models.role import Role, UserRole
from app.models.session import UserSession
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    MFASetupResponse,
    TokenResponse,
)

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Registration ──────────────────────────────────────────────────────────

    async def register(
        self,
        email: str,
        full_name: str,
        password: str,
        phone: str | None = None,
    ) -> User:
        """Register a new user. Raises ValueError on duplicate."""
        existing = await self.db.scalar(select(User).where(User.email == email))
        if existing:
            raise ValueError(f"A user with email '{email}' already exists.")

        user = User(
            email=email.lower().strip(),
            full_name=full_name,
            phone=phone,
            hashed_password=hash_password(password),
        )
        self.db.add(user)
        await self.db.flush()

        # Assign default 'citizen' role
        citizen_role = await self.db.scalar(select(Role).where(Role.name == "citizen"))
        if citizen_role:
            self.db.add(UserRole(user_id=user.id, role_id=citizen_role.id))

        await self.db.commit()
        await self.db.refresh(user)
        logger.info("Registered new user: %s", email)
        return user

    # ── Login ─────────────────────────────────────────────────────────────────

    async def authenticate(
        self, login_data: LoginRequest, ip_address: str | None = None
    ) -> TokenResponse:
        """
        Authenticate a user with email + password.
        If MFA is enabled, raises MFARequiredError.
        Returns a full token pair on success.
        """
        from app.core.exceptions import (
            AccountDisabledError,
            AccountLockedError,
            InvalidCredentialsError,
            MFARequiredError,
        )

        user = await self.db.scalar(
            select(User).where(User.email == login_data.email.lower(), User.is_deleted.is_(False))
        )

        if not user:
            raise InvalidCredentialsError()

        if not user.is_active:
            raise AccountDisabledError()

        # Check account lock
        if user.locked_until and datetime.now(tz=timezone.utc) < user.locked_until:
            raise AccountLockedError()

        if not verify_password(login_data.password, user.hashed_password):
            await self._handle_failed_login(user)
            raise InvalidCredentialsError()

        # Reset failed attempts on success
        await self._reset_failed_logins(user)

        if user.mfa_enabled:
            raise MFARequiredError(
                message="MFA code required.",
                details={"user_id": str(user.id), "mfa_pending": True},
            )

        return await self._issue_tokens(user, login_data.device_fingerprint, ip_address)

    async def authenticate_with_mfa(
        self,
        user_id: str,
        totp_code: str,
        device_fingerprint: str | None = None,
        ip_address: str | None = None,
    ) -> TokenResponse:
        """Complete login with TOTP MFA code."""
        from app.core.exceptions import MFAInvalidError, NotFoundError

        user = await self.db.get(User, UUID(user_id))
        if not user:
            raise NotFoundError("User not found.")

        if not verify_totp(user.mfa_secret, totp_code):
            raise MFAInvalidError()

        return await self._issue_tokens(user, device_fingerprint, ip_address)

    # ── Token Refresh ─────────────────────────────────────────────────────────

    async def refresh_tokens(self, refresh_token: str) -> TokenResponse:
        """Rotate the refresh token and return a new token pair."""
        from app.core.exceptions import TokenInvalidError

        try:
            payload = decode_token(refresh_token)
        except Exception:
            raise TokenInvalidError()

        if payload.get("type") != "refresh":
            raise TokenInvalidError()

        token_hash = UserSession.hash_token(refresh_token)
        session = await self.db.scalar(
            select(UserSession).where(
                UserSession.refresh_token_hash == token_hash,
                UserSession.is_active.is_(True),
            )
        )

        if not session or session.is_expired():
            raise TokenInvalidError()

        user = await self.db.get(User, session.user_id)
        if not user or not user.is_active:
            raise TokenInvalidError()

        # Revoke old session
        session.is_active = False
        session.revoked_at = datetime.now(tz=timezone.utc)

        return await self._issue_tokens(user, session.device_fingerprint, session.ip_address)

    # ── Logout ────────────────────────────────────────────────────────────────

    async def logout(
        self,
        user_id: str,
        refresh_token: str | None = None,
        logout_all: bool = False,
    ) -> None:
        """Revoke session(s)."""
        if logout_all:
            await self.db.execute(
                update(UserSession)
                .where(UserSession.user_id == UUID(user_id), UserSession.is_active.is_(True))
                .values(is_active=False, revoked_at=datetime.now(tz=timezone.utc))
            )
        elif refresh_token:
            token_hash = UserSession.hash_token(refresh_token)
            await self.db.execute(
                update(UserSession)
                .where(UserSession.refresh_token_hash == token_hash)
                .values(is_active=False, revoked_at=datetime.now(tz=timezone.utc))
            )
        await self.db.commit()

    # ── MFA Setup ─────────────────────────────────────────────────────────────

    async def setup_mfa(self, user_id: str) -> MFASetupResponse:
        """Generate a new TOTP secret and QR code for the user."""
        user = await self.db.get(User, UUID(user_id))
        if not user:
            from app.core.exceptions import NotFoundError
            raise NotFoundError("User not found.")

        secret = generate_totp_secret()
        user.mfa_secret = secret
        await self.db.commit()

        return MFASetupResponse(
            secret=secret,
            qr_svg=generate_totp_qr_svg(secret, user.email),
            totp_uri=get_totp_uri(secret, user.email),
        )

    async def confirm_mfa(self, user_id: str, code: str) -> None:
        """Enable MFA after verifying the first TOTP code."""
        from app.core.exceptions import MFAInvalidError, NotFoundError

        user = await self.db.get(User, UUID(user_id))
        if not user or not user.mfa_secret:
            raise NotFoundError("User not found or MFA not set up.")

        if not verify_totp(user.mfa_secret, code):
            raise MFAInvalidError()

        user.mfa_enabled = True
        await self.db.commit()

    async def disable_mfa(self, user_id: str, code: str) -> None:
        """Disable MFA after verifying the current TOTP code."""
        from app.core.exceptions import MFAInvalidError, NotFoundError

        user = await self.db.get(User, UUID(user_id))
        if not user:
            raise NotFoundError("User not found.")

        if not verify_totp(user.mfa_secret, code):
            raise MFAInvalidError()

        user.mfa_enabled = False
        user.mfa_secret = None
        await self.db.commit()

    # ── Private Helpers ───────────────────────────────────────────────────────

    async def _issue_tokens(
        self,
        user: User,
        device_fingerprint: str | None = None,
        ip_address: str | None = None,
    ) -> TokenResponse:
        """Create a token pair, persist a session, update last_login."""
        access_token, refresh_token = create_token_pair(
            user_id=str(user.id), roles=user.role_names
        )

        # Persist session
        session = UserSession(
            user_id=user.id,
            refresh_token_hash=UserSession.hash_token(refresh_token),
            device_fingerprint=device_fingerprint,
            ip_address=ip_address,
            expires_at=datetime.now(tz=timezone.utc)
            + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS),
        )
        self.db.add(session)

        user.last_login_at = datetime.now(tz=timezone.utc)
        await self.db.commit()

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    async def _handle_failed_login(self, user: User) -> None:
        user.failed_login_count += 1
        if user.failed_login_count >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
            user.locked_until = datetime.now(tz=timezone.utc) + timedelta(
                minutes=settings.ACCOUNT_LOCK_DURATION_MINUTES
            )
            logger.warning("Account locked: %s", user.email)
        await self.db.commit()

    async def _reset_failed_logins(self, user: User) -> None:
        user.failed_login_count = 0
        user.locked_until = None
        await self.db.commit()
