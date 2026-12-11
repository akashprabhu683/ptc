"""Safe MIME email parsing, HTML sanitization, bounce/auto-reply detection, and attachment text extraction."""

import hashlib
import io
import re
from datetime import datetime, timezone
from email import message_from_bytes
from email.header import decode_header
from email.message import Message
from email.utils import getaddresses, parsedate_to_datetime
from typing import Dict, List, Optional, Tuple

from bs4 import BeautifulSoup

from app.core.config import settings
from app.core.security import sanitize_html
from app.integrations.email.base import ParsedAttachment, ParsedEmail

ALLOWED_ATTACHMENT_MIME_TYPES = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "text/csv",
    "text/plain",
    "image/png",
    "image/jpeg",
    "image/gif",
    "image/webp",
}

AUTO_REPLY_SUBJECT_PATTERNS = (
    "automatic reply",
    "auto-reply",
    "autoreply",
    "out of office",
    "undeliverable",
    "delivery status notification",
    "mail delivery failed",
    "returned mail",
    "failure notice",
)

BOUNCE_SENDERS = (
    "mailer-daemon",
    "postmaster@",
    "no-reply@",
    "noreply@",
    "bounce",
)


def _decode_mime_header(value: Optional[str]) -> str:
    if not value:
        return ""
    parts = []
    for chunk, charset in decode_header(value):
        if isinstance(chunk, bytes):
            encoding = charset or "utf-8"
            try:
                parts.append(chunk.decode(encoding, errors="replace"))
            except LookupError:
                parts.append(chunk.decode("utf-8", errors="replace"))
        else:
            parts.append(str(chunk))
    return "".join(parts).strip()


