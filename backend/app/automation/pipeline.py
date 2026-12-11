"""End-to-End Email Ingestion, Deduplication, AI Classification, Quotation, and Acknowledgement Pipeline."""

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from app.automation.acknowledgement import acknowledgement_service
from app.integrations.ai.classifier import email_classifier
from app.integrations.email.base import EmailProviderAdapter, ParsedEmail
from app.integrations.email.storage import attachment_storage
from app.models import (
    ActivityLog,
    AutomationRule,
    Company,
    Customer,
    Email,
    EmailAccount,
    EmailAssignment,
    EmailAttachment,
    EmailClassification,
    EmailThread,
    QuotationRequest,
)
from app.models.base import ensure_utc

logger = logging.getLogger("maildesk.automation.pipeline")


def normalize_subject(subject: str) -> str:
    cleaned = re.sub(r"^(?:(?:re|fwd|fw)\s*:\s*)+", "", subject or "", flags=re.IGNORECASE).strip()
    return cleaned or "(No Subject)"


class EmailAutomationPipeline:
    """Implements the Section 20 email lifecycle with strict idempotency and failure isolation."""

    def _upsert_customer(self, db: Session, company_id: uuid.UUID, parsed: ParsedEmail) -> Customer:
        sender_email = parsed.sender_email.strip().lower()
        customer = (
            db.query(Customer)
            .filter(Customer.company_id == company_id, Customer.email == sender_email)
            .first()
        )
        now = ensure_utc(parsed.received_at or datetime.now(timezone.utc))
        if not customer:
            customer = Customer(
                company_id=company_id,
                email=sender_email,
                full_name=parsed.sender_name,
                total_emails=1,
                first_contact_at=now,
                last_contact_at=now,
            )
            db.add(customer)
            db.flush()
        else:
            if not customer.full_name and parsed.sender_name:
                customer.full_name = parsed.sender_name
            customer.total_emails = (customer.total_emails or 0) + 1
            if not customer.first_contact_at or now < ensure_utc(customer.first_contact_at):
                customer.first_contact_at = now
            if not customer.last_contact_at or now > ensure_utc(customer.last_contact_at):
                customer.last_contact_at = now
            db.flush()
        return customer

    def _resolve_thread(
        self,
        db: Session,
        company_id: uuid.UUID,
        account_id: uuid.UUID,
        customer_id: uuid.UUID,
        parsed: ParsedEmail,
    ) -> EmailThread:
        thread: Optional[EmailThread] = None

        candidate_msg_ids = []
        if parsed.in_reply_to:
            candidate_msg_ids.append(parsed.in_reply_to)
        candidate_msg_ids.extend(parsed.references or [])

        if candidate_msg_ids:
            existing_email = (
                db.query(Email)
                .filter(Email.company_id == company_id, Email.message_id.in_(candidate_msg_ids))
                .first()
            )
            if existing_email and existing_email.thread_id:
                thread = db.query(EmailThread).filter(EmailThread.id == existing_email.thread_id).first()

        subj_norm = normalize_subject(parsed.subject)
        if not thread:
            thread = EmailThread(
                company_id=company_id,
                email_account_id=account_id,
                customer_id=customer_id,
                subject_normalized=subj_norm[:500],
                root_message_id=parsed.message_id,
                last_message_id=parsed.message_id,
                message_count=1,
                last_activity_at=parsed.received_at,
                status="open",
            )
            db.add(thread)
            db.flush()
        else:
            thread.message_count = (thread.message_count or 0) + 1
            thread.last_message_id = parsed.message_id
            thread.last_activity_at = parsed.received_at
            db.flush()

        return thread

    def _ensure_quotation_request(
        self,
        db: Session,
        company: Company,
        email: Email,
        classification: Optional[EmailClassification],
    ) -> None:
        if email.email_purpose != "Quotation Request":
            return
        existing = db.query(QuotationRequest).filter(QuotationRequest.email_id == email.id).first()
        if existing:
            return

        ref_num = f"QR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(email.id)[:6].upper()}"
        qr = QuotationRequest(
            company_id=company.id,
            email_id=email.id,
            customer_id=email.customer_id,
            assigned_employee_id=email.assigned_employee_id,
            reference_number=ref_num,
            product_name=classification.product_name if classification else None,
            product_category=email.product_category,
            quantity=classification.quantity if classification else None,
            specifications=classification.specifications if classification else [],
            delivery_location=classification.delivery_location if classification else None,
            requested_delivery_date=classification.requested_delivery_date if classification else None,
            additional_requirements=classification.customer_requirements if classification else email.snippet,
            status="pending_review",
        )
        db.add(qr)
        db.flush()

    def _apply_automation_rules(
        self,
        db: Session,
        company: Company,
        email: Email,
    ) -> Optional[AutomationRule]:
        rules = (
            db.query(AutomationRule)
            .filter(AutomationRule.company_id == company.id, AutomationRule.is_active.is_(True))
            .order_by(AutomationRule.priority_order.asc())
            .all()
        )
        matched_rule: Optional[AutomationRule] = None
        for rule in rules:
            if rule.match_product_category and rule.match_product_category != email.product_category:
                continue
            if rule.match_email_purpose and rule.match_email_purpose != email.email_purpose:
                continue
            if rule.match_priority and rule.match_priority != email.priority:
                continue
            matched_rule = rule
            break

        if matched_rule:
            if matched_rule.require_human_review:
                email.requires_human_review = True
            if matched_rule.escalate_if_urgent and email.priority == "Urgent":
                email.requires_human_review = True
                email.is_important = True
            if matched_rule.auto_assign_employee_id and not email.assigned_employee_id:
                email.assigned_employee_id = matched_rule.auto_assign_employee_id
                db.add(
                    EmailAssignment(
                        company_id=company.id,
                        email_id=email.id,
                        assigned_to_employee_id=matched_rule.auto_assign_employee_id,
                        assignment_status="assigned",
                        resolution_status="open",
                        notes=f"Auto-assigned by rule: {matched_rule.name}",
                    )
                )
        db.flush()
        return matched_rule

    def process_incoming_email(
        self,
        db: Session,
        company: Company,
        account: EmailAccount,
        parsed: ParsedEmail,
        smtp_adapter: Optional[EmailProviderAdapter] = None,
    ) -> Tuple[Email, bool]:
        """
        Ingest a parsed incoming email idempotently.
        Returns (email_record, was_newly_created).
        """
        # 1. Duplicate check using (email_account_id, message_id)
        existing = (
            db.query(Email)
            .filter(
                Email.email_account_id == account.id,
                Email.message_id == parsed.message_id,
            )
            .first()
        )
        if existing:
            logger.info("Duplicate email ignored (account=%s, message_id=%s)", account.id, parsed.message_id)
            db.add(
                ActivityLog(
                    company_id=company.id,
                    email_id=existing.id,
                    event_type="duplicate_email_skipped",
                    level="info",
                    message=f"Duplicate Message-ID skipped: {parsed.message_id}",
                )
            )
            db.commit()
            return existing, False

        # 2. Upsert Customer & Resolve Thread
        customer = self._upsert_customer(db, company.id, parsed)
        thread = self._resolve_thread(db, company.id, account.id, customer.id, parsed)

        # 3. Save Original Email FIRST (never lose incoming email even if AI/SMTP fail)
        email = Email(
            company_id=company.id,
            email_account_id=account.id,
            thread_id=thread.id,
            customer_id=customer.id,
            message_id=parsed.message_id,
            imap_uid=parsed.imap_uid,
            in_reply_to=parsed.in_reply_to,
            references_header=parsed.references,
            direction="inbound",
            sender_name=parsed.sender_name,
            sender_email=parsed.sender_email,
            recipient_emails=parsed.recipient_emails,
            cc_emails=parsed.cc_emails,
            subject=parsed.subject[:500],
            body_text=parsed.body_text,
            body_html_sanitized=parsed.body_html_sanitized,
            snippet=parsed.snippet[:500] if parsed.snippet else "",
            raw_headers=parsed.raw_headers,
            received_at=parsed.received_at,
            is_auto_generated=parsed.is_auto_generated or parsed.is_bounce,
            status="new",
            ai_status="pending",
            ack_status="pending",
        )
        db.add(email)
        db.flush()

        # 4. Store attachments safely
        for att in parsed.attachments:
            try:
                bucket, path, checksum = attachment_storage.save_attachment(
                    company_id=company.id,
                    email_id=email.id,
                    filename=att.filename,
                    content_type=att.content_type,
                    data=att.data,
                )
                db.add(
                    EmailAttachment(
                        company_id=company.id,
                        email_id=email.id,
                        filename=att.filename,
                        content_type=att.content_type,
                        file_size_bytes=att.size_bytes,
                        storage_bucket=bucket,
                        storage_path=path,
                        checksum_sha256=checksum,
                        scan_status="clean",
                        extracted_text=att.extracted_text,
                    )
                )
            except Exception as exc:
                logger.error("Attachment storage failed for %s: %s", att.filename, exc)
                db.add(
                    ActivityLog(
                        company_id=company.id,
                        email_id=email.id,
                        event_type="attachment_storage_failed",
                        level="error",
                        message=f"Failed to store attachment '{att.filename}': {exc}",
                    )
                )

        db.add(
            ActivityLog(
                company_id=company.id,
                email_id=email.id,
                customer_id=customer.id,
                event_type="email_received",
                level="info",
                message=f"Received email from {parsed.sender_email}: {parsed.subject}",
            )
        )
        db.commit()
        db.refresh(email)

        # 5. AI Classification (isolated from saving original email)
        classification = email_classifier.classify_email(db, company, email)

        # Update customer metadata if AI extracted company_name or full_name
        if classification:
            if classification.customer_name and not customer.full_name:
                customer.full_name = classification.customer_name
            if classification.company_name and not customer.company_name:
                customer.company_name = classification.company_name

        # 6. Create Quotation Request if classified as Quotation Request
        self._ensure_quotation_request(db, company, email, classification)

        # 7. Evaluate Automation Rules & Send Acknowledgement (isolated from AI/DB save)
        matched_rule = self._apply_automation_rules(db, company, email)
        should_ack = matched_rule.send_acknowledgement if matched_rule else True
        preferred_tpl = matched_rule.template_id if matched_rule else None

        if should_ack:
            acknowledgement_service.send_acknowledgement(
                db=db,
                company=company,
                account=account,
                email=email,
                classification=classification,
                preferred_template_id=preferred_tpl,
                adapter=smtp_adapter,
            )
        else:
            email.ack_status = "skipped"

        db.commit()
        db.refresh(email)
        return email, True


email_pipeline = EmailAutomationPipeline()
