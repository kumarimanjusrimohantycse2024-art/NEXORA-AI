from fastapi import APIRouter

from app.api.routes import agents, conversations, health, missions, orchestrator, usage

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(agents.router)
api_router.include_router(missions.router)
api_router.include_router(orchestrator.router)
api_router.include_router(conversations.router)
api_router.include_router(usage.router)
