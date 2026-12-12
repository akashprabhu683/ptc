"""Tests for Gmail API sending over HTTPS without direct SMTP access."""

import base64
import json
from types import SimpleNamespace

from app.integrations.email import gmail_api
from app.integrations.email.base import SMTPOutgoingMessage


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.is_error = status_code >= 400

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.is_error:
            raise AssertionError("unexpected HTTP error")


def test_gmail_api_send_refreshes_token_and_posts_raw_message(monkeypatch):
    calls = []
    account = SimpleNamespace(oauth_tokens_encrypted="encrypted-refresh-token")
    stored = json.dumps({"provider": "google", "refresh_token": "refresh-token"})

    monkeypatch.setattr(gmail_api, "decrypt_secret", lambda _value: stored)
    monkeypatch.setattr(gmail_api.settings, "GOOGLE_OAUTH_CLIENT_ID", "client-id")
    monkeypatch.setattr(gmail_api.settings, "GOOGLE_OAUTH_CLIENT_SECRET", "client-secret")

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        if url == "https://oauth2.googleapis.com/token":
            return FakeResponse({"access_token": "short-lived-access-token"})
        return FakeResponse({"id": "gmail-message-123"})

    monkeypatch.setattr(gmail_api.httpx, "post", fake_post)
    outgoing = SMTPOutgoingMessage(
        sender_name="PTC Test",
        sender_email="mailbox@example.com",
        recipient_email="buyer@example.com",
        cc_emails=["copy@example.com"],
        subject="Quotation enquiry",
        body_text="We received your enquiry.",
        in_reply_to="<incoming@example.com>",
        references=["<incoming@example.com>"],
    )

    message_id, response = gmail_api.send_via_gmail_api(account, outgoing)

    assert len(calls) == 2
    assert calls[0][0] == "https://oauth2.googleapis.com/token"
    assert calls[1][0] == "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
    assert calls[1][1]["headers"]["Authorization"] == "Bearer short-lived-access-token"
    raw = calls[1][1]["json"]["raw"]
    decoded = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8")
    assert "To: buyer@example.com" in decoded
    assert "Cc: copy@example.com" in decoded
    assert "In-Reply-To: <incoming@example.com>" in decoded
    assert "We received your enquiry." in decoded
    assert message_id.startswith("<") and message_id.endswith(">")
    assert "gmail-message-123" in response


def test_gmail_api_token_bundle_requires_google_provider_and_refresh_token(monkeypatch):
    monkeypatch.setattr(
        gmail_api,
        "decrypt_secret",
        lambda _value: json.dumps({"provider": "google", "refresh_token": "refresh-token"}),
    )
    assert gmail_api.is_gmail_api_connected("encrypted") is True


def test_gmail_api_token_bundle_rejects_other_or_malformed_credentials(monkeypatch):
    monkeypatch.setattr(
        gmail_api,
        "decrypt_secret",
        lambda _value: json.dumps({"provider": "other", "refresh_token": "refresh-token"}),
    )
    assert gmail_api.is_gmail_api_connected("encrypted") is False
    monkeypatch.setattr(gmail_api, "decrypt_secret", lambda _value: "not-json")
    assert gmail_api.is_gmail_api_connected("encrypted") is False
