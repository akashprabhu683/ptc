"""Templates, Automation Rules, Analytics, Activity Logs, and System Health schemas."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class TemplateCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    template_type: Literal["acknowledgement", "reply", "signature"] = "acknowledgement"
    category_match: Optional[str] = Field(default=None, max_length=128)
    purpose_match: Optional[str] = Field(default=None, max_length=128)
    subject_template: str = Field(min_length=1, max_length=512)
    body_template: str = Field(min_length=1, max_length=10000)
    is_default: bool = False
    is_active: bool = True


class TemplateUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    category_match: Optional[str] = Field(default=None, max_length=128)
    purpose_match: Optional[str] = Field(default=None, max_length=128)
    subject_template: Optional[str] = Field(default=None, min_length=1, max_length=512)
    body_template: Optional[str] = Field(default=None, min_length=1, max_length=10000)
    is_default: Optional[bool] = None
    is_active: Optional[bool] = None


class TemplateResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    template_type: str
    category_match: Optional[str] = None
    purpose_match: Optional[str] = None
    subject_template: str
    body_template: str
    is_default: bool
    is_active: bool
    updated_at: datetime


class AutomationRuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    description: Optional[str] = Field(default=None, max_length=1000)
    is_active: bool = True
    priority_order: int = Field(default=100, ge=1, le=1000)
    match_product_category: Optional[str] = Field(default=None, max_length=128)
    match_email_purpose: Optional[str] = Field(default=None, max_length=128)
    match_priority: Optional[Literal["Urgent", "High", "Normal", "Low"]] = None
    send_acknowledgement: bool = True
    template_id: Optional[uuid.UUID] = None
    auto_assign_employee_id: Optional[uuid.UUID] = None
    require_human_review: bool = False
    escalate_if_urgent: bool = True


class AutomationRuleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    description: Optional[str] = Field(default=None, max_length=1000)
    is_active: Optional[bool] = None
    priority_order: Optional[int] = Field(default=None, ge=1, le=1000)
    match_product_category: Optional[str] = Field(default=None, max_length=128)
    match_email_purpose: Optional[str] = Field(default=None, max_length=128)
    match_priority: Optional[Literal["Urgent", "High", "Normal", "Low"]] = None
    send_acknowledgement: Optional[bool] = None
    template_id: Optional[uuid.UUID] = None
    auto_assign_employee_id: Optional[uuid.UUID] = None
    require_human_review: Optional[bool] = None
    escalate_if_urgent: Optional[bool] = None


class AutomationRuleResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    is_active: bool
    priority_order: int
    match_product_category: Optional[str] = None
    match_email_purpose: Optional[str] = None
    match_priority: Optional[str] = None
    send_acknowledgement: bool
    template_id: Optional[uuid.UUID] = None
    auto_assign_employee_id: Optional[uuid.UUID] = None
    require_human_review: bool
    escalate_if_urgent: bool


class AnalyticsOverviewResponse(BaseModel):
    total_emails: int
    new_emails: int
    unread_emails: int
    ai_classified_emails: int
    pending_replies: int
    acknowledgements_sent: int
    urgent_emails: int
    resolved_enquiries: int
    recent_activity: List[Dict[str, Any]] = Field(default_factory=list)


class EmailVolumePoint(BaseModel):
    period: str
    incoming: int
    outgoing: int


class CategoryDemandPoint(BaseModel):
    category: str
    count: int


class EmployeePerformancePoint(BaseModel):
    employee_id: uuid.UUID
    employee_name: str
    assigned_count: int
    pending_count: int
    resolved_count: int
    avg_response_minutes: Optional[float] = None


class ResponsePerformanceResponse(BaseModel):
    avg_response_minutes: Optional[float] = None
    pending_enquiries: int
    resolved_enquiries: int
    employees: List[EmployeePerformancePoint] = Field(default_factory=list)


class SystemHealthResponse(BaseModel):
    database_status: str
    redis_status: str
    celery_worker_status: str
    ai_service_status: str
    supabase_configured: bool
    email_accounts_summary: List[Dict[str, Any]]
    last_successful_sync: Optional[datetime] = None
    last_successful_acknowledgement: Optional[datetime] = None
    recent_errors: List[Dict[str, Any]] = Field(default_factory=list)
