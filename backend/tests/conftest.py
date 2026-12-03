import os
import tempfile
from pathlib import Path
from uuid import uuid4

TEST_DATABASE_PATH = Path(tempfile.gettempdir()) / f"nexora-tests-{uuid4().hex}.db"
os.environ["NEXORA_DATABASE_URL"] = f"sqlite:///{TEST_DATABASE_PATH.as_posix()}"

import pytest

import app.db.models as _models
from app.db.migration_runner import upgrade_database
from app.db.session import database


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_database():
    upgrade_database()
    yield
    database.engine.dispose()
    if TEST_DATABASE_PATH.exists():
        TEST_DATABASE_PATH.unlink()


@pytest.fixture(autouse=True)
def reset_test_database(monkeypatch):
    from app.services import runtime

    _models.Base.metadata.drop_all(database.engine)
    _models.Base.metadata.create_all(database.engine)
    monkeypatch.setattr(runtime.settings, "model_provider", None)
    monkeypatch.setattr(runtime.settings, "model_base_url", None)
    monkeypatch.setattr(runtime.settings, "model_name", None)
    monkeypatch.setattr(runtime.settings, "model_api_key", None)
    monkeypatch.setattr(runtime.settings, "gemini_api_key", None)
    monkeypatch.setattr(runtime.settings, "gemini_model", None)
    monkeypatch.setattr(runtime.settings, "agent_models", {})
    runtime.provider_registry._providers.clear()
    yield
    _models.Base.metadata.drop_all(database.engine)
