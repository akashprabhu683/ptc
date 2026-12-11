"""Provisions default industrial categories, acknowledgement templates, and automation rules for a company."""

from sqlalchemy.orm import Session

from app.models import AutomationRule, Company, EmailCategory, EmailTemplate

DEFAULT_PRODUCT_SEED = [
    ("Copper Products", "copper-products", "#B45309", 1),
    ("Copper Wires", "copper-wires", "#D97706", 2),
    ("Copper Cables", "copper-cables", "#92400E", 3),
    ("Networking Products", "networking-products", "#0F766E", 4),
    ("Network Switches", "network-switches", "#0D9488", 5),
    ("Network Routers", "network-routers", "#0284C7", 6),
    ("Ethernet Cables", "ethernet-cables", "#0369A1", 7),
    ("Fiber Optic Cables", "fiber-optic-cables", "#2563EB", 8),
    ("Electrical Products", "electrical-products", "#4338CA", 9),
    ("Industrial Equipment", "industrial-equipment", "#334155", 10),
    ("Accessories", "accessories", "#475569", 11),
    ("General Enquiry", "general-enquiry", "#64748B", 12),
    ("Other Products", "other-products", "#6B7280", 13),
]

DEFAULT_PURPOSE_SEED = [
    ("Product Enquiry", "product-enquiry", "#1D4ED8", True, 1),
    ("Quotation Request", "quotation-request", "#0F766E", True, 2),
    ("Purchase Order", "purchase-order", "#15803D", True, 3),
    ("Order Confirmation", "order-confirmation", "#16A34A", True, 4),
    ("Payment Enquiry", "payment-enquiry", "#CA8A04", True, 5),
    ("Invoice", "invoice", "#A16207", False, 6),
    ("Shipping and Delivery", "shipping-and-delivery", "#0284C7", True, 7),
    ("Technical Support", "technical-support", "#EA580C", True, 8),
    ("Complaint", "complaint", "#DC2626", True, 9),
    ("Partnership", "partnership", "#4F46E5", True, 10),
    ("Follow-up", "follow-up", "#475569", False, 11),
    ("General Communication", "general-communication", "#64748B", True, 12),
    ("Spam", "spam", "#991B1B", False, 13),
]

