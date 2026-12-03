import asyncio
import re

from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.schemas.model import (
    ModelMessage,
    ModelRequest,
    ProviderConnectivityResult,
)
from app.schemas.orchestrator import AgentStructuredResponse
from app.services.providers.base import ProviderError
from app.services.providers.registry import ProviderRegistry


async def check_gemini_connectivity(
    *,
    providers: ProviderRegistry | None = None,
    settings: Settings | None = None,
) -> ProviderConnectivityResult:
    settings = settings or get_settings()
    providers = providers or ProviderRegistry(settings)
    model = providers.model_for_agent("nexus")
    provider = providers.get_provider("nexus")
    if provider is None or model is None or providers.provider_name != "gemini":
        return ProviderConnectivityResult(
            status="provider_not_configured",
            provider="gemini",
            model=model,
            message="Gemini provider credentials and model configuration are required.",
        )

    request = ModelRequest(
        model=model,
        messages=[
            ModelMessage(
                role="system",
                content="Return only the requested structured JSON.",
            ),
            ModelMessage(
                role="user",
                content=(
                    "Return an answer of OK and empty arrays for assumptions, caveats, "
                    "and unsupported_claims."
                ),
            ),
        ],
        temperature=0,
        max_tokens=64,
        response_schema=AgentStructuredResponse.model_json_schema(),
    )
    try:
        response = await asyncio.wait_for(
            provider.generate(request),
            timeout=settings.model_call_timeout_seconds + 1,
        )
        if response.status != "completed" or not response.content:
            raise ProviderError("Gemini returned empty content.")
        AgentStructuredResponse.model_validate_json(response.content)
    except ProviderError as error:
        return ProviderConnectivityResult(
            status="failed",
            provider="gemini",
            model=model,
            http_status=error.http_status,
            google_error_code=error.provider_code,
            exception_type=error.exception_type,
            message=str(error),
        )
    except TimeoutError as error:
        return ProviderConnectivityResult(
            status="failed",
            provider="gemini",
            model=model,
            exception_type=type(error).__name__,
            message="Gemini connectivity check timed out.",
        )
    except ValidationError as error:
        validation_issues = _validation_issue_summary(error)
        return ProviderConnectivityResult(
            status="failed",
            provider="gemini",
            model=model,
            exception_type=type(error).__name__,
            message=(
                "Gemini returned content that did not match the application response schema"
                f" ({validation_issues})."
            ),
        )
    except Exception as error:
        exception_type = re.sub(r"[^A-Za-z0-9_.]", "", type(error).__name__)[:80]
        return ProviderConnectivityResult(
            status="failed",
            provider="gemini",
            model=model,
            exception_type=exception_type or "Exception",
            message=f"Gemini connectivity check failed ({exception_type or 'Exception'}); details omitted.",
        )

    return ProviderConnectivityResult(
        status="connected",
        provider="gemini",
        model=model,
        message="Gemini returned valid structured output for one minimal request.",
    )


def _validation_issue_summary(error: ValidationError) -> str:
    issues = []
    for issue in error.errors(include_input=False)[:5]:
        location = ".".join(
            re.sub(r"[^A-Za-z0-9_.-]", "", str(part))[:80]
            for part in issue.get("loc", ())
        ) or "$"
        issue_type = re.sub(r"[^A-Za-z0-9_.-]", "", str(issue.get("type", "invalid")))
        issues.append(f"{location}: {issue_type or 'invalid'}")
    return "; ".join(issues) or "invalid structured output"


def main() -> int:
    result = asyncio.run(check_gemini_connectivity())
    print(result.model_dump_json(indent=2))
    return 0 if result.status == "connected" else 1


if __name__ == "__main__":
    raise SystemExit(main())
