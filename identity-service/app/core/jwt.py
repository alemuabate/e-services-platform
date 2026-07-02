"""
JWT token handling with revocation support via Redis blacklist.
Supports RS256 algorithm with key rotation.
"""
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Any, Optional

from jose import JWTError, jwt
from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger(__name__)

# Global Redis client (set during app startup)
_redis_client: Optional[Redis] = None


def set_redis_client(redis: Redis):
    """Set the Redis client for token revocation checks."""
    global _redis_client
    _redis_client = redis


def load_jwt_keys():
    """Load RSA keys for JWT signing/verification."""
    try:
        # Load private key for signing
        private_key_path = Path(settings.JWT_PRIVATE_KEY_PATH)
        if not private_key_path.exists():
            raise FileNotFoundError(f"Private key not found: {settings.JWT_PRIVATE_KEY_PATH}")
        
        with open(private_key_path, "r") as f:
            private_key = f.read()

        # Load public key for verification
        public_key_path = Path(settings.JWT_PUBLIC_KEY_PATH)
        if not public_key_path.exists():
            raise FileNotFoundError(f"Public key not found: {settings.JWT_PUBLIC_KEY_PATH}")
        
        with open(public_key_path, "r") as f:
            public_key = f.read()

        return private_key, public_key
    except Exception as e:
        logger.error(f"Failed to load JWT keys: {e}")
        raise


def create_access_token(
    subject: str,
    roles: list = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Create a JWT access token.
    
    Args:
        subject: User ID or subject claim
        roles: List of user roles
        expires_delta: Token expiration time (defaults to JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    
    Returns:
        Encoded JWT token
    """
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)

    now = datetime.now(timezone.utc)
    expire = now + expires_delta

    to_encode = {
        "sub": subject,
        "roles": roles or [],
        "iat": now,
        "exp": expire,
        "type": "access",
    }

    private_key, _ = load_jwt_keys()
    encoded_jwt = jwt.encode(
        to_encode,
        private_key,
        algorithm=settings.JWT_ALGORITHM,
    )

    logger.info(f"Access token created for user: {subject}")
    return encoded_jwt


def create_refresh_token(subject: str) -> str:
    """
    Create a JWT refresh token with longer expiration.
    
    Args:
        subject: User ID
    
    Returns:
        Encoded refresh JWT token
    """
    expires_delta = timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS)
    now = datetime.now(timezone.utc)
    expire = now + expires_delta

    to_encode = {
        "sub": subject,
        "iat": now,
        "exp": expire,
        "type": "refresh",
    }

    private_key, _ = load_jwt_keys()
    encoded_jwt = jwt.encode(
        to_encode,
        private_key,
        algorithm=settings.JWT_ALGORITHM,
    )

    logger.info(f"Refresh token created for user: {subject}")
    return encoded_jwt


async def verify_token(token: str) -> Dict[str, Any]:
    """
    Verify a JWT token and check if it's been revoked.
    
    Returns:
        {
            "valid": bool,
            "payload": dict (if valid),
            "error": str (if invalid),
        }
    """
    try:
        # Check if token has been revoked
        if _redis_client:
            is_revoked = await _redis_client.exists(f"revoked_token:{token}")
            if is_revoked:
                logger.warning("Attempt to use revoked token")
                return {"valid": False, "error": "Token has been revoked"}

        # Decode and verify token
        _, public_key = load_jwt_keys()
        payload = jwt.decode(
            token,
            public_key,
            algorithms=[settings.JWT_ALGORITHM],
        )

        return {"valid": True, "payload": payload}

    except jwt.ExpiredSignatureError:
        logger.warning("Token has expired")
        return {"valid": False, "error": "Token has expired"}
    except jwt.JWTError as e:
        logger.error(f"JWT verification failed: {e}")
        return {"valid": False, "error": "Invalid token"}
    except Exception as e:
        logger.exception(f"Token verification error: {e}")
        return {"valid": False, "error": "Token verification failed"}


async def revoke_token(token: str) -> bool:
    """
    Add a token to the revocation blacklist.
    
    Args:
        token: JWT token to revoke
    
    Returns:
        True if successfully revoked
    """
    if not _redis_client:
        logger.error("Redis client not available for token revocation")
        return False

    try:
        # Decode to get expiration time
        _, public_key = load_jwt_keys()
        payload = jwt.decode(
            token,
            public_key,
            algorithms=[settings.JWT_ALGORITHM],
        )

        exp_timestamp = payload.get("exp")
        if not exp_timestamp:
            logger.error("Token missing expiration claim")
            return False

        # Calculate TTL (remaining time until expiration)
        now_timestamp = int(datetime.now(timezone.utc).timestamp())
        ttl = max(1, exp_timestamp - now_timestamp)

        # Add to Redis blacklist with TTL matching token expiration
        await _redis_client.setex(f"revoked_token:{token}", ttl, "1")
        logger.info(f"Token revoked (TTL: {ttl}s)")
        return True

    except Exception as e:
        logger.exception(f"Failed to revoke token: {e}")
        return False
