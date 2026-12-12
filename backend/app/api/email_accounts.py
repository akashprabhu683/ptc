"""Email account integration endpoints (IMAP/SMTP/OAuth2 connection, testing, and manual sync)."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import List

import jwt

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import AuthContext, require_admin, require_manager_or_admin
from app.core.rate_limit import limiter
from app.core.security import encrypt_secret
from app.integrations.email.base import PROVIDER_DEFAULTS
from app.integrations.email.factory import build_adapter_from_params
from app.integrations.email.gmail_api import build_gmail_authorization_url, exchange_authorization_code, gmail_oauth_configured, is_gmail_api_connected, store_gmail_tokens
from app.models import ActivityLog, EmailAccount
from app.schemas.email_account import (
    EmailAccountConnectRequest,
    EmailAccountResponse,
    EmailAccountTestRequest,
    EmailAccountTestResponse,
)
from app.workers.tasks import run_account_sync

router = APIRouter(prefix="/email-accounts", tags=["Email Integration"])


def _serialize_account(acc: EmailAccount) -> EmailAccountResponse:
    return EmailAccountResponse(
        id=acc.id,
        company_id=acc.company_id,
        account_name=acc.account_name,
        provider=acc.provider,
        email_address=acc.email_address,
        sender_name=acc.sender_name,
        sender_email=acc.sender_email,
        imap_host=acc.imap_host,
        imap_port=acc.imap_port,
        imap_security=acc.imap_security,
        imap_username=acc.imap_username,
        imap_folder=acc.imap_folder,
        imap_idle_supported=acc.imap_idle_supported,
        smtp_host=acc.smtp_host,
        smtp_port=acc.smtp_port,
        smtp_security=acc.smtp_security,
        smtp_auth_method=acc.smtp_auth_method,
        smtp_username=acc.smtp_username,
        has_credentials=bool(acc.imap_password_encrypted or acc.oauth_tokens_encrypted),
        gmail_send_connected=bool(acc.provider == "gmail" and is_gmail_api_connected(acc.oauth_tokens_encrypted)),
        polling_interval_seconds=acc.polling_interval_seconds,
        last_uid_synced=acc.last_uid_synced,
        last_synced_at=acc.last_synced_at,
        connection_status=acc.connection_status,
        last_error=acc.last_error,
        is_active=acc.is_active,
        created_at=acc.created_at,
    )


@router.get("/providers")
def get_provider_defaults(ctx: AuthContext = Depends(require_manager_or_admin)):
    return PROVIDER_DEFAULTS


@router.get("", response_model=List[EmailAccountResponse])
def list_email_accounts(
    ctx: AuthContext = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    accounts = (
        db.query(EmailAccount)
        .filter(EmailAccount.company_id == ctx.company_id)
        .order_by(EmailAccount.created_at.desc())
        .all()
    )
    return [_serialize_account(a) for a in accounts]


@router.post("/test", response_model=EmailAccountTestResponse)
@limiter.limit("10/minute")
def test_email_account(
    request: Request,
    payload: EmailAccountTestRequest,
    ctx: AuthContext = Depends(require_admin),
):
    adapter = build_adapter_from_params(
        provider=payload.provider,
        imap_host=payload.imap_host,
        imap_port=payload.imap_port,
        imap_security=payload.imap_security,
        imap_username=payload.imap_username,
        imap_password=payload.imap_password,
        imap_folder=payload.imap_folder,
        smtp_host=payload.smtp_host,
        smtp_port=payload.smtp_port,
        smtp_security=payload.smtp_security,
        smtp_auth_method=payload.smtp_auth_method,
        smtp_username=payload.smtp_username,
        smtp_password=payload.smtp_password,
        oauth_access_token=payload.oauth_access_token,
    )
    res = adapter.test_connection()
    return EmailAccountTestResponse(
        imap_ok=res.imap_ok,
        smtp_ok=res.smtp_ok,
        imap_message=res.imap_message,
        smtp_message=res.smtp_message,
        imap_idle_supported=res.imap_idle_supported,
        mailbox_messages_count=res.mailbox_messages_count,
    )


@router.post("/connect", response_model=EmailAccountResponse, status_code=status.HTTP_201_CREATED)
def connect_email_account(
    payload: EmailAccountConnectRequest,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    email_addr = payload.email_address.strip().lower()
    existing = (
        db.query(EmailAccount)
        .filter(EmailAccount.company_id == ctx.company_id, EmailAccount.email_address == email_addr)
        .first()
    )

    connection_status = "pending"
    last_error = None
    idle_supported = True
    initial_uid = 0

    if payload.test_before_save:
        adapter = build_adapter_from_params(
            provider=payload.provider,
            imap_host=payload.imap_host.strip(),
            imap_port=payload.imap_port,
            imap_security=payload.imap_security,
            imap_username=payload.imap_username.strip(),
            imap_password=payload.imap_password,
            imap_folder=payload.imap_folder.strip(),
            smtp_host=payload.smtp_host.strip(),
            smtp_port=payload.smtp_port,
            smtp_security=payload.smtp_security,
            smtp_auth_method=payload.smtp_auth_method,
            smtp_username=payload.smtp_username.strip(),
            smtp_password=payload.smtp_password,
            oauth_access_token=payload.oauth_access_token,
        )
        res = adapter.test_connection()
        idle_supported = res.imap_idle_supported
        initial_uid = res.latest_uid
        smtp_requirement_met = res.smtp_ok or (payload.provider == "gmail" and res.imap_ok and not payload.oauth_access_token)
        if not (res.imap_ok and smtp_requirement_met):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Connection test failed. {res.imap_message} | {res.smtp_message}",
            )
        connection_status = "connected" if res.smtp_ok else "receive_only"

    if existing:
        acc = existing
        acc.account_name = payload.account_name
        acc.provider = payload.provider
        acc.sender_name = payload.sender_name
        acc.sender_email = payload.sender_email.strip().lower()
        acc.imap_host = payload.imap_host
        acc.imap_port = payload.imap_port
        acc.imap_security = payload.imap_security
        acc.imap_username = payload.imap_username
        acc.imap_folder = payload.imap_folder
        acc.imap_idle_supported = idle_supported
        acc.smtp_host = payload.smtp_host
        acc.smtp_port = payload.smtp_port
        acc.smtp_security = payload.smtp_security
        acc.smtp_auth_method = payload.smtp_auth_method
        acc.smtp_username = payload.smtp_username
        acc.polling_interval_seconds = payload.polling_interval_seconds
        acc.is_active = True
        acc.connection_status = connection_status
        acc.last_error = last_error
        if payload.imap_password:
            acc.imap_password_encrypted = encrypt_secret(payload.imap_password)
        if payload.smtp_password:
            acc.smtp_password_encrypted = encrypt_secret(payload.smtp_password)
        if payload.oauth_access_token:
            acc.oauth_tokens_encrypted = encrypt_secret(payload.oauth_access_token)
    else:
        acc = EmailAccount(
            company_id=ctx.company_id,
            account_name=payload.account_name,
            provider=payload.provider,
            email_address=email_addr,
            sender_name=payload.sender_name,
            sender_email=payload.sender_email.strip().lower(),
            imap_host=payload.imap_host,
            imap_port=payload.imap_port,
            imap_security=payload.imap_security,
            imap_username=payload.imap_username,
            imap_password_encrypted=encrypt_secret(payload.imap_password),
            imap_folder=payload.imap_folder,
            imap_idle_supported=idle_supported,
            smtp_host=payload.smtp_host,
            smtp_port=payload.smtp_port,
            smtp_security=payload.smtp_security,
            smtp_auth_method=payload.smtp_auth_method,
            smtp_username=payload.smtp_username,
            smtp_password_encrypted=encrypt_secret(payload.smtp_password),
            oauth_tokens_encrypted=encrypt_secret(payload.oauth_access_token),
            polling_interval_seconds=payload.polling_interval_seconds,
            last_uid_synced=initial_uid,
            connection_status=connection_status,
            is_active=True,
        )
        db.add(acc)

    db.add(
        ActivityLog(
            company_id=ctx.company_id,
            actor_employee_id=ctx.employee_id,
            event_type="email_account_connected",
            level="info",
            message=f"Connected mailbox {email_addr} ({payload.provider})",
        )
    )
    db.commit()
    db.refresh(acc)
    return _serialize_account(acc)


@router.post("/{account_id}/sync")
def sync_email_account_now(
    account_id: uuid.UUID,
    ctx: AuthContext = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    acc = (
        db.query(EmailAccount)
        .filter(EmailAccount.id == account_id, EmailAccount.company_id == ctx.company_id)
        .first()
    )
    if not acc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email account not found")
    try:
        stats = run_account_sync(db, acc)
        return {"status": "ok", **stats}
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"IMAP sync error: {exc}")


@router.post("/{account_id}/disconnect")
def disconnect_email_account(
    account_id: uuid.UUID,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    acc = (
        db.query(EmailAccount)
        .filter(EmailAccount.id == account_id, EmailAccount.company_id == ctx.company_id)
        .first()
    )
    if not acc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email account not found")
    acc.is_active = False
    acc.connection_status = "disconnected"
    db.commit()
    return {"message": "Email account disconnected"}


@router.delete("/{account_id}")
def delete_email_account(
    account_id: uuid.UUID,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    acc = (
        db.query(EmailAccount)
        .filter(EmailAccount.id == account_id, EmailAccount.company_id == ctx.company_id)
        .first()
    )
    if not acc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email account not found")
    db.delete(acc)
    db.commit()
    return {"message": "Email account deleted"}


@router.post("/{account_id}/oauth/google/start")
def start_google_oauth(
    account_id: uuid.UUID,
    nonce: str = Body(..., embed=True, min_length=32, max_length=128),
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    account = db.query(EmailAccount).filter(
        EmailAccount.id == account_id, EmailAccount.company_id == ctx.company_id,
        EmailAccount.provider == "gmail", EmailAccount.is_active.is_(True),
    ).first()
    if not account:
        raise HTTPException(status_code=404, detail="Active Gmail mailbox not found")
    if not gmail_oauth_configured():
        raise HTTPException(status_code=503, detail="Google OAuth is not configured on the backend")
    state = jwt.encode({
        "purpose": "gmail_send_oauth", "account_id": str(account.id),
        "company_id": str(ctx.company_id), "nonce": nonce,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
    }, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return {"authorization_url": build_gmail_authorization_url(state)}


@router.get("/oauth/google/callback")
def google_oauth_callback(code: str = "", state: str = "", error: str = ""):
    """Return the one-time Google code to the SPA; the SPA verifies its browser nonce before completion."""
    from urllib.parse import urlencode

    frontend = settings.FRONTEND_URL.rstrip("/") + "/settings"
    if error:
        return RedirectResponse(frontend + "#gmail_oauth=denied")
    try:
        claims = jwt.decode(state, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        if claims.get("purpose") != "gmail_send_oauth" or not claims.get("nonce") or not code:
            raise ValueError("Invalid OAuth callback state")
        fragment = urlencode({
            "gmail_oauth": "complete",
            "code": code,
            "state": state,
            "nonce": claims["nonce"],
        })
        return RedirectResponse(frontend + "#" + fragment)
    except Exception as exc:
        import logging
        logging.getLogger("maildesk.email.oauth").warning("Google OAuth callback rejected: %s", type(exc).__name__)
        return RedirectResponse(frontend + "#gmail_oauth=failed")


@router.post("/oauth/google/complete")
def complete_google_oauth(
    payload: dict = Body(...),
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Complete Gmail linking only from the authenticated browser that initiated the flow."""
    try:
        state = str(payload.get("state") or "")
        code = str(payload.get("code") or "")
        nonce = str(payload.get("nonce") or "")
        claims = jwt.decode(state, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        if claims.get("purpose") != "gmail_send_oauth" or not nonce or claims.get("nonce") != nonce or not code:
            raise ValueError("OAuth browser verification failed")
        account = db.query(EmailAccount).filter(
            EmailAccount.id == uuid.UUID(claims["account_id"]),
            EmailAccount.company_id == ctx.company_id,
            EmailAccount.company_id == uuid.UUID(claims["company_id"]),
            EmailAccount.provider == "gmail", EmailAccount.is_active.is_(True),
        ).first()
        if not account:
            raise ValueError("Active Gmail mailbox not found for this company")
        tokens = exchange_authorization_code(code)
        authorized_email = (tokens.get("email") or "").strip().lower()
        mailbox_email = account.email_address.strip().lower()
        sender_email = account.sender_email.strip().lower()
        if authorized_email != mailbox_email:
            raise ValueError("Authorized Google account does not match this mailbox")
        if sender_email != mailbox_email:
            raise ValueError("Gmail sending requires the sender address to match the authorized mailbox")
        store_gmail_tokens(account, tokens)
        account.connection_status = "connected"
        account.last_error = None
        db.commit()
        return {"status": "connected"}
    except Exception as exc:
        db.rollback()
        import logging
        logging.getLogger("maildesk.email.oauth").warning("Google OAuth completion failed: %s", type(exc).__name__)
        raise HTTPException(status_code=400, detail="Google authorization could not be completed. Verify the mailbox and try again.")
