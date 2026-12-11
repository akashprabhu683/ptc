"""Email inbox, detail view, assignments, notes, bulk actions, and attachment download endpoints."""

import math
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session, joinedload

from app.api.helpers import apply_email_rbac_filter, get_authorized_email, get_employee_name_map, serialize_email_list_item
from app.automation.acknowledgement import acknowledgement_service
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user, require_manager_or_admin
from app.integrations.email.storage import attachment_storage
from app.models import (
    ActivityLog,
    Customer,
    Email,
    EmailAccount,
    EmailAssignment,
    EmailAttachment,
    EmailClassification,
    Employee,
    InternalNote,
)
from app.schemas.email import (
    BulkEmailActionRequest,
    CustomerSummary,
    EmailAssignRequest,
    EmailAttachmentSummary,
    EmailClassificationSummary,
    EmailDetailResponse,
    EmailListResponse,
    EmailReadRequest,
    EmailUpdateRequest,
    InternalNoteCreate,
    InternalNoteResponse,
    ReplyResponse,
    ThreadMessageSummary,
)

router = APIRouter(prefix="/emails", tags=["Emails"])


@router.get("", response_model=EmailListResponse)
def list_emails(
    folder: str = Query(default="all"),
    product_category: Optional[str] = Query(default=None),
    email_purpose: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    sort_by: str = Query(default="received_at"),
    sort_order: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = apply_email_rbac_filter(
        db.query(Email).options(joinedload(Email.attachments)),
        ctx,
    )

    folder_lower = folder.lower()
    if folder_lower == "all":
        query = query.filter(Email.is_archived.is_(False), Email.is_spam.is_(False), Email.direction == "inbound")
    elif folder_lower == "unread":
        query = query.filter(Email.is_read.is_(False), Email.is_archived.is_(False), Email.is_spam.is_(False))
    elif folder_lower == "important":
        query = query.filter(Email.is_important.is_(True), Email.is_archived.is_(False))
    elif folder_lower == "urgent":
        query = query.filter(Email.priority == "Urgent", Email.is_archived.is_(False), Email.is_spam.is_(False))
    elif folder_lower == "pending_replies":
        query = query.filter(
            Email.status.in_(["new", "pending_reply"]),
            Email.is_archived.is_(False),
            Email.is_spam.is_(False),
            Email.direction == "inbound",
        )
    elif folder_lower == "assigned_to_me":
        query = query.filter(Email.assigned_employee_id == ctx.employee_id, Email.is_archived.is_(False))
    elif folder_lower == "sent":
        query = query.filter(Email.direction == "outbound")
    elif folder_lower == "archived":
        query = query.filter(Email.is_archived.is_(True))
    elif folder_lower == "spam":
        query = query.filter(Email.is_spam.is_(True))

    if product_category:
        query = query.filter(Email.product_category == product_category)
    if email_purpose:
        query = query.filter(Email.email_purpose == email_purpose)
    if priority:
        query = query.filter(Email.priority == priority)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Email.subject.ilike(term),
                Email.sender_email.ilike(term),
                Email.sender_name.ilike(term),
                Email.body_text.ilike(term),
            )
        )

    total = query.count()
    sort_col = {
        "received_at": Email.received_at,
        "priority": Email.priority,
        "sender_email": Email.sender_email,
        "subject": Email.subject,
    }.get(sort_by, Email.received_at)
    order_fn = asc if sort_order.lower() == "asc" else desc

    items = (
        query.order_by(order_fn(sort_col))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    emp_names = get_employee_name_map(db, ctx.company_id)

    return EmailListResponse(
        items=[serialize_email_list_item(e, emp_names) for e in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/{email_id}", response_model=EmailDetailResponse)
def get_email_detail(
    email_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    emp_names = get_employee_name_map(db, ctx.company_id)

    customer_summary = None
    if email.customer_id:
        c = db.query(Customer).filter(Customer.id == email.customer_id, Customer.company_id == ctx.company_id).first()
        if c:
            customer_summary = CustomerSummary(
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

    classification_summary = None
    if email.classification:
        cl = email.classification
        classification_summary = EmailClassificationSummary(
            id=cl.id,
            model_used=cl.model_used,
            product_category=cl.product_category,
            email_category=cl.email_category,
            purpose_labels=cl.purpose_labels or [],
            intent=cl.intent,
            priority=cl.priority,
            customer_name=cl.customer_name,
            company_name=cl.company_name,
            product_name=cl.product_name,
            quantity=cl.quantity,
            specifications=cl.specifications or [],
            delivery_location=cl.delivery_location,
            requested_delivery_date=cl.requested_delivery_date,
            budget=cl.budget,
            customer_requirements=cl.customer_requirements,
            recommended_action=cl.recommended_action,
            confidence=float(cl.confidence),
            requires_human_review=cl.requires_human_review,
            acknowledgement_required=cl.acknowledgement_required,
            is_manual_override=cl.is_manual_override,
            error_message=cl.error_message,
        )

    thread_messages = []
    if email.thread_id:
        t_msgs = (
            db.query(Email)
            .filter(Email.company_id == ctx.company_id, Email.thread_id == email.thread_id)
            .order_by(Email.received_at.asc())
            .all()
        )
        thread_messages = [
            ThreadMessageSummary(
                id=m.id,
                direction=m.direction,
                sender_name=m.sender_name,
                sender_email=m.sender_email,
                subject=m.subject,
                body_text=m.body_text,
                received_at=m.received_at,
            )
            for m in t_msgs
        ]

    notes = (
        db.query(InternalNote)
        .filter(InternalNote.company_id == ctx.company_id, InternalNote.email_id == email.id)
        .order_by(InternalNote.created_at.desc())
        .all()
    )

    return EmailDetailResponse(
        id=email.id,
        company_id=email.company_id,
        email_account_id=email.email_account_id,
        thread_id=email.thread_id,
        customer_id=email.customer_id,
        assigned_employee_id=email.assigned_employee_id,
        assigned_employee_name=emp_names.get(email.assigned_employee_id) if email.assigned_employee_id else None,
        message_id=email.message_id,
        in_reply_to=email.in_reply_to,
        direction=email.direction,
        sender_name=email.sender_name,
        sender_email=email.sender_email,
        recipient_emails=email.recipient_emails or [],
        cc_emails=email.cc_emails or [],
        subject=email.subject,
        body_text=email.body_text,
        body_html_sanitized=email.body_html_sanitized,
        received_at=email.received_at,
        product_category=email.product_category,
        email_purpose=email.email_purpose,
        purpose_labels=email.purpose_labels or [],
        priority=email.priority,
        status=email.status,
        ai_status=email.ai_status,
        ack_status=email.ack_status,
        ack_sent_at=email.ack_sent_at,
        ack_error=email.ack_error,
        is_read=email.is_read,
        is_important=email.is_important,
        is_archived=email.is_archived,
        is_spam=email.is_spam,
        requires_human_review=email.requires_human_review,
        classification=classification_summary,
        customer=customer_summary,
        attachments=[
            EmailAttachmentSummary(
                id=a.id,
                filename=a.filename,
                content_type=a.content_type,
                file_size_bytes=a.file_size_bytes,
                scan_status=a.scan_status,
                has_extracted_text=bool(a.extracted_text),
                created_at=a.created_at,
            )
            for a in (email.attachments or [])
        ],
        replies=[
            ReplyResponse(
                id=r.id,
                email_id=r.email_id,
                employee_id=r.employee_id,
                reply_type=r.reply_type,
                status=r.status,
                recipient_email=r.recipient_email,
                cc_emails=r.cc_emails or [],
                subject=r.subject,
                body_text=r.body_text,
                ai_generated=r.ai_generated,
                smtp_response=r.smtp_response,
                failure_reason=r.failure_reason,
                sent_at=r.sent_at,
                created_at=r.created_at,
            )
            for r in sorted(email.replies or [], key=lambda x: x.created_at, reverse=True)
        ],
        thread_messages=thread_messages,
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


@router.patch("/{email_id}")
def update_email(
    email_id: uuid.UUID,
    payload: EmailUpdateRequest,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)

    if payload.product_category is not None:
        email.product_category = payload.product_category
        if email.classification:
            email.classification.product_category = payload.product_category
            email.classification.is_manual_override = True
            email.classification.overridden_by_employee_id = ctx.employee_id
    if payload.email_purpose is not None:
        email.email_purpose = payload.email_purpose
        if email.classification:
            email.classification.email_category = payload.email_purpose
            email.classification.is_manual_override = True
            email.classification.overridden_by_employee_id = ctx.employee_id
    if payload.priority is not None:
        email.priority = payload.priority
        if email.classification:
            email.classification.priority = payload.priority
    if payload.status is not None:
        email.status = payload.status
        if payload.status == "resolved":
            email.resolved_at = datetime.now(timezone.utc)
    if payload.is_important is not None:
        email.is_important = payload.is_important
    if payload.is_spam is not None:
        email.is_spam = payload.is_spam
        if payload.is_spam:
            email.status = "spam"
    if payload.requires_human_review is not None:
        email.requires_human_review = payload.requires_human_review

    db.add(
        ActivityLog(
            company_id=ctx.company_id,
            actor_employee_id=ctx.employee_id,
            email_id=email.id,
            event_type="email_updated",
            level="info",
            message=f"{ctx.employee.full_name} updated email metadata/category",
        )
    )
    db.commit()
    return {"message": "Email updated"}


@router.post("/{email_id}/read")
def mark_email_read(
    email_id: uuid.UUID,
    payload: EmailReadRequest,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    email.is_read = payload.is_read
    db.commit()
    return {"id": str(email.id), "is_read": email.is_read}


@router.post("/{email_id}/archive")
def archive_email(
    email_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    email.is_archived = True
    email.status = "archived"
    db.commit()
    return {"id": str(email.id), "is_archived": True}


@router.post("/{email_id}/assign")
def assign_email(
    email_id: uuid.UUID,
    payload: EmailAssignRequest,
    ctx: AuthContext = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    assignee = (
        db.query(Employee)
        .filter(Employee.id == payload.employee_id, Employee.company_id == ctx.company_id, Employee.is_active.is_(True))
        .first()
    )
    if not assignee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target employee not found in company")

    email.assigned_employee_id = assignee.id
    if payload.escalate:
        email.priority = "Urgent"
        email.requires_human_review = True
        email.is_important = True

    db.add(
        EmailAssignment(
            company_id=ctx.company_id,
            email_id=email.id,
            assigned_to_employee_id=assignee.id,
            assigned_by_employee_id=ctx.employee_id,
            assignment_status="escalated" if payload.escalate else "assigned",
            notes=payload.notes,
        )
    )
    db.add(
        ActivityLog(
            company_id=ctx.company_id,
            actor_employee_id=ctx.employee_id,
            email_id=email.id,
            event_type="email_assigned",
            level="warning" if payload.escalate else "info",
            message=f"{'Escalated and assigned' if payload.escalate else 'Assigned'} '{email.subject}' to {assignee.full_name}",
        )
    )
    db.commit()
    return {"id": str(email.id), "assigned_employee_id": str(assignee.id)}


@router.post("/{email_id}/resolve")
def resolve_email(
    email_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    email.status = "resolved"
    email.resolved_at = datetime.now(timezone.utc)
    email.requires_human_review = False
    db.add(
        ActivityLog(
            company_id=ctx.company_id,
            actor_employee_id=ctx.employee_id,
            email_id=email.id,
            event_type="email_resolved",
            level="info",
            message=f"{ctx.employee.full_name} marked enquiry '{email.subject}' as resolved",
        )
    )
    db.commit()
    return {"id": str(email.id), "status": "resolved"}


@router.post("/{email_id}/notes", response_model=InternalNoteResponse, status_code=status.HTTP_201_CREATED)
def add_internal_note(
    email_id: uuid.UUID,
    payload: InternalNoteCreate,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    note = InternalNote(
        company_id=ctx.company_id,
        email_id=email.id,
        customer_id=email.customer_id,
        author_employee_id=ctx.employee_id,
        note_text=payload.note_text.strip(),
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return InternalNoteResponse(
        id=note.id,
        author_employee_id=note.author_employee_id,
        author_name=ctx.employee.full_name,
        note_text=note.note_text,
        created_at=note.created_at,
    )


@router.post("/bulk")
def bulk_email_action(
    payload: BulkEmailActionRequest,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    emails = (
        apply_email_rbac_filter(db.query(Email), ctx)
        .filter(Email.id.in_(payload.email_ids))
        .all()
    )
    if payload.action == "delete" and ctx.role not in ("owner", "admin", "manager"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only managers or admins can delete emails")

    for e in emails:
        if payload.action == "mark_read":
            e.is_read = True
        elif payload.action == "mark_unread":
            e.is_read = False
        elif payload.action == "archive":
            e.is_archived = True
            e.status = "archived"
        elif payload.action == "delete":
            e.is_deleted = True

    db.commit()
    return {"updated": len(emails)}


@router.post("/{email_id}/retry-acknowledgement")
def retry_email_acknowledgement(
    email_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    account = (
        db.query(EmailAccount)
        .filter(EmailAccount.id == email.email_account_id, EmailAccount.company_id == ctx.company_id)
        .first()
    )
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connected mailbox not found")

    reply = acknowledgement_service.send_acknowledgement(
        db=db,
        company=ctx.company,
        account=account,
        email=email,
        classification=email.classification,
    )
    db.commit()
    return {
        "ack_status": email.ack_status,
        "ack_error": email.ack_error,
        "reply_id": str(reply.id) if reply else None,
    }


@router.get("/{email_id}/attachments/{attachment_id}/download")
def download_attachment(
    email_id: uuid.UUID,
    attachment_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    att = (
        db.query(EmailAttachment)
        .filter(
            EmailAttachment.id == attachment_id,
            EmailAttachment.email_id == email.id,
            EmailAttachment.company_id == ctx.company_id,
        )
        .first()
    )
    if not att:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")
    try:
        content = attachment_storage.read_attachment(att.storage_bucket, att.storage_path)
    except FileNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment binary missing from storage")

    return Response(
        content=content,
        media_type=att.content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{att.filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
