"""Email, Thread, Category, Classification, Attachment, Customer, Reply, Assignment, Note, Quotation models."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONType, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class EmailAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "email_accounts"
    __table_args__ = (UniqueConstraint("company_id", "email_address", name="uq_email_accounts_company_addr"),)

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    account_name: Mapped[str] = mapped_column(String(255), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)  # gmail | microsoft_365 | custom_imap
    email_address: Mapped[str] = mapped_column(String(255), nullable=False)
    sender_name: Mapped[str] = mapped_column(String(255), nullable=False)
    sender_email: Mapped[str] = mapped_column(String(255), nullable=False)

    imap_host: Mapped[str] = mapped_column(String(255), nullable=False)
    imap_port: Mapped[int] = mapped_column(Integer, default=993, nullable=False)
    imap_security: Mapped[str] = mapped_column(String(32), default="ssl_tls", nullable=False)
    imap_username: Mapped[str] = mapped_column(String(255), nullable=False)
    imap_password_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    imap_folder: Mapped[str] = mapped_column(String(128), default="INBOX", nullable=False)
    imap_idle_supported: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    smtp_host: Mapped[str] = mapped_column(String(255), nullable=False)
    smtp_port: Mapped[int] = mapped_column(Integer, default=465, nullable=False)
    smtp_security: Mapped[str] = mapped_column(String(32), default="ssl_tls", nullable=False)
    smtp_auth_method: Mapped[str] = mapped_column(String(32), default="password", nullable=False)
    smtp_username: Mapped[str] = mapped_column(String(255), nullable=False)
    smtp_password_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    oauth_tokens_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    polling_interval_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    last_uid_synced: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    connection_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class EmailCategory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "email_categories"
    __table_args__ = (UniqueConstraint("company_id", "category_type", "slug", name="uq_email_categories_company_type_slug"),)

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    slug: Mapped[str] = mapped_column(String(128), nullable=False)
    category_type: Mapped[str] = mapped_column(String(32), nullable=False)  # product | purpose
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    color: Mapped[str] = mapped_column(String(32), default="#1E3A5F", nullable=False)
    is_system_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_ack_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Customer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "customers"
    __table_args__ = (UniqueConstraint("company_id", "email", name="uq_customers_company_email"),)

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    total_emails: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    first_contact_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_contact_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    assigned_employee_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column("metadata", JSONType, default=dict, nullable=False)
    merged_into_customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True)


class EmailThread(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "email_threads"

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    email_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("email_accounts.id", ondelete="SET NULL"), nullable=True)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True)
    subject_normalized: Mapped[str] = mapped_column(String(512), nullable=False)
    root_message_id: Mapped[Optional[str]] = mapped_column(String(512), nullable=True, index=True)
    last_message_id: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    message_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)


class Email(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "emails"
    __table_args__ = (UniqueConstraint("email_account_id", "message_id", name="uq_emails_account_message_id"),)

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    email_account_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=False)
    thread_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("email_threads.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True)
    assigned_employee_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)

    message_id: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    imap_uid: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    in_reply_to: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    references_header: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    direction: Mapped[str] = mapped_column(String(16), default="inbound", nullable=False)
    sender_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sender_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    recipient_emails: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    cc_emails: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    subject: Mapped[str] = mapped_column(String(512), default="(No Subject)", nullable=False, index=True)
    body_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    body_html_sanitized: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    snippet: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    raw_headers: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    product_category: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    email_purpose: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    purpose_labels: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="Normal", nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="new", nullable=False, index=True)
    ai_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    ack_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    ack_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ack_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_important: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_spam: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_auto_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    first_replied_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    classification: Mapped[Optional["EmailClassification"]] = relationship(back_populates="email", uselist=False, cascade="all, delete-orphan")
    attachments: Mapped[List["EmailAttachment"]] = relationship(back_populates="email", cascade="all, delete-orphan")
    replies: Mapped[List["EmailReply"]] = relationship(back_populates="email", cascade="all, delete-orphan")


class EmailClassification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "email_classifications"
    __table_args__ = (UniqueConstraint("email_id", name="uq_email_classifications_email_id"),)

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    email_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("emails.id", ondelete="CASCADE"), nullable=False)
    model_used: Mapped[str] = mapped_column(String(255), nullable=False)
    product_category: Mapped[str] = mapped_column(String(128), nullable=False)
    email_category: Mapped[str] = mapped_column(String(128), nullable=False)
    purpose_labels: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    intent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(String(32), nullable=False)
    customer_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    product_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    quantity: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    specifications: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    delivery_location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    requested_delivery_date: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    budget: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    customer_requirements: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recommended_action: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), default=Decimal("0.000"), nullable=False)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    acknowledgement_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    raw_output: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    is_manual_override: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    overridden_by_employee_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    email: Mapped["Email"] = relationship(back_populates="classification")


class EmailAttachment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "email_attachments"

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    email_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("emails.id", ondelete="CASCADE"), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    content_type: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    storage_bucket: Mapped[str] = mapped_column(String(128), default="email-attachments", nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    scan_status: Mapped[str] = mapped_column(String(32), default="clean", nullable=False)
    extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    email: Mapped["Email"] = relationship(back_populates="attachments")


class EmailReply(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "email_replies"

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    email_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("emails.id", ondelete="CASCADE"), nullable=False, index=True)
    email_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("email_accounts.id", ondelete="SET NULL"), nullable=True)
    employee_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True)
    template_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("email_templates.id", ondelete="SET NULL"), nullable=True)
    reply_type: Mapped[str] = mapped_column(String(32), nullable=False)  # acknowledgement | employee_reply | quotation_reply | ai_draft
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)  # draft | queued | sent | failed
    recipient_email: Mapped[str] = mapped_column(String(255), nullable=False)
    cc_emails: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    subject: Mapped[str] = mapped_column(String(512), nullable=False)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    body_html: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    message_id: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    in_reply_to: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    references_header: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    smtp_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    email: Mapped["Email"] = relationship(back_populates="replies")


class EmailAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "email_assignments"

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    email_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("emails.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_to_employee_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_by_employee_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True)
    assignment_status: Mapped[str] = mapped_column(String(32), default="assigned", nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class InternalNote(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "internal_notes"

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    email_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("emails.id", ondelete="CASCADE"), nullable=True, index=True)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=True, index=True)
    author_employee_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    note_text: Mapped[str] = mapped_column(Text, nullable=False)


class QuotationRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "quotation_requests"
    __table_args__ = (
        UniqueConstraint("email_id", name="uq_quotation_requests_email_id"),
        UniqueConstraint("company_id", "reference_number", name="uq_quotation_requests_company_ref"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    email_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("emails.id", ondelete="CASCADE"), nullable=False)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True)
    assigned_employee_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True)
    reference_number: Mapped[str] = mapped_column(String(64), nullable=False)
    product_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    product_category: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    quantity: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    specifications: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    delivery_location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    requested_delivery_date: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    additional_requirements: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    unit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    total_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    commercial_terms: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lead_time: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    validity_days: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    quotation_draft: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending_review", nullable=False)
    approved_by_employee_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
