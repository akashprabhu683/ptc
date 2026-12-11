"""System health & monitoring endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user
from app.core.security import decrypt_secret
from app.models import ActivityLog, Email, EmailAccount
from app.schemas.automation import SystemHealthResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live")
def liveness_check():
    return {"status": "ok", "service": settings.APP_NAME}


@router.get("/system", response_model=SystemHealthResponse)
def system_health(
    ctx: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db_status = "healthy"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"error: {exc}"

    redis_status = "not_configured"
    worker_status = "eager_in_process" if settings.CELERY_ALWAYS_EAGER else "unknown"
    if settings.REDIS_URL:
        try:
            import redis

            r = redis.from_url(settings.REDIS_URL, socket_connect_timeout=1.5)
            if r.ping():
                redis_status = "connected"
                if not settings.CELERY_ALWAYS_EAGER:
                    worker_status = "ready_via_redis"
        except Exception as exc:
            redis_status = f"unreachable ({exc})"

    has_ai_key = bool(decrypt_secret(ctx.company.openrouter_api_key_encrypted) or settings.OPENROUTER_API_KEY)
    ai_status = "configured" if (has_ai_key and ctx.company.ai_classification_enabled) else (
        "disabled" if not ctx.company.ai_classification_enabled else "requires_api_key"
    )

    accounts = db.query(EmailAccount).filter(EmailAccount.company_id == ctx.company_id).all()
    accounts_summary = [
        {
            "id": str(a.id),
            "email_address": a.email_address,
            "provider": a.provider,
            "connection_status": a.connection_status,
            "last_synced_at": a.last_synced_at.isoformat() if a.last_synced_at else None,
            "last_error": a.last_error,
        }
        for a in accounts
    ]
    last_sync_dates = [a.last_synced_at for a in accounts if a.last_synced_at]
    last_sync = max(last_sync_dates) if last_sync_dates else None

    last_ack_email = (
        db.query(Email)
        .filter(Email.company_id == ctx.company_id, Email.ack_status == "sent", Email.ack_sent_at.isnot(None))
        .order_by(Email.ack_sent_at.desc())
        .first()
    )

    error_logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.company_id == ctx.company_id, ActivityLog.level == "error")
        .order_by(ActivityLog.created_at.desc())
        .limit(15)
        .all()
    )

    return SystemHealthResponse(
        database_status=db_status,
        redis_status=redis_status,
        celery_worker_status=worker_status,
        ai_service_status=ai_status,
        supabase_configured=settings.is_supabase_configured,
        email_accounts_summary=accounts_summary,
        last_successful_sync=last_sync,
        last_successful_acknowledgement=last_ack_email.ack_sent_at if last_ack_email else None,
        recent_errors=[
            {
                "id": str(err.id),
                "event_type": err.event_type,
                "message": err.message,
                "created_at": err.created_at.isoformat(),
            }
            for err in error_logs
        ],
    )
