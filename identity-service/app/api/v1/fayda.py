"""
Identity Service — Fayda/eID API Endpoints (v1)
"""
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import CurrentUser
from app.services.fayda.fayda_service import FaydaService

router = APIRouter()


@router.get("/login")
async def fayda_login():
    """
    Initiate Fayda OIDC authentication.
    Returns the authorization URL to redirect the citizen to.
    """
    svc = FaydaService()
    auth_url, state, verifier = await svc.get_authorization_url()
    # In production: store state+verifier in Redis keyed by state for the callback
    return {"authorization_url": auth_url, "state": state}


@router.get("/callback")
async def fayda_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """
    Handle the Fayda OIDC callback. Exchange code for tokens and fetch user claims.
    In production: retrieve code_verifier from Redis using state.
    """
    svc = FaydaService()
    # TODO: retrieve verifier from Redis using state
    code_verifier = "placeholder_retrieve_from_redis"
    tokens = await svc.exchange_code_for_token(code, code_verifier)
    userinfo = await svc.get_userinfo(tokens["access_token"])
    return {"success": True, "userinfo": userinfo}


@router.post("/verify-national-id")
async def verify_national_id(
    payload: dict,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """Verify and link a Fayda National ID to the current user's account."""
    from app.models.user import User
    from datetime import datetime, timezone

    svc = FaydaService()
    result = await svc.verify_national_id(
        national_id=payload["national_id"],
        full_name=payload.get("full_name", ""),
    )

    if result.get("verified"):
        user = await db.get(User, current_user.user_id)
        user.fayda_national_id = payload["national_id"]
        user.fayda_verified = True
        user.fayda_verified_at = datetime.now(tz=timezone.utc)
        await db.commit()

    return result
