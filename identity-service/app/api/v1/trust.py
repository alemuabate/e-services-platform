"""
Identity Service — Trust Service API Endpoints (v1)
"""
from fastapi import APIRouter
from pydantic import BaseModel

from app.services.trust.trust_service import trust_service

router = APIRouter()


class TimestampRequest(BaseModel):
    data_b64: str  # base64-encoded data to timestamp
    tsa_url: str | None = None


class TrustChainRequest(BaseModel):
    certificate_pem: str
    trusted_ca_pems: list[str] | None = None


@router.post("/timestamp")
async def request_timestamp(payload: TimestampRequest):
    """Request an RFC 3161 timestamp token for the given data."""
    import base64
    data = base64.b64decode(payload.data_b64)
    result = await trust_service.get_timestamp(data, payload.tsa_url)
    return {"success": True, "data": result}


@router.post("/validate-chain")
async def validate_trust_chain(payload: TrustChainRequest):
    """Validate a certificate's trust chain."""
    result = trust_service.validate_trust_chain(
        payload.certificate_pem,
        payload.trusted_ca_pems,
    )
    return {"success": True, "data": result}


@router.get("/roots")
async def get_trusted_roots():
    """Get the list of trusted Root CA certificates in use."""
    return {"success": True, "data": trust_service.get_trusted_roots()}
