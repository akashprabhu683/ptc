"""Customer CRM endpoints with reliable email-based identity and explicit manual merging."""

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.helpers import apply_email_rbac_filter, get_employee_name_map, serialize_email_list_item
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user, require_manager_or_admin
from app.models import Customer, Email, InternalNote, QuotationRequest
from app.schemas.email import (
    CustomerCreateRequest,
    CustomerDetailResponse,
    CustomerMergeRequest,
    CustomerSummary,
    CustomerUpdateRequest,
    InternalNoteResponse,
)

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("", response_model=List[CustomerSummary])
def list_customers(
    search: Optional[str] = Query(default=None),
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Customer).filter(
        Customer.company_id == ctx.company_id,
        Customer.merged_into_customer_id.is_(None),
    )
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Customer.email.ilike(term),
                Customer.full_name.ilike(term),
                Customer.company_name.ilike(term),
            )
        )
    customers = query.order_by(Customer.last_contact_at.desc().nullslast(), Customer.created_at.desc()).limit(200).all()
    return [
        CustomerSummary(
            id=c.id,
            email=c.email,
            full_name=c.full_name,
            company_name=c.company_name,
            phone=c.phone,
            country=c.country,
            total_emails=c.total_emails,
            first_contact_at=c.first_contact_at,
            last_contact_at=c.last_contact_at,
            assigned_employee_id=c.assigned_employee_id,
            notes=c.notes,
        )
        for c in customers
    ]


@router.post("", response_model=CustomerSummary, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreateRequest,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email_norm = payload.email.strip().lower()
    existing = (
        db.query(Customer)
        .filter(Customer.company_id == ctx.company_id, Customer.email == email_norm)
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Customer with this email already exists")

    c = Customer(
        company_id=ctx.company_id,
        email=email_norm,
        full_name=payload.full_name,
        company_name=payload.company_name,
        phone=payload.phone,
        country=payload.country,
        notes=payload.notes,
        assigned_employee_id=payload.assigned_employee_id,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return CustomerSummary(
        id=c.id,
        email=c.email,
        full_name=c.full_name,
        company_name=c.company_name,
        phone=c.phone,
        country=c.country,
        total_emails=c.total_emails,
        first_contact_at=c.first_contact_at,
        last_contact_at=c.last_contact_at,
        assigned_employee_id=c.assigned_employee_id,
        notes=c.notes,
    )


@router.get("/{customer_id}", response_model=CustomerDetailResponse)
def get_customer_detail(
    customer_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.company_id == ctx.company_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    emails = (
        apply_email_rbac_filter(db.query(Email), ctx)
        .filter(Email.customer_id == c.id)
        .order_by(Email.received_at.desc())
        .limit(50)
        .all()
    )
    emp_names = get_employee_name_map(db, ctx.company_id)
    quotations = (
        db.query(QuotationRequest)
        .filter(QuotationRequest.company_id == ctx.company_id, QuotationRequest.customer_id == c.id)
        .order_by(QuotationRequest.created_at.desc())
        .all()
    )
    notes = (
        db.query(InternalNote)
        .filter(InternalNote.company_id == ctx.company_id, InternalNote.customer_id == c.id)
        .order_by(InternalNote.created_at.desc())
        .all()
    )

    return CustomerDetailResponse(
        id=c.id,
        email=c.email,
        full_name=c.full_name,
        company_name=c.company_name,
        phone=c.phone,
        country=c.country,
        total_emails=c.total_emails,
        first_contact_at=c.first_contact_at,
        last_contact_at=c.last_contact_at,
        assigned_employee_id=c.assigned_employee_id,
        notes=c.notes,
        emails=[serialize_email_list_item(e, emp_names) for e in emails],
        quotations=[
            {
                "id": str(q.id),
                "reference_number": q.reference_number,
                "product_name": q.product_name,
                "quantity": q.quantity,
                "status": q.status,
                "created_at": q.created_at.isoformat(),
            }
            for q in quotations
        ],
        internal_notes=[
            InternalNoteResponse(
                id=n.id,
                author_employee_id=n.author_employee_id,
                author_name=emp_names.get(n.author_employee_id),
                note_text=n.note_text,
                created_at=n.created_at,
            )
            for n in notes
        ],
    )


@router.patch("/{customer_id}", response_model=CustomerSummary)
def update_customer(
    customer_id: uuid.UUID,
    payload: CustomerUpdateRequest,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.company_id == ctx.company_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    db.commit()
    db.refresh(c)
    return CustomerSummary(
        id=c.id,
        email=c.email,
        full_name=c.full_name,
        company_name=c.company_name,
        phone=c.phone,
        country=c.country,
        total_emails=c.total_emails,
        first_contact_at=c.first_contact_at,
        last_contact_at=c.last_contact_at,
        assigned_employee_id=c.assigned_employee_id,
        notes=c.notes,
    )


@router.post("/{source_customer_id}/merge")
def merge_customers(
    source_customer_id: uuid.UUID,
    payload: CustomerMergeRequest,
    ctx: AuthContext = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    """Explicit manual customer merge (never auto-merged by name)."""
    if source_customer_id == payload.target_customer_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot merge customer into itself")

    source = (
        db.query(Customer)
        .filter(Customer.id == source_customer_id, Customer.company_id == ctx.company_id)
        .first()
    )
    target = (
        db.query(Customer)
        .filter(Customer.id == payload.target_customer_id, Customer.company_id == ctx.company_id)
        .first()
    )
    if not source or not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer record not found")

    db.query(Email).filter(Email.customer_id == source.id, Email.company_id == ctx.company_id).update(
        {"customer_id": target.id}, synchronize_session=False
    )
    db.query(QuotationRequest).filter(
        QuotationRequest.customer_id == source.id, QuotationRequest.company_id == ctx.company_id
    ).update({"customer_id": target.id}, synchronize_session=False)
    db.query(InternalNote).filter(
        InternalNote.customer_id == source.id, InternalNote.company_id == ctx.company_id
    ).update({"customer_id": target.id}, synchronize_session=False)

    target.total_emails = (target.total_emails or 0) + (source.total_emails or 0)
    source.merged_into_customer_id = target.id
    db.commit()
    return {"message": f"Merged {source.email} into {target.email}"}
