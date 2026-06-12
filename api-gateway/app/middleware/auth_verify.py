"""JWT forward-auth verification for the API gateway."""
from __future__ import annotations
from jose import JWTError, jwt
from app.core.config import settings


async def verify_bearer_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.JWT_PUBLIC_KEY, algorithms=[settings.JWT_ALGORITHM])
        if payload.get("type") != "access":
            return {"valid": False, "error": "Not an access token"}
        return {"valid": True, "user_id": payload["sub"], "roles": payload.get("roles", [])}
    except JWTError as e:
        return {"valid": False, "error": str(e)}
