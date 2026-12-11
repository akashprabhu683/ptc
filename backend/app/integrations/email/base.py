"""Email provider adapter abstractions, data models, and provider defaults."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Tuple


PROVIDER_DEFAULTS: Dict[str, Dict[str, object]] = {
    "gmail": {
        "imap_host": "imap.gmail.com",
        "imap_port": 993,
        "imap_security": "ssl_tls",
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 465,
        "smtp_security": "ssl_tls",
        "notes": "Use a Google App Password or OAuth 2.0 XOAUTH2 token.",
    },
    "microsoft_365": {
        "imap_host": "outlook.office365.com",
        "imap_port": 993,
        "imap_security": "ssl_tls",
        "smtp_host": "smtp.office365.com",
        "smtp_port": 587,
        "smtp_security": "starttls",
        "notes": "Microsoft 365 recommends OAuth 2.0 (XOAUTH2) when modern auth is enforced.",
    },
    "custom_imap": {
        "imap_host": "",
        "imap_port": 993,
        "imap_security": "ssl_tls",
        "smtp_host": "",
        "smtp_port": 587,
        "smtp_security": "starttls",
        "notes": "Configure your custom mail server IMAP and SMTP endpoints.",
    },
}


@dataclass
class ParsedAttachment:
    filename: str
    content_type: str
    data: bytes
    size_bytes: int
    extracted_text: Optional[str] = None


@dataclass
class ParsedEmail:
    message_id: str
    imap_uid: Optional[int]
    in_reply_to: Optional[str]
    references: List[str]
    sender_name: Optional[str]
    sender_email: str
    recipient_emails: List[str]
    cc_emails: List[str]
    subject: str
    body_text: str
    body_html_sanitized: Optional[str]
    snippet: str
    received_at: datetime
    raw_headers: Dict[str, str] = field(default_factory=dict)
    is_auto_generated: bool = False
    is_bounce: bool = False
    attachments: List[ParsedAttachment] = field(default_factory=list)


@dataclass
class SMTPOutgoingMessage:
    sender_name: str
    sender_email: str
    recipient_email: str
    cc_emails: List[str]
    subject: str
    body_text: str
    body_html: Optional[str] = None
    in_reply_to: Optional[str] = None
    references: List[str] = field(default_factory=list)
    is_auto_reply: bool = False


@dataclass
class ConnectionTestResult:
    imap_ok: bool
    smtp_ok: bool
    imap_message: str
    smtp_message: str
    imap_idle_supported: bool = False
    mailbox_messages_count: Optional[int] = None
    latest_uid: int = 0


class EmailProviderAdapter(ABC):
    """Provider adapter interface so Gmail, Microsoft 365, and custom IMAP/SMTP work uniformly."""

    @abstractmethod
    def test_connection(self) -> ConnectionTestResult:
        raise NotImplementedError

    @abstractmethod
    def fetch_new_messages(self, last_uid: int = 0, limit: int = 50) -> Tuple[List[ParsedEmail], int]:
        """Fetch messages with UID > last_uid and return (parsed_messages, highest_uid_seen)."""
        raise NotImplementedError

    @abstractmethod
    def send_message(self, msg: SMTPOutgoingMessage) -> Tuple[str, str]:
        """Send an email via SMTP and return (generated_message_id, smtp_response_summary)."""
        raise NotImplementedError
