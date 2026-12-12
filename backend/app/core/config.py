"""Application configuration loaded securely from environment variables."""

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Industrial AI MailDesk"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_PREFIX: str = "/api"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"

    DATABASE_URL: str = "sqlite:///./maildesk_dev.db"

    JWT_SECRET_KEY: str = "dev-only-change-this-jwt-secret-key-before-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    CREDENTIAL_ENCRYPTION_KEY: str = ""

    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""
    SUPABASE_ATTACHMENTS_BUCKET: str = "email-attachments"
    LOCAL_STORAGE_DIR: str = "./storage/attachments"

    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_DEFAULT_MODEL: str = "openai/gpt-4o-mini"
    OPENROUTER_APP_URL: str = "http://localhost:5173"
    OPENROUTER_APP_NAME: str = "Industrial AI MailDesk"

    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    CELERY_ALWAYS_EAGER: bool = True

    EMAIL_POLL_INTERVAL_SECONDS: int = 60
    ENABLE_IN_PROCESS_IMAP_MONITOR: bool = False
    MAX_ATTACHMENT_SIZE_BYTES: int = 26214400  # 25 MB

    GOOGLE_OAUTH_CLIENT_ID: str = ""
    GOOGLE_OAUTH_CLIENT_SECRET: str = ""
    GOOGLE_OAUTH_REDIRECT_URI: str = ""
    FRONTEND_URL: str = "http://localhost:5173"

    # Optional HTTPS (port 443) email relay fallback when host blocks outbound SMTP (e.g. Render Free)
    BREVO_API_KEY: str = ""
    RESEND_API_KEY: str = ""
    HTTP_EMAIL_FROM: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_supabase_configured(self) -> bool:
        return bool(self.SUPABASE_URL and self.SUPABASE_ANON_KEY)

    @property
    def is_supabase_storage_configured(self) -> bool:
        return bool(self.SUPABASE_URL and self.SUPABASE_SERVICE_ROLE_KEY)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