def html_to_plain_text(html_content: str) -> str:
    """Safely strip scripts/styles and extract clean plain text from HTML email bodies."""
    if not html_content:
        return ""
    soup = BeautifulSoup(html_content, "html.parser")
    for tag in soup(["script", "style", "noscript", "head", "meta", "link"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines()]
    non_empty = [line for line in lines if line]
    return "\n".join(non_empty)


def extract_attachment_text(filename: str, content_type: str, data: bytes) -> Optional[str]:
    """Optional safe text extraction for PDF, DOCX, XLSX, TXT, and CSV attachments (no execution)."""
    lower_name = filename.lower()
    try:
        if content_type in {"text/plain", "text/csv"} or lower_name.endswith((".txt", ".csv")):
            return data.decode("utf-8", errors="replace")[:15000]

        if content_type == "application/pdf" or lower_name.endswith(".pdf"):
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            pages = [p.extract_text() or "" for p in reader.pages[:15]]
            return "\n".join(pages).strip()[:15000] or None

        if (
            content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            or lower_name.endswith(".docx")
        ):
            from docx import Document

            doc = Document(io.BytesIO(data))
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            return "\n".join(paragraphs).strip()[:15000] or None

        if (
            content_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            or lower_name.endswith(".xlsx")
        ):
            from openpyxl import load_workbook

            wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            rows_text: List[str] = []
            for sheet in wb.worksheets[:3]:
                for row in sheet.iter_rows(max_row=50, values_only=True):
                    vals = [str(c) for c in row if c is not None]
                    if vals:
                        rows_text.append(" | ".join(vals))
            return "\n".join(rows_text).strip()[:15000] or None
    except Exception:
        return None
    return None


def _detect_auto_or_bounce(headers: Dict[str, str], sender_email: str, subject: str) -> Tuple[bool, bool]:
    lower_headers = {k.lower(): v.lower() for k, v in headers.items()}
    auto_submitted = lower_headers.get("auto-submitted", "no")
    precedence = lower_headers.get("precedence", "")
    x_autoreply = lower_headers.get("x-autoreply", "")
    x_auto_suppress = lower_headers.get("x-auto-response-suppress", "")
    return_path = lower_headers.get("return-path", "")

    is_auto = (
        auto_submitted not in {"", "no"}
        or precedence in {"bulk", "list", "junk", "auto_reply"}
        or bool(x_autoreply)
        or "all" in x_auto_suppress
        or "oof" in x_auto_suppress
        or any(pat in subject.lower() for pat in AUTO_REPLY_SUBJECT_PATTERNS)
    )
    sender_lower = sender_email.lower()
    is_bounce = (
        return_path in {"<>", ""}
        and ("mailer-daemon" in sender_lower or "postmaster" in sender_lower)
    ) or any(b in sender_lower for b in BOUNCE_SENDERS)

    return is_auto or is_bounce, is_bounce


def parse_raw_email(raw_bytes: bytes, imap_uid: Optional[int] = None) -> ParsedEmail:
    """Parse raw RFC 822 email bytes into a sanitized ParsedEmail object."""
    msg: Message = message_from_bytes(raw_bytes)

    raw_headers: Dict[str, str] = {}
    for k, v in msg.items():
        raw_headers[k] = _decode_mime_header(v)

    message_id = (raw_headers.get("Message-ID") or raw_headers.get("Message-Id") or "").strip()
    if not message_id:
        digest = hashlib.sha256(raw_bytes).hexdigest()[:24]
        message_id = f"<generated-{digest}@maildesk.local>"

    in_reply_to = (raw_headers.get("In-Reply-To") or "").strip() or None
    refs_raw = raw_headers.get("References") or ""
    references = [r.strip() for r in re.split(r"\s+", refs_raw) if r.strip()]

    from_addrs = getaddresses([msg.get("From", "")])
    sender_name_raw, sender_email = from_addrs[0] if from_addrs else ("", "unknown@invalid.local")
    sender_name = _decode_mime_header(sender_name_raw) or None
    sender_email = sender_email.strip().lower()

    to_addrs = [addr.strip().lower() for _, addr in getaddresses(msg.get_all("To", [])) if addr]
    cc_addrs = [addr.strip().lower() for _, addr in getaddresses(msg.get_all("Cc", [])) if addr]

    subject = _decode_mime_header(msg.get("Subject")) or "(No Subject)"

    received_at = datetime.now(timezone.utc)
    date_hdr = msg.get("Date")
    if date_hdr:
        try:
            dt = parsedate_to_datetime(date_hdr)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            received_at = dt.astimezone(timezone.utc)
        except Exception:
            pass

    plain_parts: List[str] = []
    html_parts: List[str] = []
    attachments: List[ParsedAttachment] = []

    if msg.is_multipart():
        for part in msg.walk():
            if part.is_multipart():
                continue
            disposition = (part.get("Content-Disposition") or "").lower()
            ctype = (part.get_content_type() or "application/octet-stream").lower()
            filename = _decode_mime_header(part.get_filename())

            payload = part.get_payload(decode=True) or b""
            if "attachment" in disposition or (filename and ctype not in {"text/plain", "text/html"}):
                if ctype in ALLOWED_ATTACHMENT_MIME_TYPES and len(payload) <= settings.MAX_ATTACHMENT_SIZE_BYTES:
                    safe_name = re.sub(r"[^a-zA-Z0-9._ -]", "_", filename or "attachment.bin")[:180]
                    attachments.append(
                        ParsedAttachment(
                            filename=safe_name,
                            content_type=ctype,
                            data=payload,
                            size_bytes=len(payload),
                            extracted_text=extract_attachment_text(safe_name, ctype, payload),
                        )
                    )
                continue

            charset = part.get_content_charset() or "utf-8"
            try:
                decoded_str = payload.decode(charset, errors="replace")
            except LookupError:
                decoded_str = payload.decode("utf-8", errors="replace")

            if ctype == "text/plain":
                plain_parts.append(decoded_str)
            elif ctype == "text/html":
                html_parts.append(decoded_str)
    else:
        payload = msg.get_payload(decode=True) or b""
        charset = msg.get_content_charset() or "utf-8"
        try:
            decoded_str = payload.decode(charset, errors="replace")
        except LookupError:
            decoded_str = payload.decode("utf-8", errors="replace")
        ctype = (msg.get_content_type() or "text/plain").lower()
        if ctype == "text/html":
            html_parts.append(decoded_str)
        else:
            plain_parts.append(decoded_str)

    raw_html = "\n".join(html_parts).strip() or None
    body_html_sanitized = sanitize_html(raw_html) if raw_html else None
    body_text = "\n".join(plain_parts).strip()
    if not body_text and raw_html:
        body_text = html_to_plain_text(raw_html)

    snippet = re.sub(r"\s+", " ", body_text).strip()[:220]
    is_auto, is_bounce = _detect_auto_or_bounce(raw_headers, sender_email, subject)

    return ParsedEmail(
        message_id=message_id,
        imap_uid=imap_uid,
        in_reply_to=in_reply_to,
        references=references,
        sender_name=sender_name,
        sender_email=sender_email,
        recipient_emails=to_addrs,
        cc_emails=cc_addrs,
        subject=subject,
        body_text=body_text,
        body_html_sanitized=body_html_sanitized,
        snippet=snippet,
        received_at=received_at,
        raw_headers=raw_headers,
        is_auto_generated=is_auto,
        is_bounce=is_bounce,
        attachments=attachments,
    )
