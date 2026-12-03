import asyncio
from types import SimpleNamespace

import httpx
import pytest
from google.genai import errors as genai_errors
from pydantic import SecretStr

from app.core.config import Settings
from app.schemas.model import ModelMessage, ModelRequest, ModelResponse
from app.services.providers.base import ProviderError
from app.services.providers.diagnostics import check_gemini_connectivity
from app.services.providers import gemini as gemini_module
from app.services.providers.gemini import GeminiProvider
from app.services.providers.gateway import ModelGateway, ModelGatewayError
from app.services.providers.openai_compatible import OpenAICompatibleProvider
from app.services.providers.registry import ProviderRegistry


def _api_error(
    http_status: int,
    google_error: str,
    message: str,
    *,
    retry_after: str | None = None,
) -> genai_errors.APIError:
    headers = {"Retry-After": retry_after} if retry_after is not None else {}
    response = httpx.Response(
        http_status,
        headers=headers,
        request=httpx.Request("POST", "https://generativelanguage.googleapis.com"),
    )
    error_type = (
        genai_errors.ServerError
        if http_status >= 500
        else genai_errors.ClientError
    )
    return error_type(
        http_status,
        {
            "error": {
                "code": http_status,
                "status": google_error,
                "message": message,
            }
        },
        response,
    )


def _successful_response() -> SimpleNamespace:
    return SimpleNamespace(
        text='{"answer":"ok"}',
        usage_metadata=None,
        model_version="test-model",
    )


def _capture_retry_delays(monkeypatch) -> list[float]:
    delays = []

    async def sleep(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr(gemini_module.asyncio, "sleep", sleep)
    monkeypatch.setattr(
        gemini_module.random,
        "uniform",
        lambda lower, upper: max(lower, upper),
    )
    return delays


def _request(model: str = "account-enabled-model") -> ModelRequest:
    return ModelRequest(
        model=model,
        messages=[ModelMessage(role="user", content="Return JSON.")],
    )


def _provider_error(
    provider: GeminiProvider,
    error: Exception,
) -> ProviderError:
    async def fail(**_kwargs):
        assert _kwargs["model"]
        raise error

    provider._client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(generate_content=fail),
        )
    )
    with pytest.raises(ProviderError) as raised:
        asyncio.run(provider.generate(_request()))
    return raised.value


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


def test_gemini_invalid_model_exposes_sanitized_google_diagnostic() -> None:
    provider = GeminiProvider(api_key="test-only", timeout_seconds=2)
    error = _api_error(
        404,
        "NOT_FOUND",
        "models/missing-model is not found",
    )

    caught = _provider_error(provider, error)

    assert caught.http_status == 404
    assert caught.provider_code == "NOT_FOUND"
    assert caught.exception_type == "ClientError"
    assert "HTTP 404" in str(caught)
    assert "NOT_FOUND" in str(caught)
    assert "missing-model is not found" in str(caught)


def test_gemini_invalid_api_key_diagnostic_redacts_credentials(caplog) -> None:
    secret = "fake-api-key-for-redaction"
    provider = GeminiProvider(api_key=secret, timeout_seconds=2)
    error = _api_error(
        403,
        "PERMISSION_DENIED",
        f"Invalid key {secret}; Authorization: Bearer {secret}",
    )

    caught = _provider_error(provider, error)

    assert caught.http_status == 403
    assert caught.provider_code == "PERMISSION_DENIED"
    assert "HTTP 403" in str(caught)
    assert secret not in str(caught)
    assert "Authorization: [REDACTED]" in str(caught)
    assert "http_status=403" in caplog.text
    assert "PERMISSION_DENIED" in caplog.text
    assert secret not in caplog.text


def test_gemini_retries_503_then_succeeds(monkeypatch, caplog) -> None:
    provider = GeminiProvider(api_key="test-only", timeout_seconds=20)
    delays = _capture_retry_delays(monkeypatch)
    calls = 0

    async def generate_content(**kwargs):
        nonlocal calls
        assert kwargs["model"]
        calls += 1
        if calls == 1:
            raise _api_error(503, "UNAVAILABLE", "The model is currently busy.")
        return _successful_response()

    provider._client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content),
        )
    )
    result = asyncio.run(provider.generate(_request()))

    assert result.content == '{"answer":"ok"}'
    assert calls == 2
    assert delays == [0.5]
    assert "UNAVAILABLE" in caplog.text


def test_gemini_retries_429_and_respects_retry_after(monkeypatch) -> None:
    provider = GeminiProvider(api_key="test-only", timeout_seconds=20)
    delays = _capture_retry_delays(monkeypatch)
    calls = 0

    async def generate_content(**kwargs):
        nonlocal calls
        assert kwargs["model"]
        calls += 1
        if calls == 1:
            raise _api_error(
                429,
                "RESOURCE_EXHAUSTED",
                "Quota exceeded temporarily.",
                retry_after="3",
            )
        return _successful_response()

    provider._client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content),
        )
    )
    result = asyncio.run(provider.generate(_request()))

    assert result.content == '{"answer":"ok"}'
    assert calls == 2
    assert delays == [3.0]


