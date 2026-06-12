from fastapi import APIRouter
from app.api.v1 import logs

router = APIRouter(prefix="/api/v1")
router.include_router(logs.router, prefix="/audit", tags=["Audit Logs"])
