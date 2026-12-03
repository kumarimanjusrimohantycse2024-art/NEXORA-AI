from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.conversation import UsageSummary
from app.services.runtime import mission_store

router = APIRouter(prefix="/usage", tags=["usage"])


@router.get("", response_model=UsageSummary)
def get_usage_summary() -> UsageSummary:
    settings = get_settings()
    return mission_store.usage_summary(
        max_calls=settings.max_model_calls_per_mission,
        max_tokens=settings.max_model_tokens_per_mission,
    )
