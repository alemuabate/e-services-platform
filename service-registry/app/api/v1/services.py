from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.service import GovService, ServiceCategory, ServiceRequirement, ServiceFee
from app.schemas.service import (
    CategoryCreate, CategoryRead,
    GovServiceCreate, GovServiceRead, GovServiceUpdate,
    RequirementCreate, FeeCreate
)
from app.services.search_service import search_service
from shared.libs.schemas import BaseResponse, PaginatedResponse, PaginationMeta

router = APIRouter()


# ── Categories ────────────────────────────────────────────────────────────────

@router.post("/categories", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    category = ServiceCategory(name=payload.name, description=payload.description)
    db.add(category)
    try:
        await db.commit()
        await db.refresh(category)
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail="Category name must be unique")
    return category


@router.get("/categories", response_model=list[CategoryRead])
async def list_categories(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.scalars(select(ServiceCategory).order_by(ServiceCategory.name))
    return result.all()


# ── Services ──────────────────────────────────────────────────────────────────

@router.post("/", response_model=GovServiceRead, status_code=status.HTTP_201_CREATED)
async def create_service(
    payload: GovServiceCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    # Verify category
    category = await db.get(ServiceCategory, payload.category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    gov_service = GovService(
        category_id=payload.category_id,
        name=payload.name,
        code=payload.code,
        description=payload.description,
        sla_hours=payload.sla_hours,
        is_active=payload.is_active,
    )
    db.add(gov_service)
    await db.flush()  # Populate gov_service.id

    # Add requirements
    for req in payload.requirements:
        db.add(ServiceRequirement(
            service_id=gov_service.id,
            name=req.name,
            description=req.description,
            is_mandatory=req.is_mandatory,
            document_type=req.document_type
        ))

    # Add fees
    for fee in payload.fees:
        db.add(ServiceFee(
            service_id=gov_service.id,
            name=fee.name,
            amount=fee.amount,
            currency=fee.currency
        ))

    await db.commit()
    
    # Retrieve fully loaded service
    stmt = (
        select(GovService)
        .where(GovService.id == gov_service.id)
        .options(
            selectinload(GovService.category),
            selectinload(GovService.requirements),
            selectinload(GovService.fees)
        )
    )
    full_service = await db.scalar(stmt)

    # Index in Elasticsearch
    doc = {
        "name": full_service.name,
        "description": full_service.description,
        "category_name": category.name,
        "code": full_service.code,
        "is_active": full_service.is_active
    }
    await search_service.index_service(str(full_service.id), doc)

    return full_service


@router.get("/", response_model=PaginatedResponse[GovServiceRead])
async def list_services(
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    category_id: UUID | None = Query(None),
):
    # Select statement with loaded relations
    base_query = (
        select(GovService)
        .options(
            selectinload(GovService.category),
            selectinload(GovService.requirements),
            selectinload(GovService.fees)
        )
    )

    if search:
        # Full-text search via Elasticsearch
        matching_ids = await search_service.search_services(search)
        if not matching_ids:
            return PaginatedResponse(
                success=True,
                message="No services found matching search query",
                data=[],
                meta=PaginationMeta(page=page, page_size=page_size, total=0, total_pages=0)
            )
        base_query = base_query.where(GovService.id.in_([UUID(id_str) for id_str in matching_ids]))
    
    if category_id:
        base_query = base_query.where(GovService.category_id == category_id)

    # Sort
    base_query = base_query.order_by(GovService.name)

    # Pagination count
    total = await db.scalar(select(func.count()).select_from(base_query.subquery()))

    # Load results
    offset = (page - 1) * page_size
    results = await db.scalars(base_query.offset(offset).limit(page_size))
    data = results.all()

    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    return PaginatedResponse(
        success=True,
        message="Services retrieved successfully",
        data=[GovServiceRead.model_validate(s) for s in data],
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages
        )
    )


@router.get("/{service_id}", response_model=GovServiceRead)
async def get_service(
    service_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    stmt = (
        select(GovService)
        .where(GovService.id == service_id)
        .options(
            selectinload(GovService.category),
            selectinload(GovService.requirements),
            selectinload(GovService.fees)
        )
    )
    gov_service = await db.scalar(stmt)
    if not gov_service:
        raise HTTPException(status_code=404, detail="Service not found")
    return gov_service


@router.patch("/{service_id}", response_model=GovServiceRead)
async def update_service(
    service_id: UUID,
    payload: GovServiceUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    stmt = (
        select(GovService)
        .where(GovService.id == service_id)
        .options(
            selectinload(GovService.category),
            selectinload(GovService.requirements),
            selectinload(GovService.fees)
        )
    )
    gov_service = await db.scalar(stmt)
    if not gov_service:
        raise HTTPException(status_code=404, detail="Service not found")

    if payload.name is not None:
        gov_service.name = payload.name
    if payload.description is not None:
        gov_service.description = payload.description
    if payload.sla_hours is not None:
        gov_service.sla_hours = payload.sla_hours
    if payload.is_active is not None:
        gov_service.is_active = payload.is_active

    await db.commit()
    await db.refresh(gov_service)

    # Update Elasticsearch
    doc = {
        "name": gov_service.name,
        "description": gov_service.description,
        "category_name": gov_service.category.name,
        "code": gov_service.code,
        "is_active": gov_service.is_active
    }
    await search_service.index_service(str(gov_service.id), doc)

    return gov_service


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_service(
    service_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    gov_service = await db.get(GovService, service_id)
    if not gov_service:
        raise HTTPException(status_code=404, detail="Service not found")

    await db.delete(gov_service)
    await db.commit()

    # Remove from Elasticsearch
    await search_service.delete_service(str(service_id))
