from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ModelMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


class ModelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: str = Field(min_length=1, max_length=200)
    messages: list[ModelMessage] = Field(min_length=1, max_length=20)
    temperature: float = Field(default=0.2, ge=0, le=2)
    max_tokens: int = Field(default=1200, ge=1, le=8000)
    response_schema: dict[str, object] | None = None


class ModelResponse(BaseModel):
    status: Literal["completed"]
    content: str | None = None
    provider: str | None = None
    model: str | None = None
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    usage_source: Literal["provider", "estimated"] = "estimated"


class ProviderConnectivityResult(BaseModel):
    status: Literal["connected", "failed", "provider_not_configured"]
    provider: str
    model: str | None
    http_status: int | None = None
    google_error_code: str | None = None
    exception_type: str | None = None
    message: str
