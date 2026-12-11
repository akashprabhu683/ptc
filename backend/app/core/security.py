"""Security utilities: encryption at rest, password hashing, JWTs, HTML & prompt sanitization."""

import base64
import hashlib
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import bcrypt
import jwt
import nh3
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

logger = logging.getLogger("maildesk.security")

ALLOWED_EMAIL_HTML_TAGS = {
    "a", "b", "blockquote", "br", "code", "div", "em", "h1", "h2", "h3", "h4",
    "hr", "i", "li", "ol", "p", "pre", "span", "strong", "table", "tbody",
    "td", "th", "thead", "tr", "u", "ul",
}

ALLOWED_EMAIL_HTML_ATTRS = {
    "a": {"href", "title", "target"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan"},
}


def _get_fernet() -> Fernet:
    raw_key = settings.CREDENTIAL_ENCRYPTION_KEY.strip()
    if raw_key:
        try:
            return Fernet(raw_key.encode("utf-8"))
        except Exception as exc:
            raise ValueError("Invalid CREDENTIAL_ENCRYPTION_KEY; must be a 32-byte url-safe base64 Fernet key") from exc

    if settings.APP_ENV.lower() == "production":
        raise RuntimeError("CREDENTIAL_ENCRYPTION_KEY must be configured in production")

    # Development-only fallback derived from JWT_SECRET_KEY so local dev works out of the box
    derived = hashlib.sha256(f"maildesk-fernet:{settings.JWT_SECRET_KEY}".encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(derived))


def encrypt_secret(plaintext: Optional[str]) -> Optional[str]:
    """Encrypt sensitive credentials (IMAP/SMTP passwords, OAuth tokens, API keys) before DB storage."""
    if not plaintext:
        return None
    fernet = _get_fernet()
    return fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: Optional[str]) -> Optional[str]:
    """Decrypt sensitive credentials on the backend only. Never return decrypted values to frontend."""
    if not ciphertext:
        return None
    fernet = _get_fernet()
    try:
        return fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        logger.error("Failed to decrypt stored credential (InvalidToken)")
        return None


def mask_secret(value: Optional[str]) -> str:
    """Return a non-sensitive display mask indicating a secret is configured."""
    if not value:
        return ""
    if len(value) <= 6:
        return "••••••"
    return f"{value[:2]}••••••{value[-2:]}"


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: Optional[str]) -> bool:
    if not hashed_password:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(subject: str, claims: Dict[str, Any], expires_minutes: Optional[int] = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes or settings.JWT_EXPIRE_MINUTES)
    payload = {
        "sub": subject,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        **claims,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode local JWT or Supabase Auth JWT."""
    # Try Supabase JWT secret first if configured
    if settings.SUPABASE_JWT_SECRET:
        try:
            return jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=["HS256"],
                audience="authenticated",
            )
        except jwt.PyJWTError:
            pass

    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])


def sanitize_html(raw_html: Optional[str]) -> Optional[str]:
    """Sanitize incoming email HTML to prevent XSS before storing or rendering."""
    if not raw_html:
        return None
    return nh3.clean(
        raw_html,
        tags=ALLOWED_EMAIL_HTML_TAGS,
        attributes=ALLOWED_EMAIL_HTML_ATTRS,
        link_rel="noopener noreferrer nofollow",
        strip_comments=True,
    )


def sanitize_untrusted_email_for_llm(text: str, max_chars: int = 8000) -> str:
    """
    Sanitize untrusted email content before sending to OpenRouter LLM.
    Strips zero-width characters and neutralizes common prompt-injection delimiters.
    """
    if not text:
        return ""
    cleaned = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", text)
    cleaned = cleaned.replace("```", "'''")
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars] + "\n...[truncated]"
    return cleaned.strip()
