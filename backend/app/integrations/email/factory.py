"""Factory constructing EmailProviderAdapter instances from DB EmailAccount or test request."""

from typing import Optional

from app.core.security import decrypt_secret
from app.integrations.email.base import EmailProviderAdapter
from app.integrations.email.imap_smtp_adapter import StandardImapSmtpAdapter
from app.models import EmailAccount
from app.integrations.email.gmail_api import send_via_gmail_api
from app.integrations.email.gmail_api import send_via_gmail_api


class GmailApiSendingAdapter:
    """Keep IMAP operations on the existing adapter; route Gmail sends through HTTPS."""
    def __init__(self, imap_adapter, account):
        self._imap_adapter = imap_adapter
        self._account = account

    def test_connection(self):
        return self._imap_adapter.test_connection()

    def fetch_new_messages(self, last_uid: int = 0, limit: int = 50):
        return self._imap_adapter.fetch_new_messages(last_uid, limit)

    def send_message(self, msg):
        return send_via_gmail_api(self._account, msg)


class GmailApiSendingAdapter:
    """Delegate inbound IMAP operations and send Gmail mail over HTTPS."""
    def __init__(self, imap_adapter, account):
        self._imap_adapter = imap_adapter
        self._account = account

    def test_connection(self):
        return self._imap_adapter.test_connection()

    def fetch_new_messages(self, last_uid: int = 0, limit: int = 50):
        return self._imap_adapter.fetch_new_messages(last_uid, limit)

    def send_message(self, msg):
        return send_via_gmail_api(self._account, msg)


def build_adapter_for_account(account: EmailAccount) -> EmailProviderAdapter:
    imap_pw = decrypt_secret(account.imap_password_encrypted)
    smtp_pw = decrypt_secret(account.smtp_password_encrypted)
    oauth_tok = decrypt_secret(account.oauth_tokens_encrypted)

    adapter = StandardImapSmtpAdapter(
        provider=account.provider,
        imap_host=account.imap_host,
        imap_port=account.imap_port,
        imap_security=account.imap_security,
        imap_username=account.imap_username,
        imap_password=imap_pw,
        imap_folder=account.imap_folder,
        smtp_host=account.smtp_host,
        smtp_port=account.smtp_port,
        smtp_security=account.smtp_security,
        smtp_auth_method=account.smtp_auth_method,
        smtp_username=account.smtp_username,
        smtp_password=smtp_pw,
        oauth_access_token=oauth_tok,
    )
    if account.provider == "gmail" and oauth_tok and oauth_tok.startswith("{"):
        return GmailApiSendingAdapter(adapter, account)
    return adapter


def build_adapter_from_params(
    provider: str,
    imap_host: str,
    imap_port: int,
    imap_security: str,
    imap_username: str,
    imap_password: Optional[str],
    imap_folder: str,
    smtp_host: str,
    smtp_port: int,
    smtp_security: str,
    smtp_auth_method: str,
    smtp_username: str,
    smtp_password: Optional[str],
    oauth_access_token: Optional[str] = None,
) -> EmailProviderAdapter:
    return StandardImapSmtpAdapter(
        provider=provider,
        imap_host=imap_host,
        imap_port=imap_port,
        imap_security=imap_security,
        imap_username=imap_username,
        imap_password=imap_password,
        imap_folder=imap_folder,
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        smtp_security=smtp_security,
        smtp_auth_method=smtp_auth_method,
        smtp_username=smtp_username,
        smtp_password=smtp_password,
        oauth_access_token=oauth_access_token,
    )
