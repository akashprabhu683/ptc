"""Shared query authorization & serialization helpers across API routers."""

import uuid
from typing import Dict, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.models import Email, Employee
from app.schemas.email import EmailListItem


def apply_email_rbac_filter(query, ctx: AuthContext):
    """Enforce tenant isolation and role-based email visibility at the database query level."""
    query = query.filter(Email.company_id == ctx.company_id, Email.is_deleted.is_(False))
    if ctx.role in ("owner", "admin", "manager"):
        return query

    # Employees can only see emails assigned to them or in permitted mailboxes
    if ctx.permitted_mailbox_ids:
        permitted_uuids = []
        for mid in ctx.permitted_mailbox_ids:
            try:
                permitted_uuids.append(uuid.UUID(mid))
            except ValueError:
                pass
        if permitted_uuids:
            return query.filter(
                (Email.assigned_employee_id == ctx.employee_id)
                | (Email.email_account_id.in_(permitted_uuids))
            )

    return query.filter(Email.assigned_employee_id == ctx.employee_id)


def get_authorized_email(db: Session, ctx: AuthContext, email_id: uuid.UUID) -> Email:
    """Fetch a single email enforcing tenant isolation and RBAC."""
    email = apply_email_rbac_filter(db.query(Email), ctx).filter(Email.id == email_id).first()
    if not email:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found or access denied")
    return email


def serialize_email_list_item(
    email: Email,
    employee_names: Dict[uuid.UUID, str],
) -> EmailListItem:
    return EmailListItem(
        id=email.id,
        email_account_id=email.email_account_id,
        thread_id=email.thread_id,
        customer_id=email.customer_id,
        assigned_employee_id=email.assigned_employee_id,
        assigned_employee_name=employee_names.get(email.assigned_employee_id) if email.assigned_employee_id else None,
        message_id=email.message_id,
        direction=email.direction,
        sender_name=email.sender_name,
        sender_email=email.sender_email,
        subject=email.subject,
        snippet=email.snippet,
        received_at=email.received_at,
        product_category=email.product_category,
        email_purpose=email.email_purpose,
        purpose_labels=email.purpose_labels or [],
        priority=email.priority,
        status=email.status,
        ai_status=email.ai_status,
        ack_status=email.ack_status,
        is_read=email.is_read,
        is_important=email.is_important,
        is_archived=email.is_archived,
        is_spam=email.is_spam,
        requires_human_review=email.requires_human_review,
        attachment_count=len(email.attachments or []),
    )


def get_employee_name_map(db: Session, company_id: uuid.UUID) -> Dict[uuid.UUID, str]:
    rows = db.query(Employee.id, Employee.full_name).filter(Employee.company_id == company_id).all()
    return {row[0]: row[1] for row in rows}
