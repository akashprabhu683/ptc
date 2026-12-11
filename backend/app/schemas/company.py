"""Company, AI settings, Employee, and ProductCatalog Pydantic schemas."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class CompanySettingsResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    logo_url: Optional[str] = None
    address: Optional[str] = None
    website: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    default_signature: Optional[str] = None
    # AI settings (never expose raw API key!)
    has_openrouter_api_key: bool
    openrouter_api_key_masked: str = ""
    ai_model: str
    ai_temperature: float
    ai_max_tokens: int
    ai_confidence_threshold: float
    ai_classification_enabled: bool
    ai_reply_enabled: bool
    # Automation settings
    auto_acknowledgement_enabled: bool
    spam_protection_enabled: bool
    duplicate_protection_enabled: bool
    human_approval_required: bool
    ack_sender_display_name: str


class CompanyProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    logo_url: Optional[str] = Field(default=None, max_length=1000)
    address: Optional[str] = Field(default=None, max_length=1000)
    website: Optional[str] = Field(default=None, max_length=255)
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = Field(default=None, max_length=64)
    default_signature: Optional[str] = Field(default=None, max_length=2000)


class AISettingsUpdate(BaseModel):
    openrouter_api_key: Optional[str] = Field(default=None, max_length=512)
    ai_model: Optional[str] = Field(default=None, min_length=2, max_length=255)
    ai_temperature: Optional[float] = Field(default=None, ge=0.0, le=1.5)
    ai_max_tokens: Optional[int] = Field(default=None, ge=100, le=8000)
    ai_confidence_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    ai_classification_enabled: Optional[bool] = None
    ai_reply_enabled: Optional[bool] = None


class AutomationSettingsUpdate(BaseModel):
    auto_acknowledgement_enabled: Optional[bool] = None
    spam_protection_enabled: Optional[bool] = None
    duplicate_protection_enabled: Optional[bool] = None
    human_approval_required: Optional[bool] = None
    ack_sender_display_name: Optional[str] = Field(default=None, min_length=2, max_length=255)


class EmployeeCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    role: Literal["owner", "admin", "manager", "employee"] = "employee"
    department: Optional[str] = Field(default=None, max_length=128)
    phone: Optional[str] = Field(default=None, max_length=64)
    job_title: Optional[str] = Field(default=None, max_length=128)
    password: str = Field(min_length=8, max_length=128)
    permitted_mailbox_ids: List[str] = Field(default_factory=list)


class EmployeeUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    role: Optional[Literal["owner", "admin", "manager", "employee"]] = None
    department: Optional[str] = Field(default=None, max_length=128)
    phone: Optional[str] = Field(default=None, max_length=64)
    job_title: Optional[str] = Field(default=None, max_length=128)
    is_active: Optional[bool] = None
    max_active_enquiries: Optional[int] = Field(default=None, ge=1, le=500)
    permitted_mailbox_ids: Optional[List[str]] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)


class EmployeeResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    full_name: str
    email: EmailStr
    role: str
    department: Optional[str] = None
    phone: Optional[str] = None
    job_title: Optional[str] = None
    is_active: bool
    max_active_enquiries: int
    permitted_mailbox_ids: List[str] = Field(default_factory=list)
    assigned_count: int = 0
    pending_count: int = 0
    resolved_count: int = 0
    urgent_count: int = 0
    avg_response_minutes: Optional[float] = None
    created_at: datetime


class ProductCatalogCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=2, max_length=255)
    category: str = Field(min_length=2, max_length=128)
    specifications: Optional[str] = None
    unit: str = Field(default="unit", max_length=64)
    verified_unit_price: Optional[Decimal] = Field(default=None, ge=0)
    currency: str = Field(default="USD", max_length=16)
    moq: Optional[int] = Field(default=None, ge=1)
    in_stock: bool = True
    availability_status: Literal["in_stock", "low_stock", "out_of_stock", "made_to_order"] = "in_stock"
    stock_quantity: Optional[int] = Field(default=None, ge=0)
    lead_time: Optional[str] = Field(default=None, max_length=128)


class ProductCatalogUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    category: Optional[str] = Field(default=None, min_length=2, max_length=128)
    specifications: Optional[str] = None
    unit: Optional[str] = Field(default=None, max_length=64)
    verified_unit_price: Optional[Decimal] = Field(default=None, ge=0)
    currency: Optional[str] = Field(default=None, max_length=16)
    moq: Optional[int] = Field(default=None, ge=1)
    in_stock: Optional[bool] = None
    availability_status: Optional[Literal["in_stock", "low_stock", "out_of_stock", "made_to_order"]] = None
    stock_quantity: Optional[int] = Field(default=None, ge=0)
    lead_time: Optional[str] = Field(default=None, max_length=128)


class ProductCatalogResponse(BaseModel):
    id: uuid.UUID
    sku: str
    name: str
    category: str
    specifications: Optional[str] = None
    unit: str
    verified_unit_price: Optional[Decimal] = None
    currency: str
    moq: Optional[int] = None
    in_stock: bool
    availability_status: str = "in_stock"
    stock_quantity: Optional[int] = None
    lead_time: Optional[str] = None
    is_active: bool
