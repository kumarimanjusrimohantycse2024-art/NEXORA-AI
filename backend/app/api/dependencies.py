import hmac

from fastapi import HTTPException, Request, status

from app.core.config import get_settings
from app.schemas.auth import AuthenticatedUser
from app.services.auth_service import AuthIdentity
from app.services.runtime import auth_service


def get_current_user(request: Request) -> AuthIdentity:
    settings = get_settings()
    raw_token = request.cookies.get(settings.auth_cookie_name)
    identity = auth_service.authenticate(raw_token)
    if identity is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "authentication_required", "message": "Sign in to continue."},
            headers={"WWW-Authenticate": "Cookie"},
        )

    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        provided_csrf = request.headers.get("X-CSRF-Token", "")
        if not hmac.compare_digest(provided_csrf, identity.csrf_token):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "csrf_token_invalid",
                    "message": "Refresh the page and retry this request.",
                },
            )
    return identity


def auth_user_response(identity: AuthIdentity) -> AuthenticatedUser:
    return AuthenticatedUser(
        id=identity.id,
        email=identity.email,
        created_at=identity.created_at,
    )
