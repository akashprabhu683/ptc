"""Gmail API OAuth 2.0 transport for sending mail over HTTPS (port 443)."""
import base64
import json
import logging
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from typing import Tuple

import httpx

from app.core.config import settings
from app.core.security import decrypt_secret, encrypt_secret
from app.integrations.email.base import SMTPOutgoingMessage

logger = logging.getLogger("maildesk.email.gmail_api")


def gmail_oauth_configured() -> bool:
    return bool(settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET and settings.GOOGLE_OAUTH_REDIRECT_URI)


def build_gmail_authorization_url(state: str) -> str:
    if not gmail_oauth_configured():
        raise RuntimeError("Google OAuth is not configured. Set GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET, and GOOGLE_OAUTH_REDIRECT_URI.")
    from urllib.parse import urlencode
    params = {
        "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_OAUTH_REDIRECT_URI,
        "response_type": "code",
        "scope": "https://www.googleapis.com/auth/gmail.send openid email",
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)


def exchange_authorization_code(code: str) -> dict:
    response = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code,
            "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
            "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
            "redirect_uri": settings.GOOGLE_OAUTH_REDIRECT_URI,
            "grant_type": "authorization_code",
        },
        timeout=20.0,
    )
    response.raise_for_status()
    tokens = response.json()
    if not tokens.get("refresh_token"):
        raise RuntimeError("Google did not return a refresh token. Revoke the previous PTC grant and authorize again.")
    if not tokens.get("access_token"):
        raise RuntimeError("Google did not return an access token during authorization.")
    profile = httpx.get(
        "https://www.googleapis.com/oauth2/v2/userinfo",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
        timeout=15.0,
    )
    profile.raise_for_status()
    profile_data = profile.json()
    if not profile_data.get("email_verified"):
        raise RuntimeError("Google did not confirm that the authorized email address is verified.")
    tokens["email"] = (profile_data.get("email") or "").strip().lower()
    return tokens


def get_stored_gmail_token_data(encrypted_value: str | None) -> dict | None:
    """Return a validated Gmail API token bundle; never treat arbitrary JSON as OAuth credentials."""
    stored = decrypt_secret(encrypted_value)
    if not stored:
        return None
    try:
        token_data = json.loads(stored)
    except (TypeError, ValueError):
        return None
    if not isinstance(token_data, dict):
        return None
    if token_data.get("provider") != "google" or not isinstance(token_data.get("refresh_token"), str):
        return None
    if not token_data["refresh_token"].strip():
        return None
    return token_data


def is_gmail_api_connected(encrypted_value: str | None) -> bool:
    return get_stored_gmail_token_data(encrypted_value) is not None


def store_gmail_tokens(account, tokens: dict) -> None:
    # Keep the refresh token only; short-lived access tokens are refreshed when sending.
    account.oauth_tokens_encrypted = encrypt_secret(json.dumps({
        "provider": "google",
        "refresh_token": tokens["refresh_token"],
        "scope": tokens.get("scope", ""),
    }))


def send_via_gmail_api(account, message: SMTPOutgoingMessage) -> Tuple[str, str]:
    token_data = get_stored_gmail_token_data(account.oauth_tokens_encrypted)
    if not token_data:
        raise RuntimeError("Gmail API OAuth is not connected for this mailbox. Connect it with Google OAuth.")
    refresh_token = token_data["refresh_token"]

    token_response = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
            "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
        timeout=20.0,
    )
    if token_response.is_error:
        logger.warning("Gmail OAuth token refresh failed with HTTP %s", token_response.status_code)
        raise RuntimeError("Gmail authorization expired or was revoked. Reconnect this mailbox with Google OAuth.")
    access_token = token_response.json().get("access_token")
    if not access_token:
        raise RuntimeError("Google did not return an access token. Reconnect this mailbox.")

    email = EmailMessage()
    email["From"] = formataddr((message.sender_name, message.sender_email))
    email["To"] = message.recipient_email
    if message.cc_emails:
        email["Cc"] = ", ".join(message.cc_emails)
    email["Subject"] = message.subject
    email["Message-ID"] = make_msgid()
    if message.in_reply_to:
        email["In-Reply-To"] = message.in_reply_to
    if message.references:
        email["References"] = " ".join(message.references)
    email.set_content(message.body_text or "")
    if message.body_html:
        email.add_alternative(message.body_html, subtype="html")
    raw = base64.urlsafe_b64encode(email.as_bytes()).decode("ascii").rstrip("=")

    result = httpx.post(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"raw": raw},
        timeout=30.0,
    )
    if result.is_error:
        logger.warning("Gmail API send failed with HTTP %s", result.status_code)
        raise RuntimeError(f"Gmail API could not send this message (HTTP {result.status_code}). Check Gmail account authorization and sending limits.")
    data = result.json()
    return email["Message-ID"], f"Gmail API accepted message {data.get('id', '')}".strip()
