from fastapi import APIRouter
from fastapi import Depends

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.schemas.conversation import UsageSummary
from app.services.auth_service import AuthIdentity
from app.services.runtime import mission_store

router = APIRouter(prefix="/usage", tags=["usage"])


@router.get("", response_model=UsageSummary)
def get_usage_summary(
    current_user: AuthIdentity = Depends(get_current_user),
) -> UsageSummary:
    settings = get_settings()
    return mission_store.usage_summary(
        max_calls=settings.max_model_calls_per_mission,
        max_tokens=settings.max_model_tokens_per_mission,
        user_id=current_user.id,
    )
