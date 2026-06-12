"""
Shared Pydantic response schemas for consistent API responses
across all E-Services Platform microservices.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class BaseResponse(BaseModel):
    """Standard API response envelope."""
    model_config = ConfigDict(from_attributes=True)

    success: bool = True
    message: str = "OK"


class DataResponse(BaseResponse, Generic[T]):
    """Single-item response with typed data payload."""
    data: T


class PaginationMeta(BaseModel):
    """Pagination metadata."""
    page: int
    page_size: int
    total: int
    total_pages: int


class PaginatedResponse(BaseResponse, Generic[T]):
    """List response with pagination metadata."""
    data: list[T]
    meta: PaginationMeta


class ErrorDetail(BaseModel):
    """Structured error detail."""
    code: str
    message: str
    field: str | None = None
    details: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    """Standard error response envelope."""
    success: bool = False
    error: ErrorDetail
    request_id: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class AuditEventSchema(BaseModel):
    """Schema for events published to the audit queue."""
    event_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    service: str
    actor_id: str | None = None
    actor_type: str = "user"  # user | system | service
    action: str               # e.g. "user.login", "application.approved"
    resource_type: str        # e.g. "User", "Application"
    resource_id: str | None = None
    old_value: dict[str, Any] | None = None
    new_value: dict[str, Any] | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    status: str = "success"   # success | failure
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
