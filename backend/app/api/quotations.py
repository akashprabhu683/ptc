"""Quotation Request Management endpoints (verified pricing, draft generation, approval, and sending)."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user
from app.integrations.email.base import SMTPOutgoingMessage
from app.integrations.email.factory import build_adapter_for_account
from app.models import ActivityLog, Customer, Email, EmailAccount, EmailReply, QuotationRequest
from app.schemas.email import QuotationResponse, QuotationUpdateRequest

router = APIRouter(prefix="/quotations", tags=["Quotations"])


def _serialize_quotation(q: QuotationRequest, db: Session) -> QuotationResponse:
    customer = db.query(Customer).filter(Customer.id == q.customer_id).first() if q.customer_id else None
    email = db.query(Email).filter(Email.id == q.email_id).first()
    return QuotationResponse(
        id=q.id,
        company_id=q.company_id,
        email_id=q.email_id,
        customer_id=q.customer_id,
        customer_name=(customer.full_name if customer else None) or (email.sender_name if email else None),
        customer_email=(customer.email if customer else None) or (email.sender_email if email else None),
        customer_company=customer.company_name if customer else None,
        assigned_employee_id=q.assigned_employee_id,
        reference_number=q.reference_number,
        product_name=q.product_name,
        product_category=q.product_category,
        quantity=q.quantity,
        specifications=q.specifications or [],
        delivery_location=q.delivery_location,
        requested_delivery_date=q.requested_delivery_date,
        additional_requirements=q.additional_requirements,
        unit_price=q.unit_price,
        currency=q.currency,
        total_price=q.total_price,
        commercial_terms=q.commercial_terms,
        lead_time=q.lead_time,
        validity_days=q.validity_days,
        quotation_draft=q.quotation_draft,
        status=q.status,
        approved_at=q.approved_at,
        sent_at=q.sent_at,
        created_at=q.created_at,
    )


@router.get("", response_model=List[QuotationResponse])
def list_quotations(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(QuotationRequest).filter(QuotationRequest.company_id == ctx.company_id)
    if ctx.role == "employee":
        query = query.filter(
            (QuotationRequest.assigned_employee_id == ctx.employee_id)
            | (QuotationRequest.assigned_employee_id.is_(None))
        )
    if status_filter:
        query = query.filter(QuotationRequest.status == status_filter)
    rows = query.order_by(QuotationRequest.created_at.desc()).all()
    return [_serialize_quotation(q, db) for q in rows]


@router.get("/{quotation_id}", response_model=QuotationResponse)
def get_quotation(
    quotation_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(QuotationRequest)
        .filter(QuotationRequest.id == quotation_id, QuotationRequest.company_id == ctx.company_id)
        .first()
    )
    if not q:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found")
    return _serialize_quotation(q, db)


@router.patch("/{quotation_id}", response_model=QuotationResponse)
def update_quotation(
    quotation_id: uuid.UUID,
    payload: QuotationUpdateRequest,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(QuotationRequest)
        .filter(QuotationRequest.id == quotation_id, QuotationRequest.company_id == ctx.company_id)
        .first()
    )
    if not q:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found")

    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(q, k, v)
    if data.get("status") == "approved":
        q.approved_by_employee_id = ctx.employee_id
        q.approved_at = datetime.now(timezone.utc)
    if not q.assigned_employee_id:
        q.assigned_employee_id = ctx.employee_id
    db.commit()
    db.refresh(q)
    return _serialize_quotation(q, db)


@router.post("/{quotation_id}/generate-draft", response_model=QuotationResponse)
def generate_quotation_draft(
    quotation_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Build a structured commercial quotation draft strictly from employee-verified prices & specs."""
    q = (
        db.query(QuotationRequest)
        .filter(QuotationRequest.id == quotation_id, QuotationRequest.company_id == ctx.company_id)
        .first()
    )
    if not q:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found")

    if q.unit_price is None or q.total_price is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter verified unit price and total price before generating a quotation draft",
        )

    customer = db.query(Customer).filter(Customer.id == q.customer_id).first() if q.customer_id else None
    greeting = (customer.full_name if customer and customer.full_name else "Valued Customer")
    specs_text = ", ".join(q.specifications) if q.specifications else "As per enquiry"

    draft = (
        f"Dear {greeting},\n\n"
        f"Thank you for your quotation request (Reference: {q.reference_number}). "
        f"We are pleased to submit our commercial offer below:\n\n"
        f"Product: {q.product_name or q.product_category or 'Industrial Supply'}\n"
        f"Specifications: {specs_text}\n"
        f"Quantity: {q.quantity or 'As requested'}\n"
        f"Unit Price: {q.currency} {q.unit_price:,.2f}\n"
        f"Total Price: {q.currency} {q.total_price:,.2f}\n"
        f"Delivery Location: {q.delivery_location or 'To be confirmed'}\n"
        f"Lead Time: {q.lead_time or 'To be confirmed'}\n"
        f"Quotation Validity: {q.validity_days} days\n"
        f"Commercial Terms: {q.commercial_terms or 'Standard B2B commercial terms apply.'}\n\n"
        "Please let us know if you would like us to proceed with a Proforma Invoice.\n\n"
        f"{ctx.company.default_signature or f'Best regards,\\n{ctx.company.name}'}"
    )

    q.quotation_draft = draft
    q.status = "draft_ready"
    q.assigned_employee_id = q.assigned_employee_id or ctx.employee_id
    db.commit()
    db.refresh(q)
    return _serialize_quotation(q, db)


