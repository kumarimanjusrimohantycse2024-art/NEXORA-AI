from fastapi import APIRouter, HTTPException, status

from app.schemas.agent import AgentListResponse, AgentProfile
from app.services.agent_registry import agent_registry

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("", response_model=AgentListResponse)
def list_agents() -> AgentListResponse:
    agents = agent_registry.list_agents()
    return AgentListResponse(agents=agents, total=len(agents))


@router.get("/{agent_id}", response_model=AgentProfile)
def get_agent(agent_id: str) -> AgentProfile:
    agent = agent_registry.get_agent(agent_id)
    if agent is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "agent_not_found", "message": f"Agent '{agent_id}' was not found."},
        )
    return agent
