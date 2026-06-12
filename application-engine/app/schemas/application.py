from datetime import datetime
from uuid import UUID
from typing import Any
from pydantic import BaseModel, ConfigDict, Field
from app.fsm.machine import ApplicationStatus


class ApplicationCreate(BaseModel):
    service_id: UUID
    service_name: str
    applicant_data: dict[str, Any] = Field(default_factory=dict)
    attachments: list[str] = Field(default_factory=list)


class ApplicationUpdate(BaseModel):
    applicant_data: dict[str, Any] | None = None
    attachments: list[str] | None = None


class ApplicationTransitionRequest(BaseModel):
    to_status: ApplicationStatus
    notes: str | None = None


class ApplicationReviewRequest(BaseModel):
    approved: bool
    notes: str | None = None


class ApplicationHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_status: str
    to_status: str
    action_by: UUID | None = None
    notes: str | None = None
    timestamp: datetime


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    service_id: UUID
    service_name: str
    status: str
    applicant_data: dict[str, Any]
    attachments: list[str]
    submitted_at: datetime | None = None
    reviewed_at: datetime | None = None
    reviewer_id: UUID | None = None
    reviewer_notes: str | None = None
    sla_due_at: datetime | None = None
    history: list[ApplicationHistoryRead] = []
