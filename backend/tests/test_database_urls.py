from app.db.urls import resolve_database_url


def test_postgresql_url_uses_installed_psycopg_driver() -> None:
    assert (
        resolve_database_url("postgresql://db.example/nexora")
        == "postgresql+psycopg://db.example/nexora"
    )
