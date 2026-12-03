from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_user
from app.api.routes import auth, agents, conversations, health, missions, orchestrator, usage

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)

protected_router = APIRouter(dependencies=[Depends(get_current_user)])
protected_router.include_router(agents.router)
protected_router.include_router(missions.router)
protected_router.include_router(orchestrator.router)
protected_router.include_router(conversations.router)
protected_router.include_router(usage.router)
api_router.include_router(protected_router)
