"""Application configuration with strict environment and secret validation."""

from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_PLACEHOLDER_MARKERS = ("CHANGE_ME", "REPLACE_ME", "EXAMPLE")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "STD AI GUARDIAN V2.0"
    app_env: Literal["demo", "production", "test"] = "demo"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    frontend_origin: str = "http://localhost:5173"
    trusted_hosts: str = "localhost,127.0.0.1"
    enforce_trusted_hosts: bool = False

    database_url: str = "postgresql+psycopg://guardian_app:dev@localhost:5432/std_guardian_demo"
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_pool_timeout: int = 30

    # Security & sessions
    session_secret_key: str = "dev-only-session-secret-change-before-production-0000"
    csrf_secret_key: str = "dev-only-csrf-secret-change-before-production-0000"
    field_encryption_key: str = ""
    session_cookie_name: str = "std_guardian_session"
    csrf_cookie_name: str = "std_guardian_csrf"
    session_cookie_secure: bool = True
    session_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    session_ttl_minutes: int = 480
    session_idle_minutes: int = 60
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    mfa_issuer_name: str = "STD AI GUARDIAN"

    # Rate limits
    rate_limit_login_per_min: int = 5
    rate_limit_chat_per_min: int = 20
    rate_limit_api_per_min: int = 120

    # Approval policy
    approval_default_ttl_hours: int = 24
    approval_require_mfa_for_high_risk: bool = True

    # OpenAI (Backend-only) & PDPA
    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4.1-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    enable_pii_redaction: bool = True

    # Security scanner (safe mock by default)
    scanner_mode: Literal["mock", "import_only", "isolated_runner"] = "mock"
    scanner_allowed_cidrs: str = ""
    scanner_allowed_domains: str = ""

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Auto-convert Railway/Heroku postgres:// or postgresql:// URLs to psycopg v3."""
        if not isinstance(value, str):
            return value
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://") :]
        if value.startswith("postgresql://") and not value.startswith("postgresql+"):
            return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    @field_validator("debug")
    @classmethod
    def disallow_debug_in_prod(cls, value: bool, info) -> bool:
        if info.data.get("app_env") == "production" and value:
            raise ValueError("DEBUG must be false when APP_ENV=production")
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.app_env == "production":
            for field_name in ("session_secret_key", "csrf_secret_key", "field_encryption_key"):
                val = getattr(self, field_name)
                if not val or any(m in val.upper() for m in _PLACEHOLDER_MARKERS) or val.startswith("dev-only-"):
                    raise ValueError(f"{field_name.upper()} must be configured with a real secret in production")
            if not self.session_cookie_secure:
                raise ValueError("SESSION_COOKIE_SECURE must be true in production")
            if "demo" in self.database_url.lower():
                raise ValueError("Production DATABASE_URL must not reference a demo database")
        return self

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origin.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
