from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.db.migration_runner import upgrade_database
from app.services.runtime import mission_store

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    upgrade_database()
    mission_store.recover_interrupted_missions()
    yield


app = FastAPI(title=settings.app_name, version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
app.include_router(api_router, prefix=settings.api_prefix)
