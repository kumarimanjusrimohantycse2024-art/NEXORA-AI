from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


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
    model_call_timeout_seconds: float = Field(default=40.0, gt=0, le=300)
    max_model_calls_per_mission: int = Field(default=16, ge=1, le=100)
    max_model_tokens_per_mission: int = Field(default=24000, ge=256, le=200000)
    max_model_output_tokens: int = Field(default=1800, ge=64, le=8192)
    max_conversation_history: int = Field(default=16, ge=1, le=100)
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


@lru_cache
def get_settings() -> Settings:
    return Settings()
