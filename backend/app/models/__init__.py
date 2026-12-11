"""Re-export all ORM models for metadata registration and clean imports."""

from app.models.automation import (
    AIUsageLog,
    ActivityLog,
    AutomationRule,
    EmailProcessingJob,
    EmailTemplate,
)
from app.models.company import Company, Employee, ProductCatalogItem, Profile
from app.models.email import (
    Customer,
    Email,
    EmailAccount,
    EmailAssignment,
    EmailAttachment,
    EmailCategory,
    EmailClassification,
    EmailReply,
    EmailThread,
    InternalNote,
    QuotationRequest,
)

__all__ = [
    "Company",
    "Profile",
    "Employee",
    "ProductCatalogItem",
    "EmailAccount",
    "EmailCategory",
    "Customer",
    "EmailThread",
    "Email",
    "EmailClassification",
    "EmailAttachment",
    "EmailReply",
    "EmailAssignment",
    "InternalNote",
    "QuotationRequest",
    "EmailTemplate",
    "AutomationRule",
    "ActivityLog",
    "EmailProcessingJob",
    "AIUsageLog",
]
