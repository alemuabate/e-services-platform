"""
Identity Service — Users API Router (v1)
Admin CRUD for user management.
"""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import AdminUser, CurrentUser
from app.models.user import User
from app.schemas.user import AdminUserUpdate, UserListRead, UserRead, UserUpdate

router = APIRouter()


# ── Current User Profile ──────────────────────────────────────────────────────

@router.get("/me", response_model=UserRead)
async def get_me(
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Get the authenticated user's profile."""
    user = await db.get(User, uuid.UUID(current_user.user_id))
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    return UserRead.model_validate(user)


@router.patch("/me", response_model=UserRead)
async def update_me(
    payload: UserUpdate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update the authenticated user's own profile."""
    user = await db.get(User, uuid.UUID(current_user.user_id))
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.phone is not None:
        user.phone = payload.phone

    await db.commit()
    await db.refresh(user)
    return UserRead.model_validate(user)


# ── Admin: List / Get / Update / Delete Users ─────────────────────────────────

@router.get("/", response_model=dict)
async def list_users(
    _admin: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    is_active: bool | None = Query(None),
):
    """Admin: List all users with pagination and optional filtering."""
    query = select(User).where(User.is_deleted.is_(False))

    if search:
        like = f"%{search}%"
        from sqlalchemy import or_
        query = query.where(or_(User.email.ilike(like), User.full_name.ilike(like)))

    if is_active is not None:
        query = query.where(User.is_active == is_active)

    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    users = await db.scalars(query.offset((page - 1) * page_size).limit(page_size))

    return {
        "success": True,
        "data": [UserListRead.model_validate(u) for u in users],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (total + page_size - 1) // page_size,
        },
    }


@router.get("/{user_id}", response_model=UserRead)
async def get_user(
    user_id: uuid.UUID,
    _admin: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Admin: Get a specific user by ID."""
    user = await db.get(User, user_id)
    if not user or user.is_deleted:
        raise HTTPException(status_code=404, detail="User not found.")
    return UserRead.model_validate(user)


@router.patch("/{user_id}", response_model=UserRead)
async def admin_update_user(
    user_id: uuid.UUID,
    payload: AdminUserUpdate,
    _admin: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Admin: Update user fields (status, roles, etc.)."""
    user = await db.get(User, user_id)
    if not user or user.is_deleted:
        raise HTTPException(status_code=404, detail="User not found.")

    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.is_verified is not None:
        user.is_verified = payload.is_verified
    if payload.is_superadmin is not None:
        user.is_superadmin = payload.is_superadmin

    # Role assignment
    if payload.role_ids is not None:
        from app.models.role import UserRole
        from sqlalchemy import delete
        await db.execute(delete(UserRole).where(UserRole.user_id == user_id))
        for role_id in payload.role_ids:
            db.add(UserRole(user_id=user_id, role_id=role_id))

    await db.commit()
    await db.refresh(user)
    return UserRead.model_validate(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: uuid.UUID,
    _admin: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Admin: Soft-delete a user."""
    from datetime import datetime, timezone

    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    user.is_deleted = True
    user.is_active = False
    user.deleted_at = datetime.now(tz=timezone.utc)
    await db.commit()
