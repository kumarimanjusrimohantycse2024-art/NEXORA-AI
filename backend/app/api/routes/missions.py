from fastapi import APIRouter, HTTPException, status

from app.schemas.mission import (
    Mission,
    MissionListResponse,
    MissionMessagesResponse,
    MissionPlanRequest,
)
from app.services.agent_registry import agent_registry
from app.services.mission_state import MissionNotFoundError, MissionStateConflict
from app.services.runtime import mission_store, nexus

router = APIRouter(prefix="/missions", tags=["missions"])


@router.post("/plan", response_model=Mission, status_code=status.HTTP_201_CREATED)
async def plan_mission(request: MissionPlanRequest) -> Mission:
    invalid_agents = [
        agent_id
        for agent_id in request.agent_ids
        if agent_id == "nexus" or agent_registry.get_agent(agent_id) is None
    ]
    if invalid_agents:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_council_agents",
                "message": "Council participants must be registered specialist agents.",
            },
        )
    return await nexus.plan(
        request.goal,
        requested_agent_ids=request.agent_ids or None,
    )


@router.get("", response_model=MissionListResponse)
def list_missions() -> MissionListResponse:
    missions = mission_store.list()
    return MissionListResponse(missions=missions, total=len(missions))


@router.get("/{mission_id}", response_model=Mission)
def get_mission(mission_id: str) -> Mission:
    mission = mission_store.get(mission_id)
    if mission is None:
        raise _not_found(mission_id)
    return mission


@router.get("/{mission_id}/messages", response_model=MissionMessagesResponse)
def get_mission_messages(mission_id: str) -> MissionMessagesResponse:
    try:
        messages = mission_store.messages(mission_id)
    except MissionNotFoundError as error:
        raise _not_found(mission_id) from error
    return MissionMessagesResponse(
        mission_id=mission_id,
        messages=messages,
        total=len(messages),
    )


@router.post(
    "/{mission_id}/execute",
    response_model=Mission,
    status_code=status.HTTP_202_ACCEPTED,
)
async def execute_mission(mission_id: str) -> Mission:
    try:
        return nexus.execute(mission_id)
    except MissionNotFoundError as error:
        raise _not_found(mission_id) from error
    except MissionStateConflict as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "mission_not_executable", "message": str(error)},
        ) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "execution_unavailable", "message": str(error)},
        ) from error


@router.post("/{mission_id}/cancel", response_model=Mission)
async def cancel_mission(mission_id: str) -> Mission:
    try:
        return nexus.cancel(mission_id)
    except MissionNotFoundError as error:
        raise _not_found(mission_id) from error
    except MissionStateConflict as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "mission_not_cancellable", "message": str(error)},
        ) from error


def _not_found(mission_id: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "mission_not_found", "message": f"Mission '{mission_id}' was not found."},
    )