def test_repeated_503_exhaustion_uses_one_usage_record(
    monkeypatch,
    caplog,
) -> None:
    settings = Settings(
        model_provider="gemini",
        gemini_api_key=SecretStr("test-only"),
        gemini_model="account-enabled-model",
        model_call_timeout_seconds=20,
    )
    provider = GeminiProvider(api_key="test-only", timeout_seconds=20)
    providers = ProviderRegistry(settings)
    providers._providers["gemini"] = provider
    delays = _capture_retry_delays(monkeypatch)
    calls = 0

    async def generate_content(**kwargs):
        nonlocal calls
        assert kwargs["model"]
        calls += 1
        raise _api_error(503, "UNAVAILABLE", "The model is currently busy.")

    provider._client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content),
        )
    )

    class UsageStore:
        def __init__(self) -> None:
            self.reservations = []
            self.finishes = []

        def reserve_usage(self, **_kwargs):
            self.reservations.append(_kwargs)
            return "usage-1"

        def finish_usage(self, usage_id, **kwargs):
            self.finishes.append((usage_id, kwargs))

    store = UsageStore()
    gateway = ModelGateway(providers, store, settings)
    with pytest.raises(ModelGatewayError) as raised:
        asyncio.run(
            gateway.generate(
                _request(),
                mission_id="mission-1",
                conversation_id=None,
                task_key="task-1",
                agent_id="nexus",
                call_type="test",
            )
        )

    assert calls == 3
    assert delays == [0.5, 1.0]
    assert len(store.reservations) == 1
    assert len(store.finishes) == 1
    assert store.finishes[0][1]["status"] == "failed"
    assert raised.value.code == "provider_request_failed"
    assert "temporarily unavailable after 3 attempt(s)" in str(raised.value)
    assert "UNAVAILABLE" in caplog.text


@pytest.mark.parametrize(
    ("http_status", "google_error"),
    [
        (400, "INVALID_ARGUMENT"),
        (403, "PERMISSION_DENIED"),
        (404, "NOT_FOUND"),
    ],
)
def test_non_retryable_gemini_errors_are_not_retried(
    monkeypatch,
    http_status: int,
    google_error: str,
) -> None:
    provider = GeminiProvider(api_key="test-only", timeout_seconds=20)
    delays = _capture_retry_delays(monkeypatch)
    calls = 0

    async def generate_content(**kwargs):
        nonlocal calls
        assert kwargs["model"]
        calls += 1
        raise _api_error(http_status, google_error, "Request was rejected.")

    provider._client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content),
        )
    )
    with pytest.raises(ProviderError):
        asyncio.run(provider.generate(_request()))

    assert calls == 1
    assert delays == []


def test_retry_after_beyond_request_deadline_does_not_retry(monkeypatch) -> None:
    provider = GeminiProvider(api_key="test-only", timeout_seconds=1)
    delays = _capture_retry_delays(monkeypatch)
    calls = 0

    async def generate_content(**kwargs):
        nonlocal calls
        assert kwargs["model"]
        calls += 1
        raise _api_error(
            503,
            "UNAVAILABLE",
            "The model is currently busy.",
            retry_after="60",
        )

    provider._client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content),
        )
    )
    with pytest.raises(ProviderError, match="temporarily unavailable"):
        asyncio.run(provider.generate(_request()))

    assert calls == 1
    assert delays == []


def test_gemini_disables_sdk_retries_for_bounded_manual_retry_budget(monkeypatch) -> None:
    observed = {}

    class MockClient:
        def __init__(self, *, api_key, http_options):
            observed["api_key"] = api_key
            observed["http_options"] = http_options

    monkeypatch.setattr(gemini_module.genai, "Client", MockClient)
    GeminiProvider(api_key="test-only", timeout_seconds=2)

    assert observed["http_options"].retry_options.attempts == 1


def test_gemini_timeout_has_safe_diagnostic() -> None:
    provider = GeminiProvider(api_key="test-only", timeout_seconds=2)
    caught = _provider_error(provider, httpx.ReadTimeout("private transport details"))

    assert caught.http_status is None
    assert caught.exception_type == "ReadTimeout"
    assert "timed out" in str(caught)
    assert "private transport details" not in str(caught)


def test_gemini_connectivity_check_makes_one_structured_request() -> None:
    settings = Settings(
        model_provider="gemini",
        gemini_api_key=SecretStr("test-only"),
        gemini_model="account-enabled-model",
    )
    providers = ProviderRegistry(settings)
    observed = {}

    class MockProvider:
        name = "gemini"

        async def generate(self, request):
            observed["request"] = request
            return ModelResponse(
                status="completed",
                content='{"answer":"OK","assumptions":[],"caveats":[],"unsupported_claims":[]}',
                provider="gemini",
                model=request.model,
            )

    providers._providers["gemini"] = MockProvider()
    result = asyncio.run(
        check_gemini_connectivity(providers=providers, settings=settings)
    )

    assert result.status == "connected"
    assert result.model == "account-enabled-model"
    assert observed["request"].max_tokens == 64
    assert observed["request"].response_schema is not None


def test_gemini_connectivity_reports_safe_structured_output_errors() -> None:
    settings = Settings(
        model_provider="gemini",
        gemini_api_key=SecretStr("test-only"),
        gemini_model="account-enabled-model",
    )
    providers = ProviderRegistry(settings)

    class MockProvider:
        name = "gemini"

        async def generate(self, request):
            return ModelResponse(
                status="completed",
                content="private generated content that is not JSON",
                provider="gemini",
                model=request.model,
            )

    providers._providers["gemini"] = MockProvider()
    result = asyncio.run(
        check_gemini_connectivity(providers=providers, settings=settings)
    )

    assert result.status == "failed"
    assert result.exception_type == "ValidationError"
    assert "json_invalid" in result.message
    assert "private generated content" not in result.message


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
