"""Product and email purpose category management endpoints."""

import re
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user, require_admin
from app.models import EmailCategory
from app.schemas.email import CategoryCreate, CategoryResponse, CategoryUpdate

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get("", response_model=List[CategoryResponse])
def list_categories(
    category_type: Optional[str] = Query(default=None),
    include_inactive: bool = Query(default=False),
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(EmailCategory).filter(EmailCategory.company_id == ctx.company_id)
    if category_type:
        query = query.filter(EmailCategory.category_type == category_type)
    if not include_inactive:
        query = query.filter(EmailCategory.is_active.is_(True))
    rows = query.order_by(EmailCategory.category_type.asc(), EmailCategory.sort_order.asc(), EmailCategory.name.asc()).all()
    return [
        CategoryResponse(
            id=r.id,
            name=r.name,
            slug=r.slug,
            category_type=r.category_type,
            description=r.description,
            color=r.color,
            is_system_default=r.is_system_default,
            is_active=r.is_active,
            auto_ack_enabled=r.auto_ack_enabled,
            sort_order=r.sort_order,
        )
        for r in rows
    ]


@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    slug = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-") or "category"
    existing = (
        db.query(EmailCategory)
        .filter(
            EmailCategory.company_id == ctx.company_id,
            EmailCategory.category_type == payload.category_type,
            EmailCategory.slug == slug,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category already exists")

    cat = EmailCategory(
        company_id=ctx.company_id,
        name=payload.name.strip(),
        slug=slug,
        category_type=payload.category_type,
        description=payload.description,
        color=payload.color,
        auto_ack_enabled=payload.auto_ack_enabled,
        is_system_default=False,
        sort_order=50,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return CategoryResponse(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        category_type=cat.category_type,
        description=cat.description,
        color=cat.color,
        is_system_default=cat.is_system_default,
        is_active=cat.is_active,
        auto_ack_enabled=cat.auto_ack_enabled,
        sort_order=cat.sort_order,
    )


@router.patch("/{category_id}", response_model=CategoryResponse)
def update_category(
    category_id: uuid.UUID,
    payload: CategoryUpdate,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cat = (
        db.query(EmailCategory)
        .filter(EmailCategory.id == category_id, EmailCategory.company_id == ctx.company_id)
        .first()
    )
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cat, k, v)
    db.commit()
    db.refresh(cat)
    return CategoryResponse(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        category_type=cat.category_type,
        description=cat.description,
        color=cat.color,
        is_system_default=cat.is_system_default,
        is_active=cat.is_active,
        auto_ack_enabled=cat.auto_ack_enabled,
        sort_order=cat.sort_order,
    )


@router.delete("/{category_id}")
def delete_category(
    category_id: uuid.UUID,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cat = (
        db.query(EmailCategory)
        .filter(EmailCategory.id == category_id, EmailCategory.company_id == ctx.company_id)
        .first()
    )
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    if cat.is_system_default:
        cat.is_active = False
        db.commit()
        return {"message": "System default category disabled"}
    db.delete(cat)
    db.commit()
    return {"message": "Category deleted"}
