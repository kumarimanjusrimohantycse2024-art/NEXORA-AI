from typing import Protocol

from app.schemas.model import ModelRequest, ModelResponse


class ProviderError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        http_status: int | None = None,
        provider_code: str | None = None,
        exception_type: str | None = None,
    ) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.provider_code = provider_code
        self.exception_type = exception_type


class ModelProvider(Protocol):
    name: str

    async def generate(self, request: ModelRequest) -> ModelResponse: ...
