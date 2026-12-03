from google import genai
from google.genai import types

from app.schemas.model import ModelRequest, ModelResponse
from app.services.providers.base import ProviderError


class GeminiProvider:
    name = "gemini"

    def __init__(self, *, api_key: str, timeout_seconds: float) -> None:
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000)),
        )

    async def generate(self, request: ModelRequest) -> ModelResponse:
        system_parts = [
            message.content for message in request.messages if message.role == "system"
        ]
        contents = [
            {
                "role": "model" if message.role == "assistant" else "user",
                "parts": [{"text": message.content}],
            }
            for message in request.messages
            if message.role != "system"
        ]
        if not contents:
            raise ProviderError("A Gemini request must include user content.")

        config: dict[str, object] = {
            "system_instruction": "\n\n".join(system_parts) or None,
            "temperature": request.temperature,
            "max_output_tokens": request.max_tokens,
        }
        if request.response_schema is not None:
            config["response_mime_type"] = "application/json"
            config["response_json_schema"] = request.response_schema

        try:
            response = await self._client.aio.models.generate_content(
                model=request.model,
                contents=contents,
                config=config,
            )
        except Exception as error:
            raise ProviderError("The configured Gemini request failed.") from error

        content = response.text
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("Gemini returned empty content.")
        usage = response.usage_metadata
        input_tokens = getattr(usage, "prompt_token_count", None)
        output_tokens = getattr(usage, "candidates_token_count", None)
        returned_model = getattr(response, "model_version", None)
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
