"""Celery background tasks for IMAP sync, AI classification retries, and acknowledgement retries."""

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict

from sqlalchemy.orm import Session

from app.automation.acknowledgement import acknowledgement_service
from app.automation.pipeline import email_pipeline
from app.core.database import SessionLocal
from app.integrations.ai.classifier import email_classifier
from app.integrations.email.factory import build_adapter_for_account
from app.models import ActivityLog, Company, Email, EmailAccount, EmailProcessingJob
from app.models.base import ensure_utc
from app.workers.celery_app import celery_app

logger = logging.getLogger("maildesk.workers.tasks")


def run_account_sync(db: Session, account: EmailAccount) -> Dict[str, int]:
    """Synchronize new IMAP messages for a single EmailAccount with locking and incremental UID tracking."""
    company = db.query(Company).filter(Company.id == account.company_id).first()
    if not company:
        raise RuntimeError(f"Company {account.company_id} not found")

    now = datetime.now(timezone.utc)
    stale_cutoff = now - timedelta(seconds=60)
    active_job = (
        db.query(EmailProcessingJob)
        .filter(
            EmailProcessingJob.email_account_id == account.id,
            EmailProcessingJob.job_type == "imap_sync",
            EmailProcessingJob.status == "running",
            EmailProcessingJob.locked_at >= stale_cutoff,
        )
        .first()
    )
    if active_job:
        return {"fetched": 0, "newly_ingested": 0, "skipped_lock": 1}

    idempotency_key = f"imap_sync:{account.id}:{now.strftime('%Y%m%d%H%M%S')}:{uuid.uuid4().hex[:8]}"

    job = EmailProcessingJob(
        company_id=company.id,
        email_account_id=account.id,
        job_type="imap_sync",
        idempotency_key=idempotency_key,
        status="running",
        attempt_count=1,
        locked_at=now,
        locked_by="celery-worker",
    )
    db.add(job)
    db.commit()

    fetched_count = 0
    newly_ingested = 0
    try:
        adapter = build_adapter_for_account(account)
        messages, highest_uid = adapter.fetch_new_messages(last_uid=account.last_uid_synced or 0, limit=50)
        fetched_count = len(messages)

        for parsed in messages:
            _, created = email_pipeline.process_incoming_email(
                db=db,
                company=company,
                account=account,
                parsed=parsed,
                smtp_adapter=adapter,
            )
            if created:
                newly_ingested += 1

        if highest_uid > (account.last_uid_synced or 0):
            account.last_uid_synced = highest_uid
        account.last_synced_at = datetime.now(timezone.utc)
        account.connection_status = "connected"
        account.last_error = None
        job.status = "completed"
        db.commit()
    except Exception as exc:
        err = str(exc)
        logger.error("IMAP sync failed for account %s: %s", account.id, err)
        account.connection_status = "error"
        account.last_error = err[:1000]
        job.status = "failed"
        job.last_error = err[:1000]
        db.add(
            ActivityLog(
                company_id=company.id,
                event_type="imap_sync_failed",
                level="error",
                message=f"IMAP sync failed for {account.email_address}: {err}",
            )
        )
        db.commit()
        raise

    return {"fetched": fetched_count, "newly_ingested": newly_ingested, "skipped_lock": 0}


@celery_app.task(bind=True, max_retries=5)
def sync_email_account_task(self, account_id: str) -> Dict[str, int]:
    db = SessionLocal()
    try:
        account = db.query(EmailAccount).filter(EmailAccount.id == uuid.UUID(account_id)).first()
        if not account or not account.is_active:
            return {"fetched": 0, "newly_ingested": 0}
        return run_account_sync(db, account)
    except Exception as exc:
        countdown = min(900, (2 ** self.request.retries) * 15)
        raise self.retry(exc=exc, countdown=countdown)
    finally:
        db.close()


@celery_app.task
def sync_all_active_accounts_task() -> int:
    db = SessionLocal()
    triggered = 0
    try:
        now = datetime.now(timezone.utc)
        accounts = (
            db.query(EmailAccount)
            .filter(EmailAccount.is_active.is_(True), EmailAccount.connection_status != "disconnected")
            .all()
        )
        for acc in accounts:
            due = (
                acc.last_synced_at is None
                or (now - ensure_utc(acc.last_synced_at)) >= timedelta(seconds=acc.polling_interval_seconds)
            )
            if due:
                sync_email_account_task.delay(str(acc.id))
                triggered += 1
        return triggered
    finally:
        db.close()


@celery_app.task(bind=True, max_retries=3)
def retry_classify_email_task(self, email_id: str) -> str:
    db = SessionLocal()
    try:
        email = db.query(Email).filter(Email.id == uuid.UUID(email_id)).first()
        if not email:
            return "not_found"
        company = db.query(Company).filter(Company.id == email.company_id).first()
        if not company:
            return "company_not_found"
        email_classifier.classify_email(db, company, email)
        db.commit()
        return email.ai_status
    except Exception as exc:
        countdown = (2 ** self.request.retries) * 20
        raise self.retry(exc=exc, countdown=countdown)
    finally:
        db.close()


@celery_app.task(bind=True, max_retries=3)
def retry_acknowledgement_task(self, email_id: str) -> str:
    db = SessionLocal()
    try:
        email = db.query(Email).filter(Email.id == uuid.UUID(email_id)).first()
        if not email:
            return "not_found"
        company = db.query(Company).filter(Company.id == email.company_id).first()
        account = db.query(EmailAccount).filter(EmailAccount.id == email.email_account_id).first()
        if not company or not account:
            return "missing_context"
        acknowledgement_service.send_acknowledgement(
            db=db,
            company=company,
            account=account,
            email=email,
            classification=email.classification,
        )
        db.commit()
        return email.ack_status
    except Exception as exc:
        countdown = (2 ** self.request.retries) * 20
        raise self.retry(exc=exc, countdown=countdown)
    finally:
        db.close()
