"""HTTPS (port 443) email relay fallback for hosts that block outbound SMTP (e.g. Render Free)."""

import logging
from typing import Dict, Optional, Tuple

import httpx

from app.core.config import settings
from app.integrations.email.base import SMTPOutgoingMessage

logger = logging.getLogger("maildesk.email.http_relay")

_TIMEOUT_SECONDS = 15.0


def active_http_relay_provider() -> Optional[str]:
    """Return the configured HTTPS email relay provider name, if any."""
    if settings.BREVO_API_KEY.strip():
        return "brevo"
    if settings.RESEND_API_KEY.strip():
        return "resend"
    return None


def has_http_relay_configured() -> bool:
    return active_http_relay_provider() is not None


def test_http_relay() -> Tuple[bool, str]:
    """Verify the configured HTTPS email relay API key over port 443."""
    provider = active_http_relay_provider()
    if provider == "brevo":
        try:
            with httpx.Client(timeout=_TIMEOUT_SECONDS) as client:
                resp = client.get(
                    "https://api.brevo.com/v3/account",
                    headers={"api-key": settings.BREVO_API_KEY.strip(), "accept": "application/json"},
                )
            if resp.status_code == 200:
                return True, "HTTPS email relay ready (Brevo API, port 443)"
            return False, f"Brevo API check failed (HTTP {resp.status_code}): {resp.text[:200]}"
        except Exception as exc:
            return False, f"Brevo API check failed: {exc}"

    if provider == "resend":
        try:
            with httpx.Client(timeout=_TIMEOUT_SECONDS) as client:
                resp = client.get(
                    "https://api.resend.com/domains",
                    headers={"Authorization": f"Bearer {settings.RESEND_API_KEY.strip()}"},
                )
            if resp.status_code == 200:
                return True, "HTTPS email relay ready (Resend API, port 443)"
            return False, f"Resend API check failed (HTTP {resp.status_code}): {resp.text[:200]}"
        except Exception as exc:
            return False, f"Resend API check failed: {exc}"

    return False, "No HTTPS email relay configured (set BREVO_API_KEY or RESEND_API_KEY)"


def _build_threading_headers(msg: SMTPOutgoingMessage, message_id: str) -> Dict[str, str]:
    headers: Dict[str, str] = {"Message-ID": message_id}
    if msg.in_reply_to:
        headers["In-Reply-To"] = msg.in_reply_to
    if msg.references:
        headers["References"] = " ".join(msg.references)
    elif msg.in_reply_to:
        headers["References"] = msg.in_reply_to
    if msg.is_auto_reply:
        headers["Auto-Submitted"] = "auto-replied"
        headers["Precedence"] = "auto_reply"
        headers["X-Auto-Response-Suppress"] = "All"
    return headers


def send_via_http_relay(msg: SMTPOutgoingMessage, message_id: str) -> Tuple[str, str]:
    """Send an outgoing message via Brevo or Resend HTTPS API (port 443)."""
    provider = active_http_relay_provider()
    if not provider:
        raise RuntimeError("No HTTPS email relay configured")

    from_email = settings.HTTP_EMAIL_FROM.strip() or msg.sender_email
    headers_map = _build_threading_headers(msg, message_id)

    if provider == "brevo":
        payload: Dict[str, object] = {
            "sender": {"name": msg.sender_name, "email": from_email},
            "to": [{"email": msg.recipient_email}],
            "subject": msg.subject,
            "textContent": msg.body_text,
            "headers": headers_map,
        }
        if from_email.lower() != msg.sender_email.lower():
            payload["replyTo"] = {"name": msg.sender_name, "email": msg.sender_email}
        if msg.cc_emails:
            payload["cc"] = [{"email": addr} for addr in msg.cc_emails]
        if msg.body_html:
            payload["htmlContent"] = msg.body_html

        with httpx.Client(timeout=_TIMEOUT_SECONDS) as client:
            resp = client.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "api-key": settings.BREVO_API_KEY.strip(),
                    "content-type": "application/json",
                    "accept": "application/json",
                },
                json=payload,
            )
        if resp.status_code not in (200, 201, 202):
            raise RuntimeError(f"Brevo API error (HTTP {resp.status_code}): {resp.text[:300]}")
        brevo_id = resp.json().get("messageId") or message_id
        return brevo_id, "250 OK: Sent via Brevo HTTPS API (port 443)"

    # Resend
    from_header = f"{msg.sender_name} <{from_email}>" if msg.sender_name else from_email
    payload = {
        "from": from_header,
        "to": [msg.recipient_email],
        "subject": msg.subject,
        "text": msg.body_text,
        "headers": headers_map,
    }
    if from_email.lower() != msg.sender_email.lower():
        payload["reply_to"] = msg.sender_email
    if msg.cc_emails:
        payload["cc"] = msg.cc_emails
    if msg.body_html:
        payload["html"] = msg.body_html

    with httpx.Client(timeout=_TIMEOUT_SECONDS) as client:
        resp = client.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {settings.RESEND_API_KEY.strip()}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
    if resp.status_code not in (200, 201, 202):
        raise RuntimeError(f"Resend API error (HTTP {resp.status_code}): {resp.text[:300]}")
    resend_id = resp.json().get("id") or message_id
    return resend_id, "250 OK: Sent via Resend HTTPS API (port 443)"
