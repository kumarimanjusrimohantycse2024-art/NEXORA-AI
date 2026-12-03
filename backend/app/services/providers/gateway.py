import asyncio
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings
from app.schemas.model import ModelRequest, ModelResponse
from app.services.mission_state import MissionStateStore, ModelBudgetExceeded
from app.services.providers.base import ProviderError
from app.services.providers.registry import ProviderRegistry

ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


class ModelGatewayError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class GeneratedModelResponse:
    response: ModelResponse
    structured: BaseModel | None


class ModelGateway:
    def __init__(
        self,
        providers: ProviderRegistry,
        store: MissionStateStore,
        settings: Settings | None = None,
    ) -> None:
        self._providers = providers
        self._store = store
        self._settings = settings or get_settings()

    async def generate(
        self,
        request: ModelRequest,
        *,
        mission_id: str | None,
        conversation_id: str | None,
        task_key: str | None,
        agent_id: str,
        call_type: str,
        response_model: type[ResponseModel] | None = None,
    ) -> GeneratedModelResponse:
        model_name = self._providers.model_for_agent(agent_id)
        provider = self._providers.get_provider(agent_id)
        if provider is None or model_name is None:
            self._record_unconfigured(
                mission_id=mission_id,
                conversation_id=conversation_id,
                task_key=task_key,
                agent_id=agent_id,
                call_type=call_type,
                model_name=model_name or "unconfigured",
            )
            raise ModelGatewayError(
                "provider_not_configured",
                "No usable model provider is configured. Add server-side provider settings.",
            )

        schema = response_model.model_json_schema() if response_model else None
        request = request.model_copy(
            update={
                "model": model_name,
                "max_tokens": min(
                    request.max_tokens,
                    self._settings.max_model_output_tokens,
                ),
                "response_schema": schema or request.response_schema,
            }
        )
        input_estimate = self._estimate_tokens(
            "\n".join(message.content for message in request.messages)
        )
        try:
            usage_id = self._store.reserve_usage(
                mission_id=mission_id,
                conversation_id=conversation_id,
                task_key=task_key,
                agent_id=agent_id,
                provider_name=provider.name,
                model_name=model_name,
                call_type=call_type,
                estimated_input_tokens=input_estimate,
                reserved_output_tokens=request.max_tokens,
                max_calls=self._settings.max_model_calls_per_mission,
                max_tokens=self._settings.max_model_tokens_per_mission,
                max_user_calls_per_day=(
                    self._settings.max_model_calls_per_user_per_day
                ),
                max_user_tokens_per_day=(
                    self._settings.max_model_tokens_per_user_per_day
                ),
            )
        except ModelBudgetExceeded as error:
            code = str(error)
            self._store.add_event(
                mission_id=mission_id,
                conversation_id=conversation_id,
                task_key=task_key,
                actor=agent_id,
                event_type="model_budget_rejected",
                metadata={"error_code": code, "call_type": call_type},
            )
            raise ModelGatewayError(
                code,
                _budget_message(code),
            ) from error

        try:
            response = await asyncio.wait_for(
                provider.generate(request),
                timeout=self._settings.model_call_timeout_seconds,
            )
            if response.status != "completed" or not response.content:
                raise ProviderError("The provider returned no usable content.")
            structured = (
                response_model.model_validate_json(response.content)
                if response_model is not None
                else None
            )
        except asyncio.CancelledError:
            self._store.finish_usage(
                usage_id,
                input_tokens=0,
                output_tokens=0,
                status="cancelled",
                error_code="model_call_cancelled",
            )
            raise
        except asyncio.TimeoutError as error:
            self._store.finish_usage(
                usage_id,
                input_tokens=input_estimate,
                output_tokens=0,
                status="failed",
                error_code="model_call_timeout",
            )
            raise ModelGatewayError(
                "model_call_timeout",
                "The model provider did not respond before the configured timeout.",
            ) from error
        except ValidationError as error:
            self._store.finish_usage(
                usage_id,
                input_tokens=input_estimate,
                output_tokens=0,
                status="invalid_response",
                error_code="invalid_model_response",
            )
            raise ModelGatewayError(
                "invalid_model_response",
                "The model response did not match the required structured output.",
            ) from error
        except ProviderError as error:
            self._store.finish_usage(
                usage_id,
                input_tokens=input_estimate,
                output_tokens=0,
                status="failed",
                error_code="provider_request_failed",
            )
            safe_message = (
                str(error)
                if provider.name == "gemini"
                and (error.http_status is not None or error.exception_type is not None)
                else "The configured model provider request failed."
            )
            raise ModelGatewayError(
                "provider_request_failed",
                safe_message,
            ) from error
        except Exception as error:
            self._store.finish_usage(
                usage_id,
                input_tokens=input_estimate,
                output_tokens=0,
                status="failed",
                error_code="provider_request_failed",
            )
            raise ModelGatewayError(
                "provider_request_failed",
                f"Provider integration failed ({type(error).__name__}); details omitted.",
            ) from None

        input_tokens = response.input_tokens or input_estimate
        output_tokens = response.output_tokens or self._estimate_tokens(response.content or "")
        self._store.finish_usage(
            usage_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            status="completed",
        )
        return GeneratedModelResponse(response=response, structured=structured)

    def _record_unconfigured(
        self,
        *,
        mission_id: str | None,
        conversation_id: str | None,
        task_key: str | None,
        agent_id: str,
        call_type: str,
        model_name: str,
    ) -> None:
        usage_id = self._store.reserve_usage(
            mission_id=mission_id,
            conversation_id=conversation_id,
            task_key=task_key,
            agent_id=agent_id,
            provider_name=self._providers.provider_name or "unconfigured",
            model_name=model_name,
            call_type=call_type,
            estimated_input_tokens=0,
            reserved_output_tokens=0,
            max_calls=self._settings.max_model_calls_per_mission,
            max_tokens=self._settings.max_model_tokens_per_mission,
            max_user_calls_per_day=self._settings.max_model_calls_per_user_per_day,
            max_user_tokens_per_day=self._settings.max_model_tokens_per_user_per_day,
        )
        self._store.finish_usage(
            usage_id,
            input_tokens=0,
            output_tokens=0,
            status="provider_not_configured",
            error_code="provider_not_configured",
        )

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        return (len(text) + 3) // 4


def _budget_message(code: str) -> str:
    if code == "user_daily_model_call_limit_exceeded":
        return "The account's daily AI call limit has been reached."
    if code == "user_daily_model_token_limit_exceeded":
        return "The account's daily AI token limit has been reached."
    return "The configured per-mission model usage limit has been reached."
