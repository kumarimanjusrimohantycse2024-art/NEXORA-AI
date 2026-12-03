from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "NEXORA AI API"
    api_prefix: str = "/api"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    max_execution_steps: int = Field(default=16, ge=1, le=100)
    max_concurrent_tasks: int = Field(default=4, ge=1, le=16)
    mission_timeout_seconds: float = Field(default=45.0, gt=0, le=600)
    model_provider: Literal["openai_compatible"] | None = None
    model_base_url: str | None = None
    model_api_key: SecretStr | None = None
    model_name: str | None = None

    model_config = SettingsConfigDict(
        env_prefix="NEXORA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
