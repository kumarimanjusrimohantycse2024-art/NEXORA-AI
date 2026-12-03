from app.core.config import Settings, get_settings
from app.services.providers.base import ModelProvider
from app.services.providers.openai_compatible import OpenAICompatibleProvider


class ProviderRegistry:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    @property
    def provider_status(self) -> str:
        return "configured" if self.get_provider() is not None else "provider_not_configured"

    @property
    def provider_name(self) -> str | None:
        return self._settings.model_provider if self.get_provider() is not None else None

    @property
    def model_name(self) -> str | None:
        return self._settings.model_name if self.get_provider() is not None else None

    def get_provider(self) -> ModelProvider | None:
        settings = self._settings
        if not (
            settings.model_provider == "openai_compatible"
            and settings.model_base_url
            and settings.model_name
            and settings.model_api_key
            and settings.model_api_key.get_secret_value()
        ):
            return None
        return OpenAICompatibleProvider(
            base_url=settings.model_base_url,
            api_key=settings.model_api_key.get_secret_value(),
            timeout_seconds=settings.mission_timeout_seconds,
        )
