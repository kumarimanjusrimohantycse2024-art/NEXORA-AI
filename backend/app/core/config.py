from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_name: str = "NEXORA AI API"
    environment: Literal["development", "production"] = "development"
    api_prefix: str = "/api"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    max_execution_steps: int = Field(default=16, ge=1, le=100)
    max_concurrent_tasks: int = Field(default=4, ge=1, le=16)
    mission_timeout_seconds: float = Field(default=45.0, gt=0, le=600)
    model_call_timeout_seconds: float = Field(default=40.0, gt=0, le=300)
    max_model_calls_per_mission: int = Field(default=16, ge=1, le=100)
    max_model_tokens_per_mission: int = Field(default=24000, ge=256, le=200000)
    max_model_output_tokens: int = Field(default=1800, ge=64, le=8192)
    max_conversation_history: int = Field(default=16, ge=1, le=100)
    auth_cookie_name: str = "nexora_session"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    auth_session_ttl_seconds: int = Field(default=604800, ge=900, le=2592000)
    max_model_calls_per_user_per_day: int = Field(default=60, ge=1, le=500)
    max_model_tokens_per_user_per_day: int = Field(default=60000, ge=256, le=1000000)
    max_registration_per_ip_per_hour: int = Field(default=5, ge=1, le=100)
    max_login_attempts_per_email_ip_per_15min: int = Field(default=10, ge=1, le=100)
    max_request_body_bytes: int = Field(default=65536, ge=1024, le=1048576)
    database_pool_size: int = Field(default=5, ge=1, le=20)
    database_max_overflow: int = Field(default=5, ge=0, le=20)
    database_url: str = "sqlite:///./nexora.db"
    model_provider: str | None = None
    model_base_url: str | None = None
    model_api_key: SecretStr | None = None
    model_name: str | None = None
    gemini_api_key: SecretStr | None = None
    gemini_model: str | None = None
    agent_models: dict[str, str] = Field(default_factory=dict)

    model_config = SettingsConfigDict(
        env_prefix="NEXORA_",
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.environment == "production":
            if not self.auth_cookie_secure:
                raise ValueError("Secure authentication cookies are required in production.")
            if self.database_url.split(":", maxsplit=1)[0] not in {
                "postgresql",
                "postgresql+psycopg",
            }:
                raise ValueError("Production must use a persistent PostgreSQL database.")
            if not self.cors_origins or any(
                origin.startswith(("http://localhost", "http://127.0.0.1"))
                for origin in self.cors_origins
            ):
                raise ValueError("Production CORS origins must contain only deployed HTTPS origins.")
            if any(not origin.startswith("https://") for origin in self.cors_origins):
                raise ValueError("Production CORS origins must use HTTPS.")
        if self.auth_cookie_samesite == "none" and not self.auth_cookie_secure:
            raise ValueError("SameSite=None authentication cookies require Secure.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
