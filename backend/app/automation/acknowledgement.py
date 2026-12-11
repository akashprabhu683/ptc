"""Automatic Customer Acknowledgement Engine with strict idempotency & safety checks."""

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Tuple

from email_validator import EmailNotValidError, validate_email
from sqlalchemy.orm import Session

from app.integrations.email.base import EmailProviderAdapter, SMTPOutgoingMessage
from app.integrations.email.factory import build_adapter_for_account
from app.models import (
    ActivityLog,
    Company,
    Email,
    EmailAccount,
    EmailCategory,
    EmailClassification,
    EmailReply,
    EmailTemplate,
)

logger = logging.getLogger("maildesk.automation.ack")

CATEGORY_PRODUCT_MAP = {
    "Copper Wires": "Copper Products",
    "Copper Cables": "Copper Products",
    "Copper Products": "Copper Products",
    "Network Switches": "Networking Products",
    "Network Routers": "Networking Products",
    "Ethernet Cables": "Networking Products",
    "Fiber Optic Cables": "Networking Products",
    "Networking Products": "Networking Products",
}


def render_template_text(template_str: str, context: Dict[str, str]) -> str:
    rendered = template_str
    for key, val in context.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", val)
    # Clean any unreplaced tokens safely
    rendered = re.sub(r"\{\{[a-zA-Z0-9_]+\}\}", "", rendered)
    return rendered


