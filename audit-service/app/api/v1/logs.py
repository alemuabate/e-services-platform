"""
Audit Service — Logs API Router
Search, filter, and export audit logs.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.audit_log import AuditLog

router = APIRouter(prefix="/api/v1/audit", tags=["Audit Logs"])


@router.get("/logs")
async def list_logs(
    db: Annotated[AsyncSession, Depends(get_db)],
    service: str | None = Query(None),
    actor_id: str | None = Query(None),
    action: str | None = Query(None),
    resource_type: str | None = Query(None),
    resource_id: str | None = Query(None),
    status: str | None = Query(None),
    from_dt: datetime | None = Query(None, alias="from"),
    to_dt: datetime | None = Query(None, alias="to"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """Search and filter audit logs with full pagination."""
    q = select(AuditLog).order_by(AuditLog.timestamp.desc())

    if service:
        q = q.where(AuditLog.service == service)
    if actor_id:
        q = q.where(AuditLog.actor_id == actor_id)
    if action:
        q = q.where(AuditLog.action.ilike(f"%{action}%"))
    if resource_type:
        q = q.where(AuditLog.resource_type == resource_type)
    if resource_id:
        q = q.where(AuditLog.resource_id == resource_id)
    if status:
        q = q.where(AuditLog.status == status)
    if from_dt:
        q = q.where(AuditLog.timestamp >= from_dt)
    if to_dt:
        q = q.where(AuditLog.timestamp <= to_dt)

    total = await db.scalar(select(func.count()).select_from(q.subquery()))
    logs = await db.scalars(q.offset((page - 1) * page_size).limit(page_size))

    return {
        "success": True,
        "data": [_log_to_dict(log) for log in logs],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (total + page_size - 1) // page_size,
        },
    }


@router.get("/logs/{log_id}")
async def get_log(log_id: uuid.UUID, db: Annotated[AsyncSession, Depends(get_db)]):
    """Get a single audit log entry by ID."""
    from fastapi import HTTPException
    log = await db.get(AuditLog, log_id)
    if not log:
        raise HTTPException(status_code=404, detail="Audit log not found.")
    return {"success": True, "data": _log_to_dict(log)}


@router.get("/stats")
async def audit_stats(db: Annotated[AsyncSession, Depends(get_db)]):
    """Summary statistics: counts by service, action, and status."""
    from sqlalchemy import text
    result = await db.execute(text("""
        SELECT service, status, COUNT(*) as count
        FROM audit_logs
        WHERE timestamp > NOW() - INTERVAL '7 days'
        GROUP BY service, status
        ORDER BY count DESC
        LIMIT 50
    """))
    rows = result.fetchall()
    return {"success": True, "data": [{"service": r[0], "status": r[1], "count": r[2]} for r in rows]}


def _log_to_dict(log: AuditLog) -> dict:
    return {
        "id": str(log.id),
        "service": log.service,
        "actor_id": log.actor_id,
        "actor_type": log.actor_type,
        "action": log.action,
        "resource_type": log.resource_type,
        "resource_id": log.resource_id,
        "status": log.status,
        "ip_address": log.ip_address,
        "timestamp": log.timestamp.isoformat() if log.timestamp else None,
        "old_value": log.old_value,
        "new_value": log.new_value,
        "metadata": log.metadata_,
    }
