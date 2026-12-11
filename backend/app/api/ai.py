"""AI classification and reply generation API endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.helpers import get_authorized_email
from app.automation.pipeline import email_pipeline
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user
from app.integrations.ai.classifier import email_classifier
from app.integrations.ai.openrouter_client import OpenRouterNotConfiguredError
from app.integrations.ai.reply_assistant import reply_assistant
from app.schemas.ai import AIGenerateReplyRequest, AIRegenerateReplyRequest, AIReplyOutput

router = APIRouter(prefix="/ai", tags=["AI"])


@router.post("/classify/{email_id}")
def classify_email_endpoint(
    email_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    try:
        classification = email_classifier.classify_email(
            db=db,
            company=ctx.company,
            email=email,
            employee_id=ctx.employee_id,
        )
        if classification:
            email_pipeline._ensure_quotation_request(db, ctx.company, email, classification)
        db.commit()
    except OpenRouterNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return {
        "email_id": str(email.id),
        "ai_status": email.ai_status,
        "product_category": email.product_category,
        "email_purpose": email.email_purpose,
        "priority": email.priority,
        "error_message": classification.error_message if classification else None,
    }


@router.get("/recommend-reply/{email_id}")
def recommend_reply_endpoint(
    email_id: uuid.UUID,
    use_ai: bool = Query(default=False),
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Recommend a reply grounded in matching Product Catalog items and live stock availability."""
    email = get_authorized_email(db, ctx, email_id)
    rec = reply_assistant.recommend_reply(
        db=db,
        company=ctx.company,
        email=email,
        employee_id=ctx.employee_id,
        use_ai=use_ai,
    )
    if use_ai:
        db.commit()
    return rec


@router.post("/generate-reply/{email_id}", response_model=AIReplyOutput)
def generate_reply_endpoint(
    email_id: uuid.UUID,
    payload: AIGenerateReplyRequest,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    try:
        draft, questions = reply_assistant.generate_reply(
            db=db,
            company=ctx.company,
            email=email,
            employee_id=ctx.employee_id,
            tone=payload.tone,
            additional_instructions=payload.additional_instructions,
            verified_pricing_note=payload.verified_pricing_note,
        )
        db.commit()
        return AIReplyOutput(
            reply_id=str(draft.id),
            subject=draft.subject,
            body_text=draft.body_text,
            missing_info_questions=questions,
            model_used=ctx.company.ai_model,
        )
    except OpenRouterNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"AI reply generation failed: {exc}")


@router.post("/regenerate-reply/{email_id}", response_model=AIReplyOutput)
def regenerate_reply_endpoint(
    email_id: uuid.UUID,
    payload: AIRegenerateReplyRequest,
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = get_authorized_email(db, ctx, email_id)
    try:
        draft, questions = reply_assistant.refine_reply(
            db=db,
            company=ctx.company,
            email=email,
            current_draft=payload.current_draft,
            mode=payload.mode,
            employee_id=ctx.employee_id,
            additional_instructions=payload.additional_instructions,
        )
        db.commit()
        return AIReplyOutput(
            reply_id=str(draft.id),
            subject=draft.subject,
            body_text=draft.body_text,
            missing_info_questions=questions,
            model_used=ctx.company.ai_model,
        )
    except OpenRouterNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"AI reply refinement failed: {exc}")
