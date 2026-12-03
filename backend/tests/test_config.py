import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_requires_secure_cookies_postgres_and_https_origins() -> None:
    with pytest.raises(ValidationError, match="persistent PostgreSQL"):
        Settings(
            environment="production",
            database_url="sqlite:///./local.db",
            auth_cookie_secure=True,
            cors_origins=["https://nexora.example"],
        )

    with pytest.raises(ValidationError, match="HTTPS"):
        Settings(
            environment="production",
            database_url="postgresql+psycopg://localhost/nexora",
            auth_cookie_secure=True,
            cors_origins=["http://nexora.example"],
        )

    settings = Settings(
        environment="production",
        database_url="postgresql+psycopg://localhost/nexora",
        auth_cookie_secure=True,
        cors_origins=["https://nexora.example"],
    )
    assert settings.environment == "production"


def test_same_site_none_requires_secure_cookie() -> None:
    with pytest.raises(ValidationError, match="SameSite=None"):
        Settings(auth_cookie_samesite="none", auth_cookie_secure=False)
