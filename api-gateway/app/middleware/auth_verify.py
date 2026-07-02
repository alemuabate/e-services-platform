"""
JWT token verification for forward-auth middleware.
Validates JWT tokens and checks for revocation.
"""
import logging
from typing import Dict, Any

from redis.asyncio import Redis

logger = logging.getLogger(__name__)

# Global Redis client (set during app startup)
_redis_client: Redis | None = None


def set_redis_client(redis: Redis):
    """Set the Redis client for token revocation checks."""
    global _redis_client
    _redis_client = redis


async def verify_bearer_token(token: str) -> Dict[str, Any]:
    """
    Verify JWT bearer token and check if it's been revoked.
    
    Returns:
        {
            "valid": bool,
            "error": str (if invalid),
            "user_id": str,
            "roles": list,
        }
    """
    try:
        # Check token revocation in Redis
        if _redis_client:
            is_revoked = await _redis_client.exists(f"revoked_token:{token}")
            if is_revoked:
                logger.warning("Attempt to use revoked token")
                return {"valid": False, "error": "Token has been revoked"}

        # TODO: Implement JWT decode with identity-service public key
        # from jose import jwt
        # from app.core.config import settings
        # try:
        #     payload = jwt.decode(
        #         token,
        #         settings.JWT_PUBLIC_KEY,
        #         algorithms=[settings.JWT_ALGORITHM]
        #     )
        #     user_id = payload.get("sub")
        #     roles = payload.get("roles", [])
        #     return {
        #         "valid": True,
        #         "user_id": user_id,
        #         "roles": roles,
        #     }
        # except jwt.ExpiredSignatureError:
        #     return {"valid": False, "error": "Token expired"}
        # except jwt.JWTError as e:
        #     logger.error(f"JWT verification failed: {e}")
        #     return {"valid": False, "error": "Invalid token"}

        # Placeholder for now
        return {
            "valid": False,
            "error": "JWT verification not yet implemented",
        }

    except Exception as e:
        logger.exception(f"Token verification error: {e}")
        return {"valid": False, "error": "Token verification failed"}
