"""Company, Profile, Employee, and ProductCatalog ORM models."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class Company(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    logo_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    default_signature: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # AI Configuration (encrypted key)
    openrouter_api_key_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_model: Mapped[str] = mapped_column(String(255), default="openai/gpt-4o-mini", nullable=False)
    ai_temperature: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("0.10"), nullable=False)
    ai_max_tokens: Mapped[int] = mapped_column(Integer, default=1200, nullable=False)
    ai_confidence_threshold: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("0.70"), nullable=False)
    ai_classification_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ai_reply_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Automation flags
    auto_acknowledgement_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    spam_protection_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    duplicate_protection_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    human_approval_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ack_sender_display_name: Mapped[str] = mapped_column(String(255), default="PTC Trade System", nullable=False)

    employees: Mapped[List["Employee"]] = relationship(back_populates="company", cascade="all, delete-orphan")


class Profile(TimestampMixin, Base):
    __tablename__ = "profiles"
    __table_args__ = (UniqueConstraint("company_id", "email", name="uq_profiles_company_email"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    avatar_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Employee(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "employees"
    __table_args__ = (UniqueConstraint("company_id", "email", name="uq_employees_company_email"),)

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    employee_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="employee")
    department: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    job_title: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_active_enquiries: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    permitted_mailbox_ids: Mapped[List[Any]] = mapped_column(JSONType, default=list, nullable=False)
    password_hash: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="employees")


class ProductCatalogItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "product_catalog"
    __table_args__ = (UniqueConstraint("company_id", "sku", name="uq_product_catalog_company_sku"),)

    company_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    sku: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(128), nullable=False)
    specifications: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    unit: Mapped[str] = mapped_column(String(64), default="unit", nullable=False)
    verified_unit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    moq: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    in_stock: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    availability_status: Mapped[str] = mapped_column(String(32), default="in_stock", nullable=False)
    stock_quantity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    lead_time: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
