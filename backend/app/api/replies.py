"""Email reply drafting, explicit-approval SMTP sending, and reply history endpoints."""

import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.helpers import get_authorized_email
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user
from app.integrations.email.base import SMTPOutgoingMessage
from app.integrations.email.factory import build_adapter_for_account
from app.models import ActivityLog, Email, EmailAccount, EmailReply, EmailThread
from app.schemas.email import ReplyDraftRequest, ReplyResponse, ReplySendRequest

router = APIRouter(prefix="/replies", tags=["Replies"])


def _serialize_reply(r: EmailReply) -> ReplyResponse:
    return ReplyResponse(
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


@router.get("/{email_id}", response_model=List[ReplyResponse])
def list_email_replies(
    email_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    replies = (
        db.query(EmailReply)
        .filter(EmailReply.email_id == email.id, EmailReply.company_id == ctx.company_id)
        .order_by(EmailReply.created_at.desc())
        .all()
    )
    return [_serialize_reply(r) for r in replies]


@router.post("/draft", response_model=ReplyResponse)
def save_reply_draft(
    payload: ReplyDraftRequest,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, payload.email_id)
    reply = None
    if payload.reply_id:
        reply = (
            db.query(EmailReply)
            .filter(EmailReply.id == payload.reply_id, EmailReply.email_id == email.id, EmailReply.company_id == ctx.company_id)
            .first()
        )

    if reply and reply.status == "draft":
        reply.subject = payload.subject
        reply.body_text = payload.body_text
        reply.cc_emails = [str(c) for c in payload.cc_emails]
        reply.employee_id = ctx.employee_id
    else:
        reply = EmailReply(
            company_id=ctx.company_id,
            email_id=email.id,
            email_account_id=email.email_account_id,
            employee_id=ctx.employee_id,
            reply_type="employee_reply",
            status="draft",
            recipient_email=email.sender_email,
            cc_emails=[str(c) for c in payload.cc_emails],
            subject=payload.subject,
            body_text=payload.body_text,
            in_reply_to=email.message_id,
            references_header=[*(email.references_header or []), email.message_id],
            ai_generated=payload.ai_generated,
        )
        db.add(reply)

    db.commit()
    db.refresh(reply)
    return _serialize_reply(reply)


@router.post("/send", response_model=ReplyResponse)
def send_reply(
    payload: ReplySendRequest,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.explicit_approval:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit employee approval is required before sending replies",
        )

    email = get_authorized_email(db, ctx, payload.email_id)
    account = (
        db.query(EmailAccount)
        .filter(EmailAccount.id == email.email_account_id, EmailAccount.company_id == ctx.company_id)
        .first()
    )
    if not account:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Connected email account not found")

    reply = None
    if payload.reply_id:
        reply = (
            db.query(EmailReply)
            .filter(EmailReply.id == payload.reply_id, EmailReply.email_id == email.id, EmailReply.company_id == ctx.company_id)
            .first()
        )

    refs = [*(email.references_header or [])]
    if email.message_id and email.message_id not in refs:
        refs.append(email.message_id)

    if not reply or reply.status == "sent":
        reply = EmailReply(
            company_id=ctx.company_id,
            email_id=email.id,
            email_account_id=account.id,
            employee_id=ctx.employee_id,
            reply_type=payload.reply_type,
            status="queued",
            recipient_email=email.sender_email,
            cc_emails=[str(c) for c in payload.cc_emails],
            subject=payload.subject,
            body_text=payload.body_text,
            in_reply_to=email.message_id,
            references_header=refs,
        )
        db.add(reply)
    else:
        reply.reply_type = payload.reply_type
        reply.subject = payload.subject
        reply.body_text = payload.body_text
        reply.cc_emails = [str(c) for c in payload.cc_emails]
        reply.employee_id = ctx.employee_id
        reply.status = "queued"
    db.flush()

    adapter = build_adapter_for_account(account)
    outgoing = SMTPOutgoingMessage(
        sender_name=account.sender_name,
        sender_email=account.sender_email,
        recipient_email=email.sender_email,
        cc_emails=[str(c) for c in payload.cc_emails],
        subject=payload.subject,
        body_text=payload.body_text,
        in_reply_to=email.message_id,
        references=refs,
        is_auto_reply=False,
    )

    try:
        msg_id, smtp_resp = adapter.send_message(outgoing)
        now = datetime.now(timezone.utc)
        reply.status = "sent"
        reply.message_id = msg_id
        reply.smtp_response = smtp_resp
        reply.failure_reason = None
        reply.sent_at = now

        # Save outbound message in the conversation thread
        outbound_email = Email(
            company_id=ctx.company_id,
            email_account_id=account.id,
            thread_id=email.thread_id,
            customer_id=email.customer_id,
            assigned_employee_id=ctx.employee_id,
            message_id=msg_id,
            in_reply_to=email.message_id,
            references_header=refs,
            direction="outbound",
            sender_name=account.sender_name,
            sender_email=account.sender_email,
            recipient_emails=[email.sender_email],
            cc_emails=[str(c) for c in payload.cc_emails],
            subject=payload.subject,
            body_text=payload.body_text,
            snippet=payload.body_text[:220],
            received_at=now,
            product_category=email.product_category,
            email_purpose=email.email_purpose,
            priority=email.priority,
            status="replied",
            ai_status="skipped",
            ack_status="not_required",
            is_read=True,
        )
        db.add(outbound_email)

        if email.thread_id:
            thread = db.query(EmailThread).filter(EmailThread.id == email.thread_id).first()
            if thread:
                thread.message_count = (thread.message_count or 1) + 1
                thread.last_message_id = msg_id
                thread.last_activity_at = now

        if not email.first_replied_at:
            email.first_replied_at = now
        if email.status in {"new", "pending_reply"}:
            email.status = "replied"

        db.add(
            ActivityLog(
                company_id=ctx.company_id,
                actor_employee_id=ctx.employee_id,
                email_id=email.id,
                customer_id=email.customer_id,
                event_type="customer_reply_sent",
                level="info",
                message=f"{ctx.employee.full_name} replied to {email.sender_email}",
            )
        )
        db.commit()
        db.refresh(reply)
        return _serialize_reply(reply)
    except Exception as exc:
        err = str(exc)
        reply.status = "failed"
        reply.failure_reason = err[:1000]
        db.add(
            ActivityLog(
                company_id=ctx.company_id,
                actor_employee_id=ctx.employee_id,
                email_id=email.id,
                event_type="customer_reply_failed",
                level="error",
                message=f"SMTP reply failed for {email.sender_email}: {err}",
            )
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Failed to send reply via SMTP: {err}")
