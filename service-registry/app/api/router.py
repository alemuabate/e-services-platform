from fastapi import APIRouter
from app.api.v1 import services

router = APIRouter(prefix="/api/v1")
router.include_router(services.router, prefix="/services", tags=["Services"])
