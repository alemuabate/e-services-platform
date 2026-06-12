import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.application import Application, ApplicationHistory
from app.fsm.machine import WorkflowTransitionValidator, ApplicationStatus
from app.schemas.application import (
    ApplicationCreate, ApplicationRead, ApplicationUpdate,
    ApplicationTransitionRequest, ApplicationReviewRequest
)
from shared.libs.schemas import PaginatedResponse, PaginationMeta

router = APIRouter()


@router.post("/", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
async def create_application(
    payload: ApplicationCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    user_id: UUID = Query(...),  # In real production, this is decoded from JWT via API Gateway
):
    application = Application(
        user_id=user_id,
        service_id=payload.service_id,
        service_name=payload.service_name,
        status=ApplicationStatus.DRAFT,
        applicant_data=payload.applicant_data,
        attachments=payload.attachments
    )
    db.add(application)
    await db.flush()

    # Log initial draft state
    history = ApplicationHistory(
        application_id=application.id,
        from_status="NONE",
        to_status=ApplicationStatus.DRAFT,
        notes="Application draft created"
    )
    db.add(history)
    await db.commit()

    # Fetch with relations loaded
    stmt = select(Application).where(Application.id == application.id).options(selectinload(Application.history))
    return await db.scalar(stmt)


@router.get("/", response_model=PaginatedResponse[ApplicationRead])
async def list_applications(
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user_id: UUID | None = Query(None),
    status_filter: ApplicationStatus | None = Query(None, alias="status"),
    service_id: UUID | None = Query(None),
):
    query = select(Application).options(selectinload(Application.history))

    if user_id:
        query = query.where(Application.user_id == user_id)
    if status_filter:
        query = query.where(Application.status == status_filter.value)
    if service_id:
        query = query.where(Application.service_id == service_id)

    query = query.order_by(Application.created_at.desc())

    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    offset = (page - 1) * page_size
    results = await db.scalars(query.offset(offset).limit(page_size))
    data = results.all()

    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    return PaginatedResponse(
        success=True,
        message="Applications retrieved successfully",
        data=[ApplicationRead.model_validate(app) for app in data],
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages
        )
    )


@router.get("/{application_id}", response_model=ApplicationRead)
async def get_application(
    application_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    stmt = select(Application).where(Application.id == application_id).options(selectinload(Application.history))
    application = await db.scalar(stmt)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    return application


@router.patch("/{application_id}", response_model=ApplicationRead)
async def update_application(
    application_id: UUID,
    payload: ApplicationUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    stmt = select(Application).where(Application.id == application_id).options(selectinload(Application.history))
    application = await db.scalar(stmt)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    if application.status not in (ApplicationStatus.DRAFT, ApplicationStatus.INFO_REQUIRED):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot update application in {application.status} status. Only DRAFT or INFO_REQUIRED allowed."
        )

    if payload.applicant_data is not None:
        application.applicant_data = payload.applicant_data
    if payload.attachments is not None:
        application.attachments = payload.attachments

    await db.commit()
    await db.refresh(application)
    return application


@router.post("/{application_id}/submit", response_model=ApplicationRead)
async def submit_application(
    application_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    stmt = select(Application).where(Application.id == application_id).options(selectinload(Application.history))
    application = await db.scalar(stmt)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    old_status = application.status
    if not WorkflowTransitionValidator.can_transition(old_status, ApplicationStatus.SUBMITTED):
        raise HTTPException(status_code=400, detail=f"Cannot transition from {old_status} to SUBMITTED")

    application.status = ApplicationStatus.SUBMITTED
    application.submitted_at = datetime.now(tz=timezone.utc)
    # Default SLA of 72 hours
    application.sla_due_at = application.submitted_at + timedelta(hours=72)

    history = ApplicationHistory(
        application_id=application.id,
        from_status=old_status,
        to_status=ApplicationStatus.SUBMITTED,
        notes="Citizen submitted application"
    )
    db.add(history)
    await db.commit()
    await db.refresh(application)

    # Publish notification/audit events in production here
    return application


@router.post("/{application_id}/transition", response_model=ApplicationRead)
async def transition_application(
    application_id: UUID,
    payload: ApplicationTransitionRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    reviewer_id: UUID | None = Query(None),
):
    stmt = select(Application).where(Application.id == application_id).options(selectinload(Application.history))
    application = await db.scalar(stmt)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    old_status = application.status
    new_status = payload.to_status

    if not WorkflowTransitionValidator.can_transition(old_status, new_status):
        raise HTTPException(status_code=400, detail=f"Cannot transition from {old_status} to {new_status}")

    application.status = new_status
    if new_status in (ApplicationStatus.APPROVED, ApplicationStatus.REJECTED):
        application.reviewed_at = datetime.now(tz=timezone.utc)
        application.reviewer_id = reviewer_id
        application.reviewer_notes = payload.notes

    history = ApplicationHistory(
        application_id=application.id,
        from_status=old_status,
        to_status=new_status,
        notes=payload.notes or f"Transitioned from {old_status} to {new_status}",
        action_by=reviewer_id
    )
    db.add(history)
    await db.commit()
    await db.refresh(application)
    return application
