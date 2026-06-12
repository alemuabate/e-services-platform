"""
Identity Service — Digital Signature API Endpoints (v1)
"""
from fastapi import APIRouter, File, UploadFile
from pydantic import BaseModel

from app.core.security import CurrentUser
from app.services.signature.signature_service import signature_service

router = APIRouter()


class SignRequest(BaseModel):
    data_b64: str   # base64-encoded data to sign
    private_key_pem: str
    algorithm: str = "rsa-pss"  # "rsa-pss" | "ecdsa"


class VerifyRequest(BaseModel):
    data_b64: str
    signature: str
    public_key_pem: str
    algorithm: str = "rsa-pss"


@router.post("/sign")
async def sign_data(payload: SignRequest, current_user: CurrentUser):
    """Sign binary data with the provided private key."""
    import base64
    data = base64.b64decode(payload.data_b64)
    result = signature_service.sign_document(data, payload.private_key_pem, payload.algorithm)
    return {"success": True, "data": result}


@router.post("/verify")
async def verify_signature(payload: VerifyRequest):
    """Verify a digital signature against the provided public key."""
    import base64
    data = base64.b64decode(payload.data_b64)
    result = signature_service.verify_document(
        data, payload.signature, payload.public_key_pem, payload.algorithm
    )
    return {"success": True, "data": result}


@router.post("/sign-pdf")
async def sign_pdf(
    current_user: CurrentUser,
    pdf: UploadFile = File(...),
    certificate_pem: str = "",
    private_key_pem: str = "",
):
    """Apply a PAdES digital signature to a PDF document."""
    from fastapi.responses import Response

    pdf_bytes = await pdf.read()
    signed = signature_service.sign_pdf(
        pdf_bytes=pdf_bytes,
        certificate_pem=certificate_pem,
        private_key_pem=private_key_pem,
    )
    return Response(content=signed, media_type="application/pdf")
