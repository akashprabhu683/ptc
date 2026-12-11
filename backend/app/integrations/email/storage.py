"""Attachment storage service supporting Supabase Storage (production) and safe local storage."""

import hashlib
import logging
import os
import re
import uuid
from pathlib import Path
from typing import Tuple

import httpx

from app.core.config import settings

logger = logging.getLogger("maildesk.storage")


class AttachmentStorageService:
    """Handles secure tenant-scoped attachment upload and retrieval."""

    def _safe_filename(self, filename: str) -> str:
        clean = os.path.basename(filename)
        clean = re.sub(r"[^a-zA-Z0-9._ -]", "_", clean).strip()
        return clean or "attachment.bin"

    def save_attachment(
        self,
        company_id: uuid.UUID,
        email_id: uuid.UUID,
        filename: str,
        content_type: str,
        data: bytes,
    ) -> Tuple[str, str, str]:
        """Store attachment bytes and return (bucket, storage_path, sha256_checksum)."""
        safe_name = self._safe_filename(filename)
        checksum = hashlib.sha256(data).hexdigest()
        storage_path = f"{company_id}/{email_id}/{uuid.uuid4().hex}_{safe_name}"

        if settings.is_supabase_storage_configured:
            bucket = settings.SUPABASE_ATTACHMENTS_BUCKET
            url = f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/{bucket}/{storage_path}"
            headers = {
                "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
                "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
                "Content-Type": content_type,
                "x-upsert": "true",
            }
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, content=data, headers=headers)
                resp.raise_for_status()
            return bucket, storage_path, checksum

        # Local disk storage fallback (development/self-hosted)
        base_dir = Path(settings.LOCAL_STORAGE_DIR).resolve()
        target = (base_dir / storage_path).resolve()
        if not str(target).startswith(str(base_dir)):
            raise ValueError("Invalid attachment storage path")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return "local-attachments", storage_path, checksum

    def read_attachment(self, bucket: str, storage_path: str) -> bytes:
        if bucket != "local-attachments" and settings.is_supabase_storage_configured:
            url = f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/authenticated/{bucket}/{storage_path}"
            headers = {
                "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
                "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
            }
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(url, headers=headers)
                resp.raise_for_status()
                return resp.content

        base_dir = Path(settings.LOCAL_STORAGE_DIR).resolve()
        target = (base_dir / storage_path).resolve()
        if not str(target).startswith(str(base_dir)) or not target.exists():
            raise FileNotFoundError("Attachment file not found")
        return target.read_bytes()


attachment_storage = AttachmentStorageService()
