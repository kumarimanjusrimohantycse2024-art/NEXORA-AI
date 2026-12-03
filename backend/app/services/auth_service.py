from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError
from sqlalchemy import case, delete, select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings, get_settings
from app.db.models import AuthRateLimitRecord, AuthSessionRecord, UserRecord
from app.db.session import Database, database


@dataclass(frozen=True)
class AuthIdentity:
    id: str
    email: str
    created_at: datetime
    csrf_token: str


class AccountAlreadyExistsError(RuntimeError):
    pass


class InvalidCredentialsError(RuntimeError):
    pass


class AuthService:
    def __init__(
        self,
        db: Database | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._db = db or database
        self._settings = settings or get_settings()
        self._password_hash = PasswordHash.recommended()
        self._dummy_password_hash = self._password_hash.hash(
            secrets.token_urlsafe(32)
        )

    def register(
        self,
        *,
        email: str,
        password: str,
    ) -> tuple[AuthIdentity, str]:
        normalized_email = email.strip().casefold()
        now = datetime.now(UTC)
        user = UserRecord(
            id=uuid4().hex,
            email=normalized_email,
            password_hash=self._password_hash.hash(password),
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        try:
            with self._db.session_factory.begin() as session:
                session.add(user)
                session.flush()
        except IntegrityError as error:
            original = error.orig
            postgres_constraint = getattr(
                getattr(original, "diag", None),
                "constraint_name",
                None,
            )
            duplicate_email = (
                self._db.engine.dialect.name == "sqlite"
                and "UNIQUE constraint failed: users.email" in str(original)
            ) or postgres_constraint == "ix_users_email"
            if duplicate_email:
                raise AccountAlreadyExistsError from None
            raise
        return self._create_session(user)

    def login(
        self,
        *,
        email: str,
        password: str,
    ) -> tuple[AuthIdentity, str]:
        normalized_email = email.strip().casefold()
        with self._db.session_factory() as session:
            user = session.scalar(
                select(UserRecord).where(UserRecord.email == normalized_email)
            )
            stored_hash = (
                user.password_hash if user is not None else self._dummy_password_hash
            )
            try:
                password_matches = self._password_hash.verify(password, stored_hash)
            except (HashVerificationError, UnknownHashError):
                password_matches = False
            if user is None or not user.is_active or not password_matches:
                raise InvalidCredentialsError from None
            identity_fields = (user.id, user.email, user.created_at)
        return self._create_session_fields(*identity_fields)

    def authenticate(self, raw_token: str | None) -> AuthIdentity | None:
        if not raw_token or len(raw_token) > 256:
            return None
        token_hash = _digest(raw_token)
        now = datetime.now(UTC)
        with self._db.session_factory() as session:
            result = session.execute(
                select(AuthSessionRecord, UserRecord)
                .join(UserRecord, UserRecord.id == AuthSessionRecord.user_id)
                .where(
                    AuthSessionRecord.token_hash == token_hash,
                    AuthSessionRecord.revoked_at.is_(None),
                    UserRecord.is_active.is_(True),
                )
            ).first()
            if result is None:
                return None
            auth_session, user = result
            expiry = auth_session.expires_at
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=UTC)
            if expiry <= now:
                return None
            return AuthIdentity(
                id=user.id,
                email=user.email,
                created_at=_aware(user.created_at),
                csrf_token=_csrf_token(raw_token),
            )

    def logout(self, raw_token: str | None) -> None:
        if not raw_token or len(raw_token) > 256:
            return
        with self._db.session_factory.begin() as session:
            session.execute(
                AuthSessionRecord.__table__.update()
                .where(
                    AuthSessionRecord.token_hash == _digest(raw_token),
                    AuthSessionRecord.revoked_at.is_(None),
                )
                .values(revoked_at=datetime.now(UTC))
            )

    def allow_request(
        self,
        *,
        scope: str,
        identity: str,
        limit: int,
        window_seconds: int,
    ) -> bool:
        now = int(time.time())
        window_start = now // window_seconds * window_seconds
        bucket_hash = _digest(f"{scope}:{identity}")
        table = AuthRateLimitRecord
        values = {
            "bucket_hash": bucket_hash,
            "window_start": window_start,
            "request_count": 1,
        }
        dialect = self._db.engine.dialect.name
        if dialect == "sqlite":
            statement = sqlite_insert(table).values(**values)
        elif dialect == "postgresql":
            statement = postgres_insert(table).values(**values)
        else:
            raise RuntimeError("The configured database does not support atomic rate limits.")
        statement = statement.on_conflict_do_update(
            index_elements=[table.bucket_hash],
            set_={
                "window_start": window_start,
                "request_count": case(
                    (
                        table.window_start == window_start,
                        table.request_count + 1,
                    ),
                    else_=1,
                ),
            },
        )
        with self._db.session_factory.begin() as session:
            session.execute(
                delete(table).where(
                    table.window_start < window_start - 30 * 24 * 60 * 60
                )
            )
            session.execute(statement)
            request_count = session.scalar(
                select(table.request_count).where(table.bucket_hash == bucket_hash)
            )
        return int(request_count or 0) <= limit

    def _create_session(
        self,
        user: UserRecord,
    ) -> tuple[AuthIdentity, str]:
        return self._create_session_fields(user.id, user.email, user.created_at)

    def _create_session_fields(
        self,
        user_id: str,
        email: str,
        created_at: datetime,
    ) -> tuple[AuthIdentity, str]:
        raw_token = secrets.token_urlsafe(48)
        now = datetime.now(UTC)
        with self._db.session_factory.begin() as session:
            session.execute(
                delete(AuthSessionRecord).where(
                    AuthSessionRecord.expires_at < now - timedelta(days=30)
                )
            )
            session.add(
                AuthSessionRecord(
                    id=uuid4().hex,
                    user_id=user_id,
                    token_hash=_digest(raw_token),
                    created_at=now,
                    expires_at=now
                    + timedelta(seconds=self._settings.auth_session_ttl_seconds),
                )
            )
        return (
            AuthIdentity(
                id=user_id,
                email=email,
                created_at=_aware(created_at),
                csrf_token=_csrf_token(raw_token),
            ),
            raw_token,
        )


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _csrf_token(raw_session_token: str) -> str:
    return hmac.new(
        raw_session_token.encode("utf-8"),
        b"nexora-csrf-v1",
        hashlib.sha256,
    ).hexdigest()


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value
