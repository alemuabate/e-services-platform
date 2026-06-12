"""
Identity Service — JWT Token Management
RS256-signed access + refresh token pair with Redis-backed blacklist.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger(__name__)

# ── Redis client (initialised at startup) ─────────────────────────────────────
_redis: Redis | None = None


def set_redis_client(client: Redis) -> None:
    global _redis
    _redis = client


def get_redis_client() -> Redis:
    if _redis is None:
        raise RuntimeError("Redis client not initialised. Call set_redis_client() at startup.")
    return _redis


# ── Token Creation ────────────────────────────────────────────────────────────

def create_access_token(
    subject: str,
    roles: list[str] | None = None,
    extra_claims: dict | None = None,
) -> str:
    """
    Create a short-lived RS256-signed JWT access token.

    Args:
        subject: User UUID as string
        roles: List of role names
        extra_claims: Additional claims to embed
    """
    now = datetime.now(tz=timezone.utc)
    expire = now + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)

    payload = {
        "sub": subject,
        "iat": now,
        "exp": expire,
        "type": "access",
        "roles": roles or [],
        **(extra_claims or {}),
    }

    return jwt.encode(
        payload,
        settings.JWT_PRIVATE_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def create_refresh_token(subject: str) -> str:
    """
    Create a long-lived refresh token.
    """
    now = datetime.now(tz=timezone.utc)
    expire = now + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS)

    payload = {
        "sub": subject,
        "iat": now,
        "exp": expire,
        "type": "refresh",
    }

    return jwt.encode(
        payload,
        settings.JWT_PRIVATE_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_token(token: str) -> dict:
    """
    Decode and verify a JWT token.

    Raises:
        JWTError: If the token is invalid or expired
    """
    return jwt.decode(
        token,
        settings.JWT_PUBLIC_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )


# ── Token Blacklist (Redis) ────────────────────────────────────────────────────

BLACKLIST_PREFIX = "token:blacklisted:"


async def blacklist_token(jti: str, expires_in: int | None = None) -> None:
    """Add a token JTI to the Redis blacklist."""
    redis = get_redis_client()
    ttl = expires_in or settings.REDIS_TOKEN_BLACKLIST_TTL
    await redis.set(f"{BLACKLIST_PREFIX}{jti}", "1", ex=ttl)


async def is_token_blacklisted(jti: str) -> bool:
    """Check whether a token JTI has been blacklisted."""
    redis = get_redis_client()
    return bool(await redis.exists(f"{BLACKLIST_PREFIX}{jti}"))


# ── Token Pair Helper ─────────────────────────────────────────────────────────

def create_token_pair(
    user_id: str,
    roles: list[str] | None = None,
) -> tuple[str, str]:
    """
    Create an (access_token, refresh_token) pair.
    """
    access = create_access_token(subject=user_id, roles=roles)
    refresh = create_refresh_token(subject=user_id)
    return access, refresh
