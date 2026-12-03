from contextlib import asynccontextmanager
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_request_logging
from app.core.middleware import RequestProtectionMiddleware
from app.db.migration_runner import upgrade_database
from app.services.runtime import mission_store

settings = get_settings()
request_logger = configure_request_logging(settings.environment == "production")


@asynccontextmanager
async def lifespan(_: FastAPI):
    upgrade_database()
    mission_store.recover_interrupted_missions()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    lifespan=lifespan,
    docs_url=None if settings.environment == "production" else "/docs",
    redoc_url=None if settings.environment == "production" else "/redoc",
    openapi_url=None if settings.environment == "production" else "/openapi.json",
)


@app.exception_handler(RequestValidationError)
async def redact_validation_inputs(
    _request: Request,
    error: RequestValidationError,
) -> JSONResponse:
    safe_errors = [
        {key: value for key, value in item.items() if key != "input"}
        for item in error.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(safe_errors)},
    )


@app.middleware("http")
async def log_api_requests(request, call_next):
    if settings.environment != "production" or not request.url.path.startswith(
        settings.api_prefix
    ):
        return await call_next(request)
    started_at = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        request_logger.info(
            "api_request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "duration_ms": round((time.perf_counter() - started_at) * 1000, 2),
            },
        )


@app.middleware("http")
async def protect_api_writes(request, call_next):
    if request.url.path.startswith(settings.api_prefix):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin")
            if origin not in settings.cors_origins:
                return JSONResponse(
                    status_code=403,
                    content={
                        "detail": {
                            "code": "untrusted_origin",
                            "message": "Request origin is not allowed.",
                        }
                    },
                )
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                body_size = int(content_length)
            except ValueError:
                return JSONResponse(status_code=400, content={"detail": "Invalid request."})
            if body_size > settings.max_request_body_bytes:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Request body is too large."},
                )
    return await call_next(request)


app.add_middleware(
    RequestProtectionMiddleware,
    api_prefix=settings.api_prefix,
    max_body_bytes=settings.max_request_body_bytes,
    production=settings.environment == "production",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)
app.include_router(api_router, prefix=settings.api_prefix)
