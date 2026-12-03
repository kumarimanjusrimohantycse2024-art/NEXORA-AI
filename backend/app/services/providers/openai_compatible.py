import httpx

from app.schemas.model import ModelRequest, ModelResponse
from app.services.providers.base import ProviderError


class OpenAICompatibleProvider:
    name = "openai_compatible"

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        timeout_seconds: float,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds

    async def generate(self, request: ModelRequest) -> ModelResponse:
        payload = {
            "model": request.model,
            "messages": [message.model_dump() for message in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        if request.response_schema is not None:
            payload["response_format"] = {"type": "json_object"}
        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                response = await client.post(
                    f"{self._base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    json=payload,
                )
                response.raise_for_status()
                body = response.json()
        except httpx.HTTPError as error:
            raise ProviderError("The configured model provider request failed.") from error
        except ValueError as error:
            raise ProviderError("The configured model provider returned invalid JSON.") from error

        try:
            content = body["choices"][0]["message"]["content"]
            returned_model = body.get("model", request.model)
        except (KeyError, IndexError, TypeError) as error:
            raise ProviderError("The configured model provider response has an invalid shape.") from error
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("The configured model provider returned empty content.")
        usage = body.get("usage")
        input_tokens = usage.get("prompt_tokens") if isinstance(usage, dict) else None
        output_tokens = usage.get("completion_tokens") if isinstance(usage, dict) else None
        return ModelResponse(
            status="completed",
            content=content.strip(),
            provider=self.name,
            model=returned_model if isinstance(returned_model, str) else request.model,
            input_tokens=input_tokens if isinstance(input_tokens, int) else None,
            output_tokens=output_tokens if isinstance(output_tokens, int) else None,
            usage_source=(
                "provider"
                if isinstance(input_tokens, int) and isinstance(output_tokens, int)
                else "estimated"
            ),
        )