DEFAULT_ACK_TEMPLATES = [
    (
        "Default Acknowledgement",
        "ack-default",
        None,
        None,
        "We Have Received Your Enquiry – {{company_display_name}}",
        (
            "Dear {{customer_greeting}},\n\n"
            "Thank you for contacting {{company_display_name}}.\n\n"
            "We have successfully received your email regarding {{enquiry_subject_phrase}}.\n\n"
            "Our team will review your message and get back to you shortly.\n\n"
            "This is an automatic acknowledgement of receipt.\n\n"
            "Best regards,\n"
            "{{company_display_name}}"
        ),
        True,
    ),
    (
        "Copper Product Enquiries",
        "ack-copper-products",
        "Copper Products",
        None,
        "We Have Received Your Enquiry – {{company_display_name}}",
        (
            "Dear {{customer_greeting}},\n\n"
            "Thank you for contacting {{company_display_name}}.\n\n"
            "We have successfully received your enquiry regarding {{product_phrase}}.\n\n"
            "Our copper & electrical sales team will review your requirements and get back to you shortly.\n\n"
            "This is an automatic acknowledgement of receipt.\n\n"
            "Best regards,\n"
            "{{company_display_name}}"
        ),
        False,
    ),
    (
        "Networking Product Enquiries",
        "ack-networking-products",
        "Networking Products",
        None,
        "We Have Received Your Enquiry – {{company_display_name}}",
        (
            "Dear {{customer_greeting}},\n\n"
            "Thank you for contacting {{company_display_name}}.\n\n"
            "We have successfully received your enquiry regarding {{product_phrase}}.\n\n"
            "Our networking equipment team will review your specifications and get back to you shortly.\n\n"
            "This is an automatic acknowledgement of receipt.\n\n"
            "Best regards,\n"
            "{{company_display_name}}"
        ),
        False,
    ),
    (
        "Quotation Requests",
        "ack-quotation-request",
        None,
        "Quotation Request",
        "Quotation Request Received – {{company_display_name}}",
        (
            "Dear {{customer_greeting}},\n\n"
            "Thank you for contacting {{company_display_name}}.\n\n"
            "We have successfully received your quotation request regarding {{product_phrase}}.\n\n"
            "Our commercial sales team will review your requirements and get back to you shortly.\n\n"
            "This is an automatic acknowledgement of receipt.\n\n"
            "Best regards,\n"
            "{{company_display_name}}"
        ),
        False,
    ),
    (
        "Purchase Orders",
        "ack-purchase-order",
        None,
        "Purchase Order",
        "Purchase Order Correspondence Received – {{company_display_name}}",
        (
            "Dear {{customer_greeting}},\n\n"
            "Thank you for contacting {{company_display_name}}.\n\n"
            "We have successfully received your purchase order correspondence.\n\n"
            "Our order processing team will review the details and confirm next steps with you shortly.\n\n"
            "This is an automatic acknowledgement of receipt.\n\n"
            "Best regards,\n"
            "{{company_display_name}}"
        ),
        False,
    ),
    (
        "Technical Support",
        "ack-technical-support",
        None,
        "Technical Support",
        "Technical Support Request Received – {{company_display_name}}",
        (
            "Dear {{customer_greeting}},\n\n"
            "Thank you for contacting {{company_display_name}}.\n\n"
            "We have successfully received your technical support request.\n\n"
            "Our engineering support team will review your message and respond shortly.\n\n"
            "This is an automatic acknowledgement of receipt.\n\n"
            "Best regards,\n"
            "{{company_display_name}}"
        ),
        False,
    ),
    (
        "Complaints",
        "ack-complaint",
        None,
        "Complaint",
        "We Have Received Your Feedback – {{company_display_name}}",
        (
            "Dear {{customer_greeting}},\n\n"
            "Thank you for contacting {{company_display_name}}.\n\n"
            "We have received your message and escalated it for priority review by our customer care and quality team.\n\n"
            "A representative will reach out to you shortly.\n\n"
            "This is an automatic acknowledgement of receipt.\n\n"
            "Best regards,\n"
            "{{company_display_name}}"
        ),
        False,
    ),
    (
        "Partnership Enquiries",
        "ack-partnership",
        None,
        "Partnership",
        "Partnership Enquiry Received – {{company_display_name}}",
        (
            "Dear {{customer_greeting}},\n\n"
            "Thank you for contacting {{company_display_name}}.\n\n"
            "We have received your partnership enquiry. Our business development team will review your message and respond shortly.\n\n"
            "This is an automatic acknowledgement of receipt.\n\n"
            "Best regards,\n"
            "{{company_display_name}}"
        ),
        False,
    ),
]


def seed_company_defaults(db: Session, company: Company) -> None:
    """Create default product/purpose categories, acknowledgement templates, and automation rule."""
    existing_cat = db.query(EmailCategory).filter(EmailCategory.company_id == company.id).first()
    if not existing_cat:
        for name, slug, color, order in DEFAULT_PRODUCT_SEED:
            db.add(
                EmailCategory(
                    company_id=company.id,
                    name=name,
                    slug=slug,
                    category_type="product",
                    color=color,
                    is_system_default=True,
                    sort_order=order,
                )
            )
        for name, slug, color, auto_ack, order in DEFAULT_PURPOSE_SEED:
            db.add(
                EmailCategory(
                    company_id=company.id,
                    name=name,
                    slug=slug,
                    category_type="purpose",
                    color=color,
                    is_system_default=True,
                    auto_ack_enabled=auto_ack,
                    sort_order=order,
                )
            )

    existing_tpl = db.query(EmailTemplate).filter(EmailTemplate.company_id == company.id).first()
    default_tpl_id = None
    if not existing_tpl:
        for name, slug, cat_match, purp_match, subj, body, is_def in DEFAULT_ACK_TEMPLATES:
            tpl = EmailTemplate(
                company_id=company.id,
                name=name,
                slug=slug,
                template_type="acknowledgement",
                category_match=cat_match,
                purpose_match=purp_match,
                subject_template=subj,
                body_template=body,
                is_default=is_def,
                is_active=True,
            )
            db.add(tpl)
            db.flush()
            if is_def:
                default_tpl_id = tpl.id

    existing_rule = db.query(AutomationRule).filter(AutomationRule.company_id == company.id).first()
    if not existing_rule:
        db.add(
            AutomationRule(
                company_id=company.id,
                name="Default Customer Enquiry Acknowledgement",
                description="Automatically acknowledge genuine customer enquiries when category permits.",
                is_active=True,
                priority_order=100,
                send_acknowledgement=True,
                template_id=default_tpl_id,
                require_human_review=False,
                escalate_if_urgent=True,
            )
        )
    db.flush()
