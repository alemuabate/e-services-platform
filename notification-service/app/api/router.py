from fastapi import APIRouter
from app.api.v1 import notifications

router = APIRouter(prefix="/api/v1")
router.include_router(notifications.router, prefix="/notifications", tags=["Notifications"])
