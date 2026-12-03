from app.core.config import Settings, get_settings
from app.services.providers.base import ModelProvider
from app.services.providers.gemini import GeminiProvider
from app.services.providers.openai_compatible import OpenAICompatibleProvider


class ProviderRegistry:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._providers: dict[str, ModelProvider] = {}

    @property
    def provider_status(self) -> str:
        if self._settings.model_provider is None:
            return "provider_not_configured"
        if self._settings.model_provider not in {"gemini", "openai_compatible"}:
            return "configuration_error"
        return "configured" if self.get_provider() is not None else "provider_not_configured"

    @property
    def provider_name(self) -> str | None:
        return self._settings.model_provider if self.provider_status == "configured" else None

    @property
    def model_name(self) -> str | None:
        return self.model_for_agent("nexus") if self.get_provider() is not None else None

    @property
    def status_message(self) -> str:
        status = self.provider_status
        if status == "configured":
            return "Provider credentials are configured; live connectivity is checked on use."
        if status == "configuration_error":
            return "The selected model provider is unsupported."
        if self._settings.model_provider == "gemini" and not self._gemini_key:
            return "Set NEXORA_GEMINI_API_KEY to enable Gemini inference."
        if self._settings.model_provider == "gemini" and not (
            self._settings.gemini_model or self._settings.model_name
        ):
            return "Set NEXORA_GEMINI_MODEL to an account-enabled Gemini model."
        if self._settings.model_provider == "openai_compatible":
            missing = [
                name
                for name, value in (
                    ("NEXORA_MODEL_BASE_URL", self._settings.model_base_url),
                    ("NEXORA_MODEL_API_KEY", self._openai_key),
                    ("NEXORA_MODEL_NAME", self._settings.model_name),
                )
                if not value
            ]
            if missing:
                return f"Missing provider settings: {', '.join(missing)}."
        return "No model provider is configured; mission execution will fail honestly."

    @property
    def selected_model(self) -> str | None:
        return self.model_for_agent("nexus") if self.provider_status == "configured" else None

    def model_for_agent(self, agent_id: str) -> str | None:
        override = self._settings.agent_models.get(agent_id)
        if override:
            return override
        if self._settings.model_provider == "gemini":
            return self._settings.gemini_model or self._settings.model_name
        if self._settings.model_provider == "openai_compatible":
            return self._settings.model_name
        return None

    def get_provider(self, agent_id: str = "nexus") -> ModelProvider | None:
        settings = self._settings
        model_name = self.model_for_agent(agent_id)
        if settings.model_provider == "gemini" and self._gemini_key and model_name:
            if "gemini" not in self._providers:
                self._providers["gemini"] = GeminiProvider(
                    api_key=self._gemini_key,
                    timeout_seconds=settings.model_call_timeout_seconds,
                )
            return self._providers["gemini"]
        if (
            settings.model_provider == "openai_compatible"
            and settings.model_base_url
            and model_name
            and self._openai_key
        ):
            provider_key = f"openai_compatible:{settings.model_base_url}"
            if provider_key not in self._providers:
                self._providers[provider_key] = OpenAICompatibleProvider(
                    base_url=settings.model_base_url,
                    api_key=self._openai_key,
                    timeout_seconds=settings.model_call_timeout_seconds,
                )
            return self._providers[provider_key]
        return None

    @property
    def _gemini_key(self) -> str | None:
        if self._settings.gemini_api_key:
            return self._settings.gemini_api_key.get_secret_value() or None
        return None

    @property
    def _openai_key(self) -> str | None:
        key = self._settings.model_api_key
        return key.get_secret_value() or None if key else None