@router.post("/{quotation_id}/send", response_model=QuotationResponse)
def approve_and_send_quotation(
    quotation_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(QuotationRequest)
        .filter(QuotationRequest.id == quotation_id, QuotationRequest.company_id == ctx.company_id)
        .first()
    )
    if not q:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found")

    if not q.quotation_draft:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Generate or enter quotation draft first")

    email = db.query(Email).filter(Email.id == q.email_id, Email.company_id == ctx.company_id).first()
    if not email:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source email not found")

    account = db.query(EmailAccount).filter(EmailAccount.id == email.email_account_id).first()
    if not account:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Connected mailbox not found")

    refs = [*(email.references_header or []), email.message_id]
    subject = f"Quotation {q.reference_number} – Re: {email.subject}"

    reply = EmailReply(
        company_id=ctx.company_id,
        email_id=email.id,
        email_account_id=account.id,
        employee_id=ctx.employee_id,
        reply_type="quotation_reply",
        status="queued",
        recipient_email=email.sender_email,
        subject=subject,
        body_text=q.quotation_draft,
        in_reply_to=email.message_id,
        references_header=refs,
    )
    db.add(reply)
    db.flush()

    adapter = build_adapter_for_account(account)
    try:
        msg_id, smtp_resp = adapter.send_message(
            SMTPOutgoingMessage(
                sender_name=account.sender_name,
                sender_email=account.sender_email,
                recipient_email=email.sender_email,
                cc_emails=[],
                subject=subject,
                body_text=q.quotation_draft,
                in_reply_to=email.message_id,
                references=refs,
            )
        )
        now = datetime.now(timezone.utc)
        reply.status = "sent"
        reply.message_id = msg_id
        reply.smtp_response = smtp_resp
        reply.sent_at = now

        q.status = "sent"
        q.approved_by_employee_id = ctx.employee_id
        q.approved_at = q.approved_at or now
        q.sent_at = now

        email.status = "replied"
        if not email.first_replied_at:
            email.first_replied_at = now

        db.add(
            ActivityLog(
                company_id=ctx.company_id,
                actor_employee_id=ctx.employee_id,
                email_id=email.id,
                customer_id=email.customer_id,
                event_type="quotation_sent",
                level="info",
                message=f"Sent approved quotation {q.reference_number} to {email.sender_email}",
            )
        )
        db.commit()
    except Exception as exc:
        reply.status = "failed"
        reply.failure_reason = str(exc)[:1000]
        db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"SMTP send failed: {exc}")

    db.refresh(q)
    return _serialize_quotation(q, db)
