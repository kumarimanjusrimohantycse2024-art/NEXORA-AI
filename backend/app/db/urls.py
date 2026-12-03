from pathlib import Path

from sqlalchemy.engine import make_url

from app.core.config import PROJECT_ROOT


def resolve_database_url(database_url: str) -> str:
    url = make_url(database_url)
    if url.drivername == "postgresql":
        return url.set(drivername="postgresql+psycopg").render_as_string(
            hide_password=False
        )
    if url.get_backend_name() != "sqlite" or not url.database:
        return database_url

    database = url.database
    is_file_uri = database.startswith("file:")
    database_path = database[5:] if is_file_uri else database
    if (
        not database_path
        or database_path == ":memory:"
        or url.query.get("mode") == "memory"
    ):
        return database_url

    path = Path(database_path).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path = path.resolve()
    resolved_database = f"file:{path.as_posix()}" if is_file_uri else path.as_posix()
    return url.set(database=resolved_database).render_as_string(hide_password=False)
