"""Factory constructing EmailProviderAdapter instances from DB EmailAccount or test request."""

from typing import Optional

from app.core.security import decrypt_secret
from app.integrations.email.base import EmailProviderAdapter
from app.integrations.email.imap_smtp_adapter import StandardImapSmtpAdapter
from app.models import EmailAccount


def build_adapter_for_account(account: EmailAccount) -> EmailProviderAdapter:
    imap_pw = decrypt_secret(account.imap_password_encrypted)
    smtp_pw = decrypt_secret(account.smtp_password_encrypted)
    oauth_tok = decrypt_secret(account.oauth_tokens_encrypted)

    return StandardImapSmtpAdapter(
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
