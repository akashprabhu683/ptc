"""Strict Pydantic schemas for AI email classification and reply generation."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

VALID_PRIORITIES = ("Urgent", "High", "Normal", "Low")


class AIClassificationOutput(BaseModel):
    product_category: str = Field(min_length=1, max_length=128)
    email_category: str = Field(min_length=1, max_length=128)
    purpose_labels: List[str] = Field(default_factory=list)
    intent: str = Field(min_length=1, max_length=500)
    priority: Literal["Urgent", "High", "Normal", "Low"] = "Normal"
    customer_name: Optional[str] = None
    company_name: Optional[str] = None
    product_name: Optional[str] = None
    quantity: Optional[str] = None
    specifications: List[str] = Field(default_factory=list)
    delivery_location: Optional[str] = None
    requested_delivery_date: Optional[str] = None
    budget: Optional[str] = None
    customer_requirements: str = Field(min_length=1, max_length=2000)
    recommended_action: str = Field(min_length=1, max_length=1000)
    confidence: float = Field(ge=0.0, le=1.0)
    requires_human_review: bool = True
    acknowledgement_required: bool = True

    @field_validator("specifications", "purpose_labels", mode="before")
    @classmethod
    def coerce_list_of_strings(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            return [v] if v.strip() else []
        if isinstance(v, list):
            return [str(item).strip() for item in v if item is not None and str(item).strip()]
        return []

    @field_validator("quantity", "customer_name", "company_name", "product_name", "delivery_location", "requested_delivery_date", "budget", mode="before")
    @classmethod
    def coerce_optional_str(cls, v):
        if v is None:
            return None
        s = str(v).strip()
        if not s or s.lower() in {"null", "none", "n/a", "unknown"}:
            return None
        return s


class AIGenerateReplyRequest(BaseModel):
    tone: Literal["professional", "concise", "detailed"] = "professional"
    additional_instructions: Optional[str] = Field(default=None, max_length=1000)
    verified_pricing_note: Optional[str] = Field(default=None, max_length=1000)


class AIRegenerateReplyRequest(BaseModel):
    current_draft: str = Field(min_length=1, max_length=10000)
    mode: Literal["regenerate", "shorter", "more_professional"] = "regenerate"
    additional_instructions: Optional[str] = Field(default=None, max_length=1000)


class AIReplyOutput(BaseModel):
    reply_id: str
    subject: str
    body_text: str
    missing_info_questions: List[str] = Field(default_factory=list)
    model_used: str
