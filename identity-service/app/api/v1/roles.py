"""
Identity Service — Roles & Permissions API Router (v1)
"""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import AdminUser
from app.models.role import Permission, Role, RolePermission

router = APIRouter()


# ── Schemas ───────────────────────────────────────────────────────────────────

class RoleCreate(BaseModel):
    name: str
    description: str | None = None


class PermissionCreate(BaseModel):
    name: str
    resource: str
    action: str
    description: str | None = None


class RoleRead(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    is_system: bool
    permission_names: list[str]

    class Config:
        from_attributes = True


# ── Roles ─────────────────────────────────────────────────────────────────────

@router.get("/", response_model=list[RoleRead])
async def list_roles(
    _admin: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all roles."""
    roles = await db.scalars(select(Role))
    return [RoleRead.model_validate(r) for r in roles]


@router.post("/", response_model=RoleRead, status_code=status.HTTP_201_CREATED)
async def create_role(
    payload: RoleCreate,
    _admin: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new role."""
    existing = await db.scalar(select(Role).where(Role.name == payload.name))
    if existing:
        raise HTTPException(status_code=409, detail=f"Role '{payload.name}' already exists.")

    role = Role(name=payload.name, description=payload.description)
    db.add(role)
    await db.commit()
    await db.refresh(role)
    return RoleRead.model_validate(role)


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(
    role_id: uuid.UUID,
    _admin: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete a role (system roles are protected)."""
    role = await db.get(Role, role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found.")
    if role.is_system:
        raise HTTPException(status_code=403, detail="System roles cannot be deleted.")

    await db.delete(role)
    await db.commit()


@router.post("/{role_id}/permissions/{permission_id}", status_code=status.HTTP_204_NO_CONTENT)
async def assign_permission_to_role(
    role_id: uuid.UUID,
    permission_id: uuid.UUID,
    _admin: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Assign a permission to a role."""
    existing = await db.scalar(
        select(RolePermission).where(
            RolePermission.role_id == role_id,
            RolePermission.permission_id == permission_id,
        )
    )
    if not existing:
        db.add(RolePermission(role_id=role_id, permission_id=permission_id))
        await db.commit()


@router.delete("/{role_id}/permissions/{permission_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_permission_from_role(
    role_id: uuid.UUID,
    permission_id: uuid.UUID,
    _admin: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Remove a permission from a role."""
    rp = await db.scalar(
        select(RolePermission).where(
            RolePermission.role_id == role_id,
            RolePermission.permission_id == permission_id,
        )
    )
    if rp:
        await db.delete(rp)
        await db.commit()


# ── Permissions ───────────────────────────────────────────────────────────────

@router.get("/permissions", response_model=list[dict])
async def list_permissions(
    _admin: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all permissions."""
    perms = await db.scalars(select(Permission))
    return [{"id": p.id, "name": p.name, "resource": p.resource, "action": p.action} for p in perms]


@router.post("/permissions", status_code=status.HTTP_201_CREATED)
async def create_permission(
    payload: PermissionCreate,
    _admin: AdminUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new permission."""
    perm = Permission(
        name=payload.name,
        resource=payload.resource,
        action=payload.action,
        description=payload.description,
    )
    db.add(perm)
    await db.commit()
    await db.refresh(perm)
    return {"id": perm.id, "name": perm.name, "resource": perm.resource, "action": perm.action}
