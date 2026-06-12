from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.audit_log import AuditLog
from app.schemas.audit_log import AuditLogRead
from shared.libs.schemas import PaginatedResponse, PaginationMeta

router = APIRouter()


@router.get("/", response_model=PaginatedResponse[AuditLogRead])
async def list_audit_logs(
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    service: str | None = Query(None),
    actor_id: str | None = Query(None),
    action: str | None = Query(None),
    resource_type: str | None = Query(None),
    resource_id: str | None = Query(None),
    status: str | None = Query(None),
    start_time: datetime | None = Query(None),
    end_time: datetime | None = Query(None),
):
    """
    Search and filter audit logs with pagination.
    """
    query = select(AuditLog)

    if service:
        query = query.where(AuditLog.service == service)
    if actor_id:
        query = query.where(AuditLog.actor_id == actor_id)
    if action:
        query = query.where(AuditLog.action == action)
    if resource_type:
        query = query.where(AuditLog.resource_type == resource_type)
    if resource_id:
        query = query.where(AuditLog.resource_id == resource_id)
    if status:
        query = query.where(AuditLog.status == status)
    if start_time:
        query = query.where(AuditLog.timestamp >= start_time)
    if end_time:
        query = query.where(AuditLog.timestamp <= end_time)

    # Sort descending
    query = query.order_by(AuditLog.timestamp.desc())

    # Count total
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    
    # Paginate
    offset = (page - 1) * page_size
    results = await db.scalars(query.offset(offset).limit(page_size))
    data = [AuditLogRead.model_validate(log) for log in results.all()]

    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    return PaginatedResponse(
        success=True,
        message="Audit logs retrieved successfully",
        data=data,
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages
        )
    )


@router.get("/{log_id}", response_model=AuditLogRead)
async def get_audit_log(
    log_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Retrieve a specific audit log by its UUID.
    """
    from fastapi import HTTPException
    log = await db.get(AuditLog, log_id)
    if not log:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit log not found")
    return AuditLogRead.model_validate(log)
