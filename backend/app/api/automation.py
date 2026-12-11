"""Automation rules and email templates management endpoints."""

import re
import uuid
from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.automation.acknowledgement import render_template_text
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user, require_admin
from app.models import AutomationRule, EmailTemplate
from app.schemas.automation import (
    AutomationRuleCreate,
    AutomationRuleResponse,
    AutomationRuleUpdate,
    TemplateCreate,
    TemplateResponse,
    TemplateUpdate,
)

router = APIRouter(tags=["Automation & Templates"])


@router.get("/automation/rules", response_model=List[AutomationRuleResponse])
def list_automation_rules(
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rules = (
        db.query(AutomationRule)
        .filter(AutomationRule.company_id == ctx.company_id)
        .order_by(AutomationRule.priority_order.asc())
        .all()
    )
    return [
        AutomationRuleResponse(
            id=r.id,
            name=r.name,
            description=r.description,
            is_active=r.is_active,
            priority_order=r.priority_order,
            match_product_category=r.match_product_category,
            match_email_purpose=r.match_email_purpose,
            match_priority=r.match_priority,
            send_acknowledgement=r.send_acknowledgement,
            template_id=r.template_id,
            auto_assign_employee_id=r.auto_assign_employee_id,
            require_human_review=r.require_human_review,
            escalate_if_urgent=r.escalate_if_urgent,
        )
        for r in rules
    ]


@router.post("/automation/rules", response_model=AutomationRuleResponse, status_code=status.HTTP_201_CREATED)
def create_automation_rule(
    payload: AutomationRuleCreate,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rule = AutomationRule(company_id=ctx.company_id, **payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return AutomationRuleResponse(
        id=rule.id,
        name=rule.name,
        description=rule.description,
        is_active=rule.is_active,
        priority_order=rule.priority_order,
        match_product_category=rule.match_product_category,
        match_email_purpose=rule.match_email_purpose,
        match_priority=rule.match_priority,
        send_acknowledgement=rule.send_acknowledgement,
        template_id=rule.template_id,
        auto_assign_employee_id=rule.auto_assign_employee_id,
        require_human_review=rule.require_human_review,
        escalate_if_urgent=rule.escalate_if_urgent,
    )


@router.patch("/automation/rules/{rule_id}", response_model=AutomationRuleResponse)
def update_automation_rule(
    rule_id: uuid.UUID,
    payload: AutomationRuleUpdate,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rule = (
        db.query(AutomationRule)
        .filter(AutomationRule.id == rule_id, AutomationRule.company_id == ctx.company_id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation rule not found")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rule, k, v)
    db.commit()
    db.refresh(rule)
    return AutomationRuleResponse(
        id=rule.id,
        name=rule.name,
        description=rule.description,
        is_active=rule.is_active,
        priority_order=rule.priority_order,
        match_product_category=rule.match_product_category,
        match_email_purpose=rule.match_email_purpose,
        match_priority=rule.match_priority,
        send_acknowledgement=rule.send_acknowledgement,
        template_id=rule.template_id,
        auto_assign_employee_id=rule.auto_assign_employee_id,
        require_human_review=rule.require_human_review,
        escalate_if_urgent=rule.escalate_if_urgent,
    )


@router.delete("/automation/rules/{rule_id}")
def delete_automation_rule(
    rule_id: uuid.UUID,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rule = (
        db.query(AutomationRule)
        .filter(AutomationRule.id == rule_id, AutomationRule.company_id == ctx.company_id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation rule not found")
    db.delete(rule)
    db.commit()
    return {"message": "Rule deleted"}


@router.get("/templates", response_model=List[TemplateResponse])
def list_templates(
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    templates = (
        db.query(EmailTemplate)
        .filter(EmailTemplate.company_id == ctx.company_id)
        .order_by(EmailTemplate.template_type.asc(), EmailTemplate.is_default.desc(), EmailTemplate.name.asc())
        .all()
    )
    return [
        TemplateResponse(
            id=t.id,
            name=t.name,
            slug=t.slug,
            template_type=t.template_type,
            category_match=t.category_match,
            purpose_match=t.purpose_match,
            subject_template=t.subject_template,
            body_template=t.body_template,
            is_default=t.is_default,
            is_active=t.is_active,
            updated_at=t.updated_at,
        )
        for t in templates
    ]


@router.post("/templates", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
def create_template(
    payload: TemplateCreate,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    slug = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-") + "-" + uuid.uuid4().hex[:5]
    tpl = EmailTemplate(company_id=ctx.company_id, slug=slug, **payload.model_dump())
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return TemplateResponse(
        id=tpl.id,
        name=tpl.name,
        slug=tpl.slug,
        template_type=tpl.template_type,
        category_match=tpl.category_match,
        purpose_match=tpl.purpose_match,
        subject_template=tpl.subject_template,
        body_template=tpl.body_template,
        is_default=tpl.is_default,
        is_active=tpl.is_active,
        updated_at=tpl.updated_at,
    )


@router.patch("/templates/{template_id}", response_model=TemplateResponse)
def update_template(
    template_id: uuid.UUID,
    payload: TemplateUpdate,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    tpl = (
        db.query(EmailTemplate)
        .filter(EmailTemplate.id == template_id, EmailTemplate.company_id == ctx.company_id)
        .first()
    )
    if not tpl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(tpl, k, v)
    db.commit()
    db.refresh(tpl)
    return TemplateResponse(
        id=tpl.id,
        name=tpl.name,
        slug=tpl.slug,
        template_type=tpl.template_type,
        category_match=tpl.category_match,
        purpose_match=tpl.purpose_match,
        subject_template=tpl.subject_template,
        body_template=tpl.body_template,
        is_default=tpl.is_default,
        is_active=tpl.is_active,
        updated_at=tpl.updated_at,
    )


@router.post("/templates/{template_id}/preview")
def preview_template(
    template_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tpl = (
        db.query(EmailTemplate)
        .filter(EmailTemplate.id == template_id, EmailTemplate.company_id == ctx.company_id)
        .first()
    )
    if not tpl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")

    sample_ctx: Dict[str, str] = {
        "company_display_name": ctx.company.ack_sender_display_name or ctx.company.name,
        "customer_greeting": "Customer",
        "product_phrase": tpl.category_match or "Copper Wires",
        "enquiry_subject_phrase": tpl.category_match or "your enquiry",
        "company_name": "Apex Industrial Buyers Ltd.",
        "enquiry_type": tpl.purpose_match or "Product Enquiry",
    }
    return {
        "subject": render_template_text(tpl.subject_template, sample_ctx),
        "body": render_template_text(tpl.body_template, sample_ctx),
    }
