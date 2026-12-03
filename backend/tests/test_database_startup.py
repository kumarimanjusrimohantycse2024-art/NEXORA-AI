from datetime import UTC, datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.engine import make_url

from app import main
from app.core.config import PROJECT_ROOT, Settings
from app.db.migration_runner import MigrationError, upgrade_database
from app.db.models import ConversationMessageRecord, ConversationRecord, MissionRecord
from app.db.session import Database
from app.db.urls import resolve_database_url
from app.schemas.mission import Mission
from app.schemas.orchestrator import IntentAnalysis
from app.services.mission_state import MissionStateStore


def test_relative_sqlite_url_resolves_from_project_root_in_any_cwd(
    monkeypatch,
) -> None:
    expected_path = (PROJECT_ROOT / "nexora.db").resolve()
    for cwd in (PROJECT_ROOT, PROJECT_ROOT / "frontend"):
        monkeypatch.chdir(cwd)

        resolved = make_url(resolve_database_url("sqlite:///./nexora.db"))

        assert Path(resolved.database).resolve() == expected_path


def test_sqlite_memory_url_is_not_rewritten() -> None:
    database_url = "sqlite+pysqlite:///:memory:"

    assert resolve_database_url(database_url) == database_url


def test_settings_env_file_is_anchored_to_repository_root() -> None:
    assert Path(Settings.model_config["env_file"]) == PROJECT_ROOT / ".env"


def test_lifespan_applies_migrations_before_mission_recovery(monkeypatch) -> None:
    operations = []

    monkeypatch.setattr(
        main,
        "upgrade_database",
        lambda: operations.append("migrations"),
    )
    monkeypatch.setattr(
        main.mission_store,
        "recover_interrupted_missions",
        lambda: operations.append("recovery"),
    )

    with TestClient(main.app):
        pass

    assert operations == ["migrations", "recovery"]


def test_lifespan_aborts_before_recovery_when_migrations_fail(monkeypatch) -> None:
    recovery_called = False

    def fail_migration() -> None:
        raise MigrationError("Alembic configuration is invalid.")

    def recover() -> None:
        nonlocal recovery_called
        recovery_called = True

    monkeypatch.setattr(main, "upgrade_database", fail_migration)
    monkeypatch.setattr(main.mission_store, "recover_interrupted_missions", recover)

    try:
        with TestClient(main.app):
            pass
    except MigrationError as error:
        assert "Alembic configuration is invalid" in str(error)
    else:
        raise AssertionError("Startup should fail if migrations cannot be applied.")

    assert not recovery_called


def test_repeated_alembic_upgrade_preserves_existing_mission_records(
    tmp_path,
    monkeypatch,
) -> None:
    database_path = tmp_path / "nexora-preservation.sqlite3"
    settings = Settings(database_url=f"sqlite:///{database_path.as_posix()}")
    monkeypatch.chdir(PROJECT_ROOT / "frontend")

    upgrade_database(settings)
    database = Database(settings.database_url)
    store = MissionStateStore(database)
    conversation = store.create_conversation("Migration preservation")
    now = datetime.now(UTC)
    mission = Mission(
        id="preserved-mission",
        goal="Preserve this mission through an idempotent migration.",
        conversation_id=conversation.id,
        status="pending",
        created_at=now,
        updated_at=now,
        intent=IntentAnalysis(
            category="learning",
            detected_categories=["learning"],
            extracted_requirements=["Preserve existing data"],
            complexity="low",
            required_capabilities=["learning"],
        ),
        requirements=["Preserve existing data"],
        selected_agents=["sage"],
        subtasks=[],
    )
    store.create(mission)
    store.add_conversation_message(
        conversation.id,
        role="user",
        content="Keep this conversation message.",
        mission_id=mission.id,
    )
    database.dispose()

    upgrade_database(settings)

    reopened = Database(settings.database_url)
    reopened_store = MissionStateStore(reopened)
    restored_mission = reopened_store.get(mission.id)
    restored_messages = reopened_store.conversation_messages(conversation.id)
    assert restored_mission is not None
    assert restored_mission.goal == mission.goal
    assert restored_messages[0].content == "Keep this conversation message."
    reopened.dispose()


def test_auth_migration_preserves_legacy_rows_without_assigning_an_owner(
    tmp_path,
) -> None:
    database_path = tmp_path / "legacy-auth.sqlite3"
    settings = Settings(database_url=f"sqlite:///{database_path.as_posix()}")
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.attributes["nexora_database_url"] = resolve_database_url(
        settings.database_url
    )
    command.upgrade(config, "f36fcbf7997d")

    legacy_database = Database(settings.database_url)
    created_at = datetime.now(UTC).isoformat()
    with legacy_database.engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO conversations "
                "(id, title, status, workspace_id, created_at, updated_at) "
                "VALUES (:id, :title, :status, :workspace_id, :created_at, :updated_at)"
            ),
            {
                "id": "legacy-conversation",
                "title": "Keep this legacy conversation",
                "status": "active",
                "workspace_id": None,
                "created_at": created_at,
                "updated_at": created_at,
            },
        )
        connection.execute(
            text(
                "INSERT INTO missions "
                "(id, conversation_id, goal, status, intent_json, requirements_json, "
                "selected_agents_json, dependencies_json, progress, execution_mode, "
                "planning_mode, result_json, errors_json, workspace_id, created_at, updated_at) "
                "VALUES (:id, :conversation_id, :goal, :status, :intent_json, "
                ":requirements_json, :selected_agents_json, :dependencies_json, :progress, "
                ":execution_mode, :planning_mode, :result_json, :errors_json, :workspace_id, "
                ":created_at, :updated_at)"
            ),
            {
                "id": "legacy-mission",
                "conversation_id": "legacy-conversation",
                "goal": "Preserve the old mission",
                "status": "completed",
                "intent_json": "{}",
                "requirements_json": "[]",
                "selected_agents_json": "[]",
                "dependencies_json": "[]",
                "progress": 100.0,
                "execution_mode": "provider",
                "planning_mode": "provider",
                "result_json": "{}",
                "errors_json": "[]",
                "workspace_id": None,
                "created_at": created_at,
                "updated_at": created_at,
            },
        )
        connection.execute(
            text(
                "INSERT INTO conversation_messages "
                "(id, conversation_id, mission_id, role, agent_id, content, status, "
                "error_code, created_at, updated_at) "
                "VALUES (:id, :conversation_id, :mission_id, :role, :agent_id, :content, "
                ":status, :error_code, :created_at, :updated_at)"
            ),
            {
                "id": "legacy-message",
                "conversation_id": "legacy-conversation",
                "mission_id": "legacy-mission",
                "role": "user",
                "agent_id": None,
                "content": "Preserve this private history.",
                "status": "completed",
                "error_code": None,
                "created_at": created_at,
                "updated_at": created_at,
            },
        )
    legacy_database.dispose()

    upgrade_database(settings)

    migrated_database = Database(settings.database_url)
    with migrated_database.session_factory() as session:
        conversation = session.get(ConversationRecord, "legacy-conversation")
        mission = session.get(MissionRecord, "legacy-mission")
        message = session.get(ConversationMessageRecord, "legacy-message")
        assert conversation is not None
        assert conversation.user_id is None
        assert mission is not None
        assert mission.user_id is None
        assert message is not None
        assert message.content == "Preserve this private history."
        assert session.scalar(select(MissionRecord.id)) == "legacy-mission"
    migrated_database.dispose()
