"""Company profile, AI settings, automation settings, product catalog, and activity logs endpoints."""

import uuid
from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user, require_admin, require_manager_or_admin
from app.core.security import decrypt_secret, encrypt_secret, mask_secret
from app.models import ActivityLog, Company, ProductCatalogItem
from app.schemas.company import (
    AISettingsUpdate,
    AutomationSettingsUpdate,
    CompanyProfileUpdate,
    CompanySettingsResponse,
    ProductCatalogCreate,
    ProductCatalogResponse,
    ProductCatalogUpdate,
)

router = APIRouter(prefix="/settings", tags=["Settings"])


def _serialize_company(c: Company) -> CompanySettingsResponse:
    decrypted = decrypt_secret(c.openrouter_api_key_encrypted)
    has_key = bool(decrypted or settings.OPENROUTER_API_KEY)
    masked = mask_secret(decrypted) if decrypted else ("Configured via server env" if settings.OPENROUTER_API_KEY else "")
    return CompanySettingsResponse(
        id=c.id,
        name=c.name,
        slug=c.slug,
        logo_url=c.logo_url,
        address=c.address,
        website=c.website,
        contact_email=c.contact_email,
        contact_phone=c.contact_phone,
        default_signature=c.default_signature,
        has_openrouter_api_key=has_key,
        openrouter_api_key_masked=masked,
        ai_model=c.ai_model,
        ai_temperature=float(c.ai_temperature),
        ai_max_tokens=c.ai_max_tokens,
        ai_confidence_threshold=float(c.ai_confidence_threshold),
        ai_classification_enabled=c.ai_classification_enabled,
        ai_reply_enabled=c.ai_reply_enabled,
        auto_acknowledgement_enabled=c.auto_acknowledgement_enabled,
        spam_protection_enabled=c.spam_protection_enabled,
        duplicate_protection_enabled=c.duplicate_protection_enabled,
        human_approval_required=c.human_approval_required,
        ack_sender_display_name=c.ack_sender_display_name,
    )


@router.get("/company", response_model=CompanySettingsResponse)
def get_company_settings(ctx: AuthContext = Depends(get_current_user)):
    return _serialize_company(ctx.company)


@router.patch("/company", response_model=CompanySettingsResponse)
def update_company_profile(
    payload: CompanyProfileUpdate,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    c = db.query(Company).filter(Company.id == ctx.company_id).first()
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    db.commit()
    db.refresh(c)
    return _serialize_company(c)


@router.patch("/ai", response_model=CompanySettingsResponse)
def update_ai_settings(
    payload: AISettingsUpdate,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    c = db.query(Company).filter(Company.id == ctx.company_id).first()
    data = payload.model_dump(exclude_unset=True)
    raw_key = data.pop("openrouter_api_key", None)
    if raw_key is not None and raw_key.strip():
        c.openrouter_api_key_encrypted = encrypt_secret(raw_key.strip())
    if "ai_temperature" in data and data["ai_temperature"] is not None:
        c.ai_temperature = Decimal(str(data.pop("ai_temperature")))
    if "ai_confidence_threshold" in data and data["ai_confidence_threshold"] is not None:
        c.ai_confidence_threshold = Decimal(str(data.pop("ai_confidence_threshold")))
    for k, v in data.items():
        setattr(c, k, v)

    db.add(
        ActivityLog(
            company_id=ctx.company_id,
            actor_employee_id=ctx.employee_id,
            event_type="ai_settings_updated",
            level="info",
            message=f"{ctx.employee.full_name} updated OpenRouter AI settings (model={c.ai_model})",
        )
    )
    db.commit()
    db.refresh(c)
    return _serialize_company(c)


@router.patch("/automation", response_model=CompanySettingsResponse)
def update_automation_settings(
    payload: AutomationSettingsUpdate,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    c = db.query(Company).filter(Company.id == ctx.company_id).first()
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    db.commit()
    db.refresh(c)
    return _serialize_company(c)


def _serialize_catalog(i: ProductCatalogItem) -> ProductCatalogResponse:
    return ProductCatalogResponse(
        id=i.id,
        sku=i.sku,
        name=i.name,
        category=i.category,
        specifications=i.specifications,
        unit=i.unit,
        verified_unit_price=i.verified_unit_price,
        currency=i.currency,
        moq=i.moq,
        in_stock=i.in_stock,
        availability_status=i.availability_status,
        stock_quantity=i.stock_quantity,
        lead_time=i.lead_time,
        is_active=i.is_active,
    )


@router.get("/catalog", response_model=List[ProductCatalogResponse])
def list_product_catalog(
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(ProductCatalogItem)
        .filter(ProductCatalogItem.company_id == ctx.company_id, ProductCatalogItem.is_active.is_(True))
        .order_by(ProductCatalogItem.category.asc(), ProductCatalogItem.name.asc())
        .all()
    )
    return [_serialize_catalog(i) for i in items]


@router.post("/catalog", response_model=ProductCatalogResponse, status_code=status.HTTP_201_CREATED)
def upsert_catalog_item(
    payload: ProductCatalogCreate,
    ctx: AuthContext = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    data = payload.model_dump()
    data["in_stock"] = data["availability_status"] in {"in_stock", "low_stock"}
    existing = (
        db.query(ProductCatalogItem)
        .filter(ProductCatalogItem.company_id == ctx.company_id, ProductCatalogItem.sku == payload.sku)
        .first()
    )
    if existing:
        for k, v in data.items():
            setattr(existing, k, v)
        existing.is_active = True
        item = existing
    else:
        item = ProductCatalogItem(company_id=ctx.company_id, **data)
        db.add(item)
    db.commit()
    db.refresh(item)
    return _serialize_catalog(item)


@router.patch("/catalog/{item_id}", response_model=ProductCatalogResponse)
def update_catalog_item(
    item_id: uuid.UUID,
    payload: ProductCatalogUpdate,
    ctx: AuthContext = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    item = (
        db.query(ProductCatalogItem)
        .filter(ProductCatalogItem.id == item_id, ProductCatalogItem.company_id == ctx.company_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Catalog item not found")
    data = payload.model_dump(exclude_unset=True)
    if "availability_status" in data:
        data["in_stock"] = data["availability_status"] in {"in_stock", "low_stock"}
    elif "in_stock" in data:
        data["availability_status"] = "in_stock" if data["in_stock"] else "out_of_stock"
    for k, v in data.items():
        setattr(item, k, v)
    db.commit()
    db.refresh(item)
    return _serialize_catalog(item)


@router.delete("/catalog/{item_id}")
def delete_catalog_item(
    item_id: uuid.UUID,
    ctx: AuthContext = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    item = (
        db.query(ProductCatalogItem)
        .filter(ProductCatalogItem.id == item_id, ProductCatalogItem.company_id == ctx.company_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Catalog item not found")
    db.delete(item)
    db.commit()
    return {"message": "Catalog item deleted"}


@router.get("/activity-logs")
def get_activity_logs(
    level: str = Query(default="all"),
    limit: int = Query(default=100, ge=1, le=500),
    ctx: AuthContext = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    query = db.query(ActivityLog).filter(ActivityLog.company_id == ctx.company_id)
    if level != "all":
        query = query.filter(ActivityLog.level == level)
    rows = query.order_by(ActivityLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": str(r.id),
            "event_type": r.event_type,
            "level": r.level,
            "message": r.message,
            "email_id": str(r.email_id) if r.email_id else None,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
