from fastapi import APIRouter

from app.schemas.orchestrator import OrchestratorStatusResponse
from app.services.runtime import nexus

router = APIRouter(prefix="/orchestrator", tags=["orchestrator"])


@router.get("/status", response_model=OrchestratorStatusResponse)
def get_orchestrator_status() -> OrchestratorStatusResponse:
    return nexus.get_status()
