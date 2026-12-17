from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=[str(ROOT_DIR / ".env"), ".env"],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CodeMind AI"
    APP_ENV: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production-use-64-random-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # PostgreSQL
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/codemind_ai"
    DATABASE_URL_SYNC: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/codemind_ai"

    # Hindsight Persistent Memory
    HINDSIGHT_BASE_URL: str = "https://api.hindsight.vectorize.io"
    HINDSIGHT_API_KEY: str = ""
    HINDSIGHT_TIMEOUT_SECONDS: int = 20

    # LLM Provider
    LLM_PROVIDER: str = "groq"
    GROQ_API_KEY: str = ""
    LLM_MODEL: str = "openai/gpt-oss-120b"
    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_TOKENS: int = 4096
    LLM_TIMEOUT_SECONDS: int = 45

    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"

    # Security & Upload Limits
    MAX_UPLOAD_SIZE_BYTES: int = 524288  # 512 KB
    MAX_CODE_CHARS: int = 60000
    RATE_LIMIT_PER_MINUTE: int = 60
    LOGIN_RATE_LIMIT: str = "5/minute"
    AUTH_COOKIE_NAME: str = "codemind_session"
    CSRF_COOKIE_NAME: str = "codemind_csrf"
    COOKIE_SECURE: bool = False
    INVITATION_EXPIRE_HOURS: int = 72
    EMAIL_VERIFICATION_EXPIRE_HOURS: int = 24
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30
    FRONTEND_BASE_URL: str = "http://localhost:5173"

    # Email Delivery (smtp or outbox for local development)
    EMAIL_DELIVERY_MODE: str = "outbox"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@codemind.local"
    SMTP_FROM_NAME: str = "CodeMind AI"
    SMTP_USE_TLS: bool = True

    @property
    def is_cookie_secure(self) -> bool:
        return self.COOKIE_SECURE or self.APP_ENV.lower() == "production"

    @property
    def is_smtp_configured(self) -> bool:
        return bool(self.SMTP_HOST and self.SMTP_FROM_EMAIL)

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_hindsight_configured(self) -> bool:
        if not self.HINDSIGHT_BASE_URL:
            return False
        # Self-hosted localhost Hindsight may not require an API key, while Cloud does
        if (
            "api.hindsight.vectorize.io" in self.HINDSIGHT_BASE_URL
            or "api.hindsight.ai" in self.HINDSIGHT_BASE_URL
        ):
            return bool(self.HINDSIGHT_API_KEY and "replace-with" not in self.HINDSIGHT_API_KEY)
        return True

    @property
    def is_llm_configured(self) -> bool:
        if self.LLM_PROVIDER.lower() == "groq":
            return bool(self.GROQ_API_KEY and "replace-with" not in self.GROQ_API_KEY)
        if self.LLM_PROVIDER.lower() == "openai":
            return bool(self.OPENAI_API_KEY and "replace-with" not in self.OPENAI_API_KEY)
        return False


@lru_cache
def get_settings() -> Settings:
    return Settings()
