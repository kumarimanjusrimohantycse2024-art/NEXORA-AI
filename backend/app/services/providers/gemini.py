import asyncio
import logging
import math
import random
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.schemas.model import ModelRequest, ModelResponse
from app.services.providers.base import ProviderError

_LOGGER = logging.getLogger(__name__)
_RETRYABLE_HTTP_STATUSES = frozenset({429, 500, 502, 503, 504})
_MAX_RETRIES = 2
_INITIAL_RETRY_DELAY_SECONDS = 0.5
_MAX_RETRY_DELAY_SECONDS = 4.0

_SECRET_ASSIGNMENT = re.compile(
    r"(?i)(\b(?:authorization|x-goog-api-key|api[_ -]?key)\b\s*[:=]\s*)"
    r"(?:bearer\s+)?[^,\s;&]+"
)
_URL_KEY = re.compile(r"(?i)([?&]key=)[^&\s]+")
_BEARER_TOKEN = re.compile(r"(?i)\bbearer\s+[a-z0-9._~+/-]+")
_GOOGLE_KEY = re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b")


class GeminiProvider:
    name = "gemini"

    def __init__(self, *, api_key: str, timeout_seconds: float) -> None:
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=int(timeout_seconds * 1000),
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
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

        deadline = asyncio.get_running_loop().time() + self._timeout_seconds
        response = None
        max_attempts = _MAX_RETRIES + 1
        for attempt in range(1, max_attempts + 1):
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                raise ProviderError(
                    "Gemini is temporarily unavailable; the configured request time limit was reached.",
                    exception_type="TimeoutError",
                )
            try:
                response = await asyncio.wait_for(
                    self._client.aio.models.generate_content(
                        model=request.model,
                        contents=contents,
                        config=config,
                    ),
                    timeout=remaining,
                )
                break
            except genai_errors.APIError as error:
                http_status = error.code if isinstance(error.code, int) else None
                provider_code = (
                    error.status
                    if isinstance(error.status, str)
                    and re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,79}", error.status)
                    else None
                )
                message = _sanitize_message(error.message, self._api_key)
                retryable = http_status in _RETRYABLE_HTTP_STATUSES
                delay = _retry_delay(error, attempt)
                remaining = deadline - asyncio.get_running_loop().time()
                should_retry = (
                    retryable
                    and attempt < max_attempts
                    and delay < remaining
                )
                _LOGGER.warning(
                    "Gemini API request failed: http_status=%s google_error=%s "
                    "attempt=%d/%d retrying=%s message=%s",
                    http_status,
                    provider_code or "unavailable",
                    attempt,
                    max_attempts,
                    should_retry,
                    message,
                )
                if should_retry:
                    await asyncio.sleep(delay)
                    continue
                raise _provider_api_error(
                    error,
                    api_key=self._api_key,
                    attempts=attempt,
                    retryable=retryable,
                ) from None
            except (TimeoutError, httpx.TimeoutException) as error:
                _LOGGER.warning(
                    "Gemini request timed out on attempt %d/%d.",
                    attempt,
                    max_attempts,
                )
                raise ProviderError(
                    "Gemini request timed out before a response was received.",
                    exception_type=type(error).__name__,
                ) from None
            except Exception as error:
                raise ProviderError(
                    "Gemini request failed before a provider response was received.",
                    exception_type=type(error).__name__,
                ) from None

        if response is None:
            raise ProviderError(
                "Gemini request did not return a response.",
                exception_type="ResponseUnavailable",
            )

        try:
            content = response.text
        except Exception as error:
            raise ProviderError(
                "Gemini returned a response that could not be read.",
                exception_type=type(error).__name__,
            ) from None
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


def _sanitize_message(message: object, api_key: str) -> str:
    if not isinstance(message, str) or not message.strip():
        return "Google returned an error without a message."
    sanitized = message.strip()
    if api_key:
        sanitized = sanitized.replace(api_key, "[REDACTED]")
    sanitized = _SECRET_ASSIGNMENT.sub(r"\1[REDACTED]", sanitized)
    sanitized = _URL_KEY.sub(r"\1[REDACTED]", sanitized)
    sanitized = _BEARER_TOKEN.sub("Bearer [REDACTED]", sanitized)
    sanitized = _GOOGLE_KEY.sub("[REDACTED]", sanitized)
    return sanitized[:500]


def _retry_delay(error: genai_errors.APIError, retry_number: int) -> float:
    retry_after = _retry_after_seconds(error)
    if retry_after is not None:
        return retry_after
    max_delay = min(
        _INITIAL_RETRY_DELAY_SECONDS * (2 ** (retry_number - 1)),
        _MAX_RETRY_DELAY_SECONDS,
    )
    return random.uniform(0, max_delay)


def _retry_after_seconds(error: genai_errors.APIError) -> float | None:
    response = error.response
    headers = getattr(response, "headers", None)
    if headers is None:
        return None
    retry_after = headers.get("Retry-After")
    if not isinstance(retry_after, str) or not retry_after.strip():
        return None
    retry_after = retry_after.strip()
    try:
        seconds = float(retry_after)
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(retry_after)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            seconds = (retry_at - datetime.now(timezone.utc)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            return None
    if not math.isfinite(seconds):
        return None
    return max(0.0, seconds)


def _provider_api_error(
    error: genai_errors.APIError,
    *,
    api_key: str,
    attempts: int,
    retryable: bool,
) -> ProviderError:
    http_status = error.code if isinstance(error.code, int) else None
    provider_code = (
        error.status
        if isinstance(error.status, str)
        and re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,79}", error.status)
        else None
    )
    message = _sanitize_message(error.message, api_key)
    status_text = (
        f"HTTP {http_status}" if http_status is not None else "HTTP status unavailable"
    )
    code_text = f"; Google error {provider_code}" if provider_code else ""
    if retryable:
        user_message = (
            f"Gemini is temporarily unavailable after {attempts} attempt(s) "
            f"({status_text}{code_text}). {message} Please try again shortly."
        )
    else:
        user_message = (
            f"Gemini API request failed ({status_text}{code_text}): {message}"
        )
    return ProviderError(
        user_message,
        http_status=http_status,
        provider_code=provider_code,
        exception_type=type(error).__name__,
    )
