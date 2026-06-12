import uuid
from typing import Any
from sqlalchemy import String, Text, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from shared.libs.base_model import Base


class ServiceCategory(Base):
    __tablename__ = "service_categories"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    services: Mapped[list["GovService"]] = relationship(
        "GovService", back_populates="category", cascade="all, delete-orphan"
    )


class GovService(Base):
    __tablename__ = "gov_services"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("service_categories.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)  # e.g., "PASSPORT-NEW"
    description: Mapped[str] = mapped_column(Text, nullable=False)
    sla_hours: Mapped[int] = mapped_column(default=72, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    category: Mapped[ServiceCategory] = relationship("ServiceCategory", back_populates="services")
    requirements: Mapped[list["ServiceRequirement"]] = relationship(
        "ServiceRequirement", back_populates="service", cascade="all, delete-orphan"
    )
    fees: Mapped[list["ServiceFee"]] = relationship(
        "ServiceFee", back_populates="service", cascade="all, delete-orphan"
    )


class ServiceRequirement(Base):
    __tablename__ = "service_requirements"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    service_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("gov_services.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)  # e.g., "Birth Certificate Copy"
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_mandatory: Mapped[bool] = mapped_column(default=True, nullable=False)
    document_type: Mapped[str] = mapped_column(String(50), default="PDF", nullable=False)  # PDF, JPEG, etc.

    service: Mapped[GovService] = relationship("GovService", back_populates="requirements")


class ServiceFee(Base):
    __tablename__ = "service_fees"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    service_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("gov_services.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g., "Standard Processing Fee"
    amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="ETB", nullable=False)

    service: Mapped[GovService] = relationship("GovService", back_populates="fees")
