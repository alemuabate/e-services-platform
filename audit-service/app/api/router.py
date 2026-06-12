from fastapi import APIRouter
from app.api.v1.logs import router as logs_router

router = APIRouter()
router.include_router(logs_router)
