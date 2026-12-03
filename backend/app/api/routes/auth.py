from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.api.dependencies import auth_user_response, get_current_user
from app.core.config import get_settings
from app.schemas.auth import (
    AuthSessionResponse,
    LoginRequest,
    RegisterRequest,
)
from app.services.auth_service import (
    AccountAlreadyExistsError,
    AuthIdentity,
    InvalidCredentialsError,
)
from app.services.runtime import auth_service

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    request: Request,
    payload: RegisterRequest,
    response: Response,
) -> AuthSessionResponse:
    client_ip = request.client.host if request.client else "unknown"
    if not auth_service.allow_request(
        scope="register-ip",
        identity=client_ip,
        limit=get_settings().max_registration_per_ip_per_hour,
        window_seconds=3600,
    ):
        raise _rate_limited(3600)
    try:
        identity, raw_token = auth_service.register(
            email=payload.email,
            password=payload.password.get_secret_value(),
        )
    except AccountAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "registration_unavailable",
                "message": "Registration could not be completed. Try signing in instead.",
            },
        ) from None
    _set_session_cookie(response, raw_token)
    return _session_response(identity)


@router.post("/login", response_model=AuthSessionResponse)
def login(
    request: Request,
    payload: LoginRequest,
    response: Response,
) -> AuthSessionResponse:
    client_ip = request.client.host if request.client else "unknown"
    limit_identity = f"{client_ip}:{payload.email}"
    if not auth_service.allow_request(
        scope="login-ip-email",
        identity=limit_identity,
        limit=get_settings().max_login_attempts_per_email_ip_per_15min,
        window_seconds=900,
    ):
        raise _rate_limited(900)
    try:
        identity, raw_token = auth_service.login(
            email=payload.email,
            password=payload.password.get_secret_value(),
        )
    except InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "invalid_credentials",
                "message": "Email or password is incorrect.",
            },
            headers={"WWW-Authenticate": "Cookie"},
        ) from None
    _set_session_cookie(response, raw_token)
    return _session_response(identity)


@router.get("/me", response_model=AuthSessionResponse)
def get_me(
    identity: AuthIdentity = Depends(get_current_user),
) -> AuthSessionResponse:
    return _session_response(identity)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    _: AuthIdentity = Depends(get_current_user),
) -> Response:
    auth_service.logout(request.cookies.get(get_settings().auth_cookie_name))
    response.delete_cookie(
        key=get_settings().auth_cookie_name,
        path="/api",
        secure=get_settings().auth_cookie_secure,
        httponly=True,
        samesite=get_settings().auth_cookie_samesite,
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


def _set_session_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=raw_token,
        max_age=settings.auth_session_ttl_seconds,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        path="/api",
    )


def _session_response(identity: AuthIdentity) -> AuthSessionResponse:
    return AuthSessionResponse(
        user=auth_user_response(identity),
        csrf_token=identity.csrf_token,
    )


def _rate_limited(retry_after_seconds: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail={
            "code": "auth_rate_limited",
            "message": "Too many attempts. Wait before trying again.",
        },
        headers={"Retry-After": str(retry_after_seconds)},
    )
