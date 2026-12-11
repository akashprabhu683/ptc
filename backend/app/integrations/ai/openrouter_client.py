"""OpenRouter REST API client with token/latency telemetry and error handling."""

import logging
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_secret
from app.models import AIUsageLog, Company

logger = logging.getLogger("maildesk.ai.openrouter")


@dataclass
class OpenRouterCompletionResult:
    content: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: int


class OpenRouterNotConfiguredError(RuntimeError):
    """Raised when no OpenRouter API key is configured for the company or server."""


class OpenRouterClient:
    """HTTP client for OpenRouter Chat Completions API."""

    def resolve_api_key(self, company: Company) -> str:
        company_key = decrypt_secret(company.openrouter_api_key_encrypted)
        if company_key:
            return company_key
        if settings.OPENROUTER_API_KEY:
            return settings.OPENROUTER_API_KEY
        raise OpenRouterNotConfiguredError(
            "OpenRouter API key is not configured. Add it in Settings -> AI Configuration or OPENROUTER_API_KEY env var."
        )

    def chat_completion(
        self,
        db: Session,
        company: Company,
        messages: List[Dict[str, str]],
        operation: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
        email_id=None,
        employee_id=None,
    ) -> OpenRouterCompletionResult:
        api_key = self.resolve_api_key(company)
        chosen_model = model or company.ai_model or settings.OPENROUTER_DEFAULT_MODEL
        chosen_temp = float(temperature if temperature is not None else company.ai_temperature)
        chosen_max_tokens = int(max_tokens if max_tokens is not None else company.ai_max_tokens)

        payload: Dict[str, object] = {
            "model": chosen_model,
            "messages": messages,
            "temperature": chosen_temp,
            "max_tokens": chosen_max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": settings.OPENROUTER_APP_URL,
            "X-Title": settings.OPENROUTER_APP_NAME,
        }

        url = f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions"
        start = time.monotonic()

        try:
            with httpx.Client(timeout=45.0) as client:
                response = client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()

            latency_ms = int((time.monotonic() - start) * 1000)
            choices = data.get("choices") or []
            if not choices:
                raise RuntimeError("OpenRouter returned empty choices array")

            content = choices[0].get("message", {}).get("content", "")
            usage = data.get("usage") or {}
            prompt_tokens = int(usage.get("prompt_tokens") or 0)
            completion_tokens = int(usage.get("completion_tokens") or 0)
            total_tokens = int(usage.get("total_tokens") or (prompt_tokens + completion_tokens))
            actual_model = data.get("model") or chosen_model

            db.add(
                AIUsageLog(
                    company_id=company.id,
                    email_id=email_id,
                    employee_id=employee_id,
                    operation=operation,
                    model=actual_model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    latency_ms=latency_ms,
                    success=True,
                )
            )
            db.flush()

            return OpenRouterCompletionResult(
                content=content,
                model=actual_model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                latency_ms=latency_ms,
            )
        except Exception as exc:
            latency_ms = int((time.monotonic() - start) * 1000)
            db.add(
                AIUsageLog(
                    company_id=company.id,
                    email_id=email_id,
                    employee_id=employee_id,
                    operation=operation,
                    model=chosen_model,
                    prompt_tokens=0,
                    completion_tokens=0,
                    total_tokens=0,
                    latency_ms=latency_ms,
                    success=False,
                    error_message=str(exc)[:1000],
                )
            )
            db.flush()
            raise


openrouter_client = OpenRouterClient()
