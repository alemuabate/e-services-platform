"""
Identity Service — API Router (all versions)
"""
from fastapi import APIRouter

from app.api.v1 import auth, users, roles
from app.api.v1 import fayda, pki, signature, trust

router = APIRouter()

# ── v1 Routers ────────────────────────────────────────────────────────────────
router.include_router(auth.router,      prefix="/api/v1/auth",      tags=["Authentication"])
router.include_router(users.router,     prefix="/api/v1/users",     tags=["Users"])
router.include_router(roles.router,     prefix="/api/v1/roles",     tags=["Roles & Permissions"])
router.include_router(fayda.router,     prefix="/api/v1/fayda",     tags=["Fayda / eID"])
router.include_router(pki.router,       prefix="/api/v1/pki",       tags=["PKI"])
router.include_router(signature.router, prefix="/api/v1/signature",  tags=["Digital Signature"])
router.include_router(trust.router,     prefix="/api/v1/trust",     tags=["Trust Service"])
