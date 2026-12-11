"""Email inbox, detail, reply, customer, category, and quotation schemas."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class EmailClassificationSummary(BaseModel):
    id: uuid.UUID
    model_used: str
    product_category: str
    email_category: str
    purpose_labels: List[str] = Field(default_factory=list)
    intent: Optional[str] = None
    priority: str
    customer_name: Optional[str] = None
    company_name: Optional[str] = None
    product_name: Optional[str] = None
    quantity: Optional[str] = None
    specifications: List[str] = Field(default_factory=list)
    delivery_location: Optional[str] = None
    requested_delivery_date: Optional[str] = None
    budget: Optional[str] = None
    customer_requirements: Optional[str] = None
    recommended_action: Optional[str] = None
    confidence: float
    requires_human_review: bool
    acknowledgement_required: bool
    is_manual_override: bool
    error_message: Optional[str] = None


class EmailAttachmentSummary(BaseModel):
    id: uuid.UUID
    filename: str
    content_type: str
    file_size_bytes: int
    scan_status: str
    has_extracted_text: bool = False
    created_at: datetime


class ReplyResponse(BaseModel):
    id: uuid.UUID
    email_id: uuid.UUID
    employee_id: Optional[uuid.UUID] = None
    reply_type: str
    status: str
    recipient_email: str
    cc_emails: List[str] = Field(default_factory=list)
    subject: str
    body_text: str
    ai_generated: bool
    smtp_response: Optional[str] = None
    failure_reason: Optional[str] = None
    sent_at: Optional[datetime] = None
    created_at: datetime


class InternalNoteCreate(BaseModel):
    note_text: str = Field(min_length=1, max_length=4000)


class InternalNoteResponse(BaseModel):
    id: uuid.UUID
    author_employee_id: uuid.UUID
    author_name: Optional[str] = None
    note_text: str
    created_at: datetime


class EmailListItem(BaseModel):
    id: uuid.UUID
    email_account_id: uuid.UUID
    thread_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    assigned_employee_id: Optional[uuid.UUID] = None
    assigned_employee_name: Optional[str] = None
    message_id: str
    direction: str
    sender_name: Optional[str] = None
    sender_email: str
    subject: str
    snippet: Optional[str] = None
    received_at: datetime
    product_category: Optional[str] = None
    email_purpose: Optional[str] = None
    purpose_labels: List[str] = Field(default_factory=list)
    priority: str
    status: str
    ai_status: str
    ack_status: str
    is_read: bool
    is_important: bool
    is_archived: bool
    is_spam: bool
    requires_human_review: bool
    attachment_count: int = 0


class EmailListResponse(BaseModel):
    items: List[EmailListItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class CustomerSummary(BaseModel):
    id: uuid.UUID
    email: str
    full_name: Optional[str] = None
    company_name: Optional[str] = None
    phone: Optional[str] = None
    country: Optional[str] = None
    total_emails: int
    first_contact_at: Optional[datetime] = None
    last_contact_at: Optional[datetime] = None
    assigned_employee_id: Optional[uuid.UUID] = None
    notes: Optional[str] = None


class ThreadMessageSummary(BaseModel):
    id: uuid.UUID
    direction: str
    sender_name: Optional[str] = None
    sender_email: str
    subject: str
    body_text: str
    received_at: datetime


class EmailDetailResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    email_account_id: uuid.UUID
    thread_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    assigned_employee_id: Optional[uuid.UUID] = None
    assigned_employee_name: Optional[str] = None
    message_id: str
    in_reply_to: Optional[str] = None
    direction: str
    sender_name: Optional[str] = None
    sender_email: str
    recipient_emails: List[str] = Field(default_factory=list)
    cc_emails: List[str] = Field(default_factory=list)
    subject: str
    body_text: str
    body_html_sanitized: Optional[str] = None
    received_at: datetime
    product_category: Optional[str] = None
    email_purpose: Optional[str] = None
    purpose_labels: List[str] = Field(default_factory=list)
    priority: str
    status: str
    ai_status: str
    ack_status: str
    ack_sent_at: Optional[datetime] = None
    ack_error: Optional[str] = None
    is_read: bool
    is_important: bool
    is_archived: bool
    is_spam: bool
    requires_human_review: bool
    classification: Optional[EmailClassificationSummary] = None
    customer: Optional[CustomerSummary] = None
    attachments: List[EmailAttachmentSummary] = Field(default_factory=list)
    replies: List[ReplyResponse] = Field(default_factory=list)
    thread_messages: List[ThreadMessageSummary] = Field(default_factory=list)
    internal_notes: List[InternalNoteResponse] = Field(default_factory=list)


class EmailUpdateRequest(BaseModel):
    product_category: Optional[str] = Field(default=None, max_length=128)
    email_purpose: Optional[str] = Field(default=None, max_length=128)
    priority: Optional[Literal["Urgent", "High", "Normal", "Low"]] = None
    status: Optional[Literal["new", "pending_reply", "replied", "resolved", "archived", "spam"]] = None
    is_important: Optional[bool] = None
    is_spam: Optional[bool] = None
    requires_human_review: Optional[bool] = None


class EmailReadRequest(BaseModel):
    is_read: bool = True


class EmailAssignRequest(BaseModel):
    employee_id: uuid.UUID
    notes: Optional[str] = Field(default=None, max_length=1000)
    escalate: bool = False


class BulkEmailActionRequest(BaseModel):
    email_ids: List[uuid.UUID] = Field(min_length=1, max_length=100)
    action: Literal["mark_read", "mark_unread", "archive", "delete"]


class ReplyDraftRequest(BaseModel):
    email_id: uuid.UUID
    reply_id: Optional[uuid.UUID] = None
    subject: str = Field(min_length=1, max_length=512)
    body_text: str = Field(min_length=1, max_length=20000)
    cc_emails: List[EmailStr] = Field(default_factory=list)
    ai_generated: bool = False


class ReplySendRequest(BaseModel):
    email_id: uuid.UUID
    reply_id: Optional[uuid.UUID] = None
    subject: str = Field(min_length=1, max_length=512)
    body_text: str = Field(min_length=1, max_length=20000)
    cc_emails: List[EmailStr] = Field(default_factory=list)
    reply_type: Literal["employee_reply", "quotation_reply"] = "employee_reply"
    explicit_approval: bool = True


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=128)
    category_type: Literal["product", "purpose"]
    description: Optional[str] = Field(default=None, max_length=500)
    color: str = Field(default="#1E3A5F", max_length=32)
    auto_ack_enabled: bool = True


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=128)
    description: Optional[str] = Field(default=None, max_length=500)
    color: Optional[str] = Field(default=None, max_length=32)
    is_active: Optional[bool] = None
    auto_ack_enabled: Optional[bool] = None
    sort_order: Optional[int] = None


class CategoryResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    category_type: str
    description: Optional[str] = None
    color: str
    is_system_default: bool
    is_active: bool
    auto_ack_enabled: bool
    sort_order: int


class CustomerCreateRequest(BaseModel):
    email: EmailStr
    full_name: Optional[str] = Field(default=None, max_length=255)
    company_name: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=64)
    country: Optional[str] = Field(default=None, max_length=128)
    notes: Optional[str] = Field(default=None, max_length=4000)
    assigned_employee_id: Optional[uuid.UUID] = None


class CustomerUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=255)
    company_name: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=64)
    country: Optional[str] = Field(default=None, max_length=128)
    notes: Optional[str] = Field(default=None, max_length=4000)
    assigned_employee_id: Optional[uuid.UUID] = None


class CustomerMergeRequest(BaseModel):
    target_customer_id: uuid.UUID


class CustomerDetailResponse(CustomerSummary):
    emails: List[EmailListItem] = Field(default_factory=list)
    quotations: List[Dict[str, Any]] = Field(default_factory=list)
    internal_notes: List[InternalNoteResponse] = Field(default_factory=list)


class QuotationUpdateRequest(BaseModel):
    product_name: Optional[str] = Field(default=None, max_length=255)
    quantity: Optional[str] = Field(default=None, max_length=128)
    specifications: Optional[List[str]] = None
    delivery_location: Optional[str] = Field(default=None, max_length=255)
    requested_delivery_date: Optional[str] = Field(default=None, max_length=128)
    unit_price: Optional[Decimal] = Field(default=None, ge=0)
    currency: Optional[str] = Field(default=None, max_length=16)
    total_price: Optional[Decimal] = Field(default=None, ge=0)
    commercial_terms: Optional[str] = Field(default=None, max_length=4000)
    lead_time: Optional[str] = Field(default=None, max_length=128)
    validity_days: Optional[int] = Field(default=None, ge=1, le=365)
    quotation_draft: Optional[str] = Field(default=None, max_length=20000)
    status: Optional[Literal["pending_review", "in_preparation", "draft_ready", "approved", "sent", "declined"]] = None


class QuotationResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    email_id: uuid.UUID
    customer_id: Optional[uuid.UUID] = None
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    customer_company: Optional[str] = None
    assigned_employee_id: Optional[uuid.UUID] = None
    reference_number: str
    product_name: Optional[str] = None
    product_category: Optional[str] = None
    quantity: Optional[str] = None
    specifications: List[str] = Field(default_factory=list)
    delivery_location: Optional[str] = None
    requested_delivery_date: Optional[str] = None
    additional_requirements: Optional[str] = None
    unit_price: Optional[Decimal] = None
    currency: str
    total_price: Optional[Decimal] = None
    commercial_terms: Optional[str] = None
    lead_time: Optional[str] = None
    validity_days: int
    quotation_draft: Optional[str] = None
    status: str
    approved_at: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    created_at: datetime
