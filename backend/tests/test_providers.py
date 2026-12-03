import asyncio
from types import SimpleNamespace

import httpx
from pydantic import SecretStr

from app.core.config import Settings
from app.schemas.model import ModelMessage, ModelRequest
from app.services.providers.gemini import GeminiProvider
from app.services.providers.openai_compatible import OpenAICompatibleProvider
from app.services.providers.registry import ProviderRegistry


def test_gemini_adapter_requests_structured_json_and_returns_usage() -> None:
    provider = GeminiProvider(api_key="test-only", timeout_seconds=2)
    observed = {}

    async def generate_content(**kwargs):
        observed.update(kwargs)
        return SimpleNamespace(
            text='{"answer":"mock response"}',
            usage_metadata=SimpleNamespace(
                prompt_token_count=12,
                candidates_token_count=4,
            ),
            model_version="test-model",
        )

    provider._client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content),
        )
    )
    response = asyncio.run(
        provider.generate(
            ModelRequest(
                model="account-enabled-model",
                messages=[
                    ModelMessage(role="system", content="Use JSON."),
                    ModelMessage(role="user", content="Return a short response."),
                ],
                response_schema={
                    "type": "object",
                    "properties": {"answer": {"type": "string"}},
                    "required": ["answer"],
                },
            )
        )
    )

    assert response.content == '{"answer":"mock response"}'
    assert response.input_tokens == 12
    assert response.output_tokens == 4
    assert response.usage_source == "provider"
    assert observed["model"] == "account-enabled-model"
    assert observed["config"]["response_mime_type"] == "application/json"
    assert observed["config"]["response_json_schema"]["required"] == ["answer"]
    assert observed["config"]["system_instruction"] == "Use JSON."


def test_provider_registry_supports_gemini_without_exposing_credentials() -> None:
    settings = Settings(
        model_provider="gemini",
        gemini_api_key=SecretStr("never-return-this"),
        gemini_model="account-enabled-model",
        agent_models={"atlas": "research-model"},
    )
    providers = ProviderRegistry(settings)

    assert providers.provider_status == "configured"
    assert providers.provider_name == "gemini"
    assert providers.model_for_agent("nexus") == "account-enabled-model"
    assert providers.model_for_agent("atlas") == "research-model"
    assert "never-return-this" not in providers.status_message


def test_openai_compatible_adapter_keeps_structured_json_support(monkeypatch) -> None:
    observed = {}

    class MockAsyncClient:
        def __init__(self, *, timeout):
            observed["timeout"] = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            assert len(args) == 3
            return None

        async def post(self, url, *, headers, json):
            observed.update(url=url, headers=headers, payload=json)
            return httpx.Response(
                200,
                json={
                    "model": "actual-test-model",
                    "choices": [{"message": {"content": '{"answer":"ok"}'}}],
                    "usage": {"prompt_tokens": 9, "completion_tokens": 3},
                },
                request=httpx.Request("POST", url),
            )

    monkeypatch.setattr(httpx, "AsyncClient", MockAsyncClient)
    provider = OpenAICompatibleProvider(
        base_url="https://provider.test/v1",
        api_key="server-secret",
        timeout_seconds=5,
    )
    response = asyncio.run(
        provider.generate(
            ModelRequest(
                model="configured-model",
                messages=[ModelMessage(role="user", content="Return JSON.")],
                response_schema={"type": "object"},
            )
        )
    )

    assert response.content == '{"answer":"ok"}'
    assert response.model == "actual-test-model"
    assert response.input_tokens == 9
    assert response.output_tokens == 3
    assert observed["url"] == "https://provider.test/v1/chat/completions"
    assert observed["headers"]["Authorization"] == "Bearer server-secret"
    assert observed["payload"]["response_format"] == {"type": "json_object"}
