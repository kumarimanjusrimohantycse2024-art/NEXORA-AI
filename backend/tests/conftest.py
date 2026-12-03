import os

os.environ["NEXORA_DATABASE_URL"] = "sqlite+pysqlite:///:memory:"

import pytest

import app.db.models as _models
from app.db.session import database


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
