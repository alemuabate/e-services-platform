from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


# ---- Category ----

class CategoryBase(BaseModel):
    name: str = Field(..., max_length=100)
    description: str | None = None


class CategoryCreate(CategoryBase):
    pass


class CategoryRead(CategoryBase):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


# ---- Requirement ----

class RequirementBase(BaseModel):
    name: str = Field(..., max_length=150)
    description: str | None = None
    is_mandatory: bool = True
    document_type: str = "PDF"


class RequirementCreate(RequirementBase):
    pass


class RequirementRead(RequirementBase):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    service_id: UUID


# ---- Fee ----

class FeeBase(BaseModel):
    name: str = Field(..., max_length=100)
    amount: float
    currency: str = "ETB"


class FeeCreate(FeeBase):
    pass


class FeeRead(FeeBase):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    service_id: UUID


# ---- GovService ----

class GovServiceBase(BaseModel):
    name: str = Field(..., max_length=150)
    code: str = Field(..., max_length=50)
    description: str
    sla_hours: int = 72
    is_active: bool = True


class GovServiceCreate(GovServiceBase):
    category_id: UUID
    requirements: list[RequirementCreate] = []
    fees: list[FeeCreate] = []


class GovServiceUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    sla_hours: int | None = None
    is_active: bool | None = None


class GovServiceRead(GovServiceBase):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    category_id: UUID
    category: CategoryRead
    requirements: list[RequirementRead] = []
    fees: list[FeeRead] = []
