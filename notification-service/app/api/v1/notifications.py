import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.notification import NotificationTemplate, NotificationLog
from shared.libs.schemas import PaginatedResponse, PaginationMeta

router = APIRouter()


# ---- Schemas ----

class TemplateCreate(BaseModel):
    code: str = Field(..., max_length=50)
    subject: str | None = None
    body_template: str
    channel: str = "EMAIL"  # EMAIL | SMS | PUSH


class TemplateRead(BaseModel):
    id: uuid.UUID
    code: str
    subject: str | None
    body_template: str
    channel: str

    class Config:
        from_attributes = True


class DirectSendRequest(BaseModel):
    recipient: str
    channel: str
    template_code: str | None = None
    template_vars: dict[str, Any] = Field(default_factory=dict)
    subject: str | None = None
    body: str | None = None


class LogRead(BaseModel):
    id: uuid.UUID
    recipient: str
    channel: str
    subject: str | None
    body: str
    status: str
    error_message: str | None
    sent_at: Any

    class Config:
        from_attributes = True


# ---- Routes ----

@router.post("/templates", response_model=TemplateRead, status_code=status.HTTP_201_CREATED)
async def create_template(
    payload: TemplateCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    template = NotificationTemplate(
        code=payload.code,
        subject=payload.subject,
        body_template=payload.body_template,
        channel=payload.channel.upper()
    )
    db.add(template)
    try:
        await db.commit()
        await db.refresh(template)
    except Exception:
        await db.rollback()
        raise HTTPException(status_code=400, detail="Template code must be unique")
    return template


@router.get("/templates", response_model=list[TemplateRead])
async def list_templates(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.scalars(select(NotificationTemplate).order_by(NotificationTemplate.code))
    return result.all()


@router.post("/send", status_code=status.HTTP_202_ACCEPTED)
async def send_notification_async(
    payload: DirectSendRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Directly dispatch a notification. In production, this can also publish
    a message to the RabbitMQ exchange/queue for async consumption.
    """
    import aio_pika
    from app.core.config import settings

    try:
        connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
        async with connection:
            channel = await connection.channel()
            message_body = json_payload = json_payload = json_payload = {
                "recipient": payload.recipient,
                "channel": payload.channel.upper(),
                "template_code": payload.template_code,
                "template_vars": payload.template_vars,
                "subject": payload.subject,
                "body": payload.body
            }
            await channel.default_exchange.publish(
                aio_pika.Message(
                    body=json.dumps(message_body).encode(),
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT
                ),
                routing_key=settings.NOTIFICATION_QUEUE
            )
        return {"success": True, "message": "Notification queued successfully"}
    except Exception as e:
        # If RabbitMQ is down, fall back to synchronous write/dispatch log error
        raise HTTPException(
            status_code=503,
            detail=f"RabbitMQ messaging broker unavailable: {e}"
        )


@router.get("/logs", response_model=PaginatedResponse[LogRead])
async def list_logs(
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    recipient: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
):
    query = select(NotificationLog)
    if recipient:
        query = query.where(NotificationLog.recipient == recipient)
    if status_filter:
        query = query.where(NotificationLog.status == status_filter.upper())

    query = query.order_by(NotificationLog.created_at.desc() if hasattr(NotificationLog, "created_at") else NotificationLog.sent_at.desc())

    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    offset = (page - 1) * page_size
    results = await db.scalars(query.offset(offset).limit(page_size))
    data = results.all()

    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    return PaginatedResponse(
        success=True,
        message="Logs retrieved successfully",
        data=[LogRead.model_validate(log) for log in data],
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages
        )
    )

import json
