import logging
import re

from alembic import command
from alembic.config import Config

from app.core.config import PROJECT_ROOT, Settings, get_settings
from app.db.urls import resolve_database_url

_LOGGER = logging.getLogger(__name__)
_BACKEND_ROOT = PROJECT_ROOT / "backend"
_MIGRATIONS_ROOT = _BACKEND_ROOT / "app" / "db" / "migrations"


class MigrationError(RuntimeError):
    pass


def upgrade_database(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    config_path = PROJECT_ROOT / "alembic.ini"
    if not config_path.is_file():
        raise MigrationError(
            f"Alembic configuration is missing: {config_path}."
        )
    if not (_MIGRATIONS_ROOT / "env.py").is_file():
        raise MigrationError(
            f"Alembic migration environment is missing: {_MIGRATIONS_ROOT}."
        )

    try:
        config = Config(str(config_path))
        config.set_main_option("script_location", str(_MIGRATIONS_ROOT))
        config.set_main_option("prepend_sys_path", str(_BACKEND_ROOT))
        config.attributes["nexora_database_url"] = resolve_database_url(
            settings.database_url
        )
        command.upgrade(config, "head")
    except Exception as error:
        exception_type = re.sub(r"[^A-Za-z0-9_.]", "", type(error).__name__)
        _LOGGER.error(
            "Alembic upgrade to head failed (exception_type=%s).",
            exception_type or "Exception",
        )
        raise MigrationError(
            "Alembic upgrade to head failed "
            f"({exception_type or 'Exception'}); startup aborted before mission recovery. "
            "Check database availability and migration configuration."
        ) from None