class AcknowledgementService:
    def is_eligible_for_acknowledgement(
        self,
        db: Session,
        company: Company,
        account: EmailAccount,
        email: Email,
        classification: Optional[EmailClassification],
    ) -> Tuple[bool, str]:
        if not company.auto_acknowledgement_enabled:
            return False, "Auto acknowledgement disabled in company settings"

        if email.direction != "inbound":
            return False, "Not an inbound message"

        if email.is_spam or (email.email_purpose and email.email_purpose.lower() == "spam"):
            return False, "Message classified as spam"

        if email.is_auto_generated:
            return False, "Message is an automated notification or bounce"

        # Safety guard: never send automatic acknowledgements for old historical emails
        # that arrived long before the mailbox was connected.
        if account.created_at and email.received_at:
            acct_created = account.created_at
            recv_at = email.received_at
            if acct_created.tzinfo is None:
                acct_created = acct_created.replace(tzinfo=timezone.utc)
            if recv_at.tzinfo is None:
                recv_at = recv_at.replace(tzinfo=timezone.utc)
            if recv_at < (acct_created - timedelta(minutes=15)):
                return False, "Historical email received before mailbox connection"

        sender = (email.sender_email or "").strip().lower()
        own_addresses = {
            account.email_address.strip().lower(),
            account.sender_email.strip().lower(),
        }
        if company.contact_email:
            own_addresses.add(company.contact_email.strip().lower())
        if sender in own_addresses:
            return False, "Sender is company's own mailbox"

        try:
            validate_email(sender, check_deliverability=False)
        except EmailNotValidError:
            return False, f"Invalid sender address: {sender}"

        # Idempotency check: never send more than one acknowledgement per email
        already_sent = (
            db.query(EmailReply)
            .filter(
                EmailReply.email_id == email.id,
                EmailReply.reply_type == "acknowledgement",
                EmailReply.status == "sent",
            )
            .first()
        )
        if already_sent:
            return False, "Acknowledgement already sent for this message"

        if classification is not None and not classification.acknowledgement_required:
            return False, "Classification marked acknowledgement_required=false"

        if email.email_purpose:
            cat = (
                db.query(EmailCategory)
                .filter(
                    EmailCategory.company_id == company.id,
                    EmailCategory.category_type == "purpose",
                    EmailCategory.name == email.email_purpose,
                )
                .first()
            )
            if cat and not cat.auto_ack_enabled:
                return False, f"Auto acknowledgement disabled for category '{email.email_purpose}'"

        return True, "Eligible"

    def select_template(
        self,
        db: Session,
        company: Company,
        product_category: Optional[str],
        email_purpose: Optional[str],
        preferred_template_id=None,
    ) -> Optional[EmailTemplate]:
        templates = (
            db.query(EmailTemplate)
            .filter(
                EmailTemplate.company_id == company.id,
                EmailTemplate.template_type == "acknowledgement",
                EmailTemplate.is_active.is_(True),
            )
            .all()
        )
        if not templates:
            return None

        if preferred_template_id:
            for t in templates:
                if t.id == preferred_template_id:
                    return t

        normalized_prod = CATEGORY_PRODUCT_MAP.get(product_category or "", product_category)

        # 1. Exact purpose + product match
        for t in templates:
            if t.purpose_match == email_purpose and t.category_match in {product_category, normalized_prod} and t.purpose_match and t.category_match:
                return t
        # 2. Purpose match
        for t in templates:
            if email_purpose and t.purpose_match == email_purpose and not t.category_match:
                return t
        # 3. Product match
        for t in templates:
            if product_category and t.category_match in {product_category, normalized_prod} and not t.purpose_match:
                return t
        # 4. Company default
        for t in templates:
            if t.is_default:
                return t
        return templates[0]

    def build_context(self, company: Company, email: Email, classification: Optional[EmailClassification]) -> Dict[str, str]:
        display_name = company.ack_sender_display_name or company.name
        customer_name = (classification.customer_name if classification else None) or email.sender_name
        customer_greeting = customer_name.strip() if customer_name and customer_name.strip() else "Customer"

        product_name = classification.product_name if classification else None
        product_cat = email.product_category
        if product_name:
            product_phrase = product_name
        elif product_cat and product_cat not in {"General Enquiry", "Other Products"}:
            product_phrase = product_cat
        else:
            product_phrase = "your enquiry"

        enquiry_subject_phrase = product_phrase if product_phrase != "your enquiry" else "your enquiry"

        return {
            "company_display_name": display_name,
            "customer_greeting": customer_greeting,
            "product_phrase": product_phrase,
            "enquiry_subject_phrase": enquiry_subject_phrase,
            "company_name": (classification.company_name if classification else None) or "",
            "enquiry_type": email.email_purpose or "General Enquiry",
        }

    def send_acknowledgement(
        self,
        db: Session,
        company: Company,
        account: EmailAccount,
        email: Email,
        classification: Optional[EmailClassification],
        preferred_template_id=None,
        adapter: Optional[EmailProviderAdapter] = None,
    ) -> Optional[EmailReply]:
        eligible, reason = self.is_eligible_for_acknowledgement(db, company, account, email, classification)
        if not eligible:
            if email.ack_status == "pending":
                email.ack_status = "skipped"
                db.flush()
            logger.info("Skipping acknowledgement for email %s: %s", email.id, reason)
            return None

        template = self.select_template(
            db,
            company,
            email.product_category,
            email.email_purpose,
            preferred_template_id=preferred_template_id,
        )
        context = self.build_context(company, email, classification)

        if template:
            subject = render_template_text(template.subject_template, context)
            body_text = render_template_text(template.body_template, context)
            template_id = template.id
        else:
            display_name = company.ack_sender_display_name or company.name
            subject = f"We Have Received Your Enquiry – {display_name}"
            body_text = (
                f"Dear {context['customer_greeting']},\n\n"
                f"Thank you for contacting {display_name}.\n\n"
                f"We have successfully received your email regarding {context['enquiry_subject_phrase']}.\n\n"
                "Our team will review your message and get back to you shortly.\n\n"
                "This is an automatic acknowledgement of receipt.\n\n"
                f"Best regards,\n{display_name}"
            )
            template_id = None

        refs = [*(email.references_header or [])]
        if email.message_id and email.message_id not in refs:
            refs.append(email.message_id)

        reply = EmailReply(
            company_id=company.id,
            email_id=email.id,
            email_account_id=account.id,
            template_id=template_id,
            reply_type="acknowledgement",
            status="queued",
            recipient_email=email.sender_email,
            subject=subject,
            body_text=body_text,
            in_reply_to=email.message_id,
            references_header=refs,
            ai_generated=False,
        )
        db.add(reply)
        db.flush()

        smtp_adapter = adapter or build_adapter_for_account(account)
        outgoing = SMTPOutgoingMessage(
            sender_name=company.ack_sender_display_name or account.sender_name,
            sender_email=account.sender_email,
            recipient_email=email.sender_email,
            cc_emails=[],
            subject=subject,
            body_text=body_text,
            in_reply_to=email.message_id,
            references=refs,
            is_auto_reply=True,
        )

        try:
            msg_id, smtp_resp = smtp_adapter.send_message(outgoing)
            now = datetime.now(timezone.utc)
            reply.status = "sent"
            reply.message_id = msg_id
            reply.smtp_response = smtp_resp
            reply.sent_at = now
            reply.failure_reason = None

            email.ack_status = "sent"
            email.ack_sent_at = now
            email.ack_error = None

            db.add(
                ActivityLog(
                    company_id=company.id,
                    email_id=email.id,
                    customer_id=email.customer_id,
                    event_type="acknowledgement_sent",
                    level="info",
                    message=f"Automatic acknowledgement sent to {email.sender_email}",
                    metadata_json={"template_id": str(template_id) if template_id else None, "smtp_response": smtp_resp},
                )
            )
        except Exception as exc:
            err_msg = str(exc)
            logger.error("Failed to send acknowledgement for email %s: %s", email.id, err_msg)
            reply.status = "failed"
            reply.failure_reason = err_msg[:1000]

            email.ack_status = "failed"
            email.ack_error = err_msg[:1000]

            db.add(
                ActivityLog(
                    company_id=company.id,
                    email_id=email.id,
                    customer_id=email.customer_id,
                    event_type="acknowledgement_failed",
                    level="error",
                    message=f"Acknowledgement SMTP failure for {email.sender_email}: {err_msg}",
                )
            )

        db.flush()
        return reply


acknowledgement_service = AcknowledgementService()
