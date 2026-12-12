"""Email account integration schemas (IMAP/SMTP/OAuth). Never expose secrets."""

import uuid
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class EmailAccountTestRequest(BaseModel):
    provider: Literal["gmail", "microsoft_365", "custom_imap"]
    email_address: EmailStr
    imap_host: str = Field(min_length=2, max_length=255)
    imap_port: int = Field(default=993, ge=1, le=65535)
    imap_security: Literal["ssl_tls", "starttls", "none"] = "ssl_tls"
    imap_username: str = Field(min_length=1, max_length=255)
    imap_password: Optional[str] = Field(default=None, max_length=512)
    imap_folder: str = Field(default="INBOX", min_length=1, max_length=128)

    smtp_host: str = Field(min_length=2, max_length=255)
    smtp_port: int = Field(default=465, ge=1, le=65535)
    smtp_security: Literal["ssl_tls", "starttls", "none"] = "ssl_tls"
    smtp_auth_method: Literal["password", "oauth2"] = "password"
    smtp_username: str = Field(min_length=1, max_length=255)
    smtp_password: Optional[str] = Field(default=None, max_length=512)
    oauth_access_token: Optional[str] = Field(default=None, max_length=4096)


class EmailAccountConnectRequest(EmailAccountTestRequest):
    account_name: str = Field(min_length=2, max_length=255)
    sender_name: str = Field(min_length=1, max_length=255)
    sender_email: EmailStr
    polling_interval_seconds: int = Field(default=60, ge=15, le=3600)
    test_before_save: bool = False


class EmailAccountTestResponse(BaseModel):
    imap_ok: bool
    smtp_ok: bool
    imap_message: str
    smtp_message: str
    imap_idle_supported: bool = False
    mailbox_messages_count: Optional[int] = None


class EmailAccountResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    account_name: str
    provider: str
    email_address: EmailStr
    sender_name: str
    sender_email: EmailStr
    imap_host: str
    imap_port: int
    imap_security: str
    imap_username: str
    imap_folder: str
    imap_idle_supported: bool
    smtp_host: str
    smtp_port: int
    smtp_security: str
    smtp_auth_method: str
    smtp_username: str
    has_credentials: bool
    gmail_send_connected: bool = False
    polling_interval_seconds: int
    last_uid_synced: int
    last_synced_at: Optional[datetime] = None
    connection_status: str
    last_error: Optional[str] = None
    is_active: bool
    created_at: datetime
