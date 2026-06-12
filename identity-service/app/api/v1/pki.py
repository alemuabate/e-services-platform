"""
Identity Service — PKI API Endpoints (v1)
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import AdminUser, CurrentUser
from app.services.pki.pki_service import pki_service

router = APIRouter()


@router.get("/root-ca")
async def get_root_ca():
    """Download the platform Root CA certificate (public endpoint)."""
    return {"certificate_pem": pki_service.get_root_ca_pem()}


@router.post("/issue-certificate")
async def issue_certificate(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    """Issue a personal X.509 certificate for the authenticated user."""
    from app.models.user import User

    user = await db.get(User, current_user.user_id)
    if not user:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="User not found.")

    result = pki_service.issue_certificate(
        user_id=str(user.id),
        email=user.email,
        full_name=user.full_name,
    )
    return {"success": True, "data": result}


@router.post("/verify-certificate")
async def verify_certificate(payload: dict):
    """Verify a certificate against the platform Root CA."""
    result = pki_service.verify_certificate(payload["certificate_pem"])
    return {"success": True, "data": result}
