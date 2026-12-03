from typing import Protocol

from app.schemas.model import ModelRequest, ModelResponse


class ProviderError(RuntimeError):
    pass


class ModelProvider(Protocol):
    name: str

    async def generate(self, request: ModelRequest) -> ModelResponse: ...
