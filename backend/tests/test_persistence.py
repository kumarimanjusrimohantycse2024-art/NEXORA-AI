from datetime import UTC, datetime

from app.db.base import Base
from app.db.session import Database
from app.schemas.mission import Mission
from app.schemas.orchestrator import IntentAnalysis
from app.schemas.mission import PlannedSubtask
from app.services.mission_state import MissionStateStore


def test_missions_and_conversation_history_survive_database_reopen(tmp_path) -> None:
    database_path = tmp_path / "nexora-test.sqlite3"
    database_url = f"sqlite:///{database_path.as_posix()}"
    first_database = Database(database_url)
    Base.metadata.create_all(first_database.engine)
    first_store = MissionStateStore(first_database)
    conversation = first_store.create_conversation("Persistence test")
    now = datetime.now(UTC)
    mission = Mission(
        id="persisted-mission",
        goal="Explain a concept for learning.",
        conversation_id=conversation.id,
        status="pending",
        created_at=now,
        updated_at=now,
        intent=IntentAnalysis(
            category="learning",
            detected_categories=["learning"],
            extracted_requirements=["Learn a concept"],
            complexity="low",
            required_capabilities=["learning"],
        ),
        requirements=["Learn a concept"],
        selected_agents=["sage"],
        subtasks=[],
    )
    first_store.create(mission)
    first_store.add_conversation_message(
        conversation.id,
        role="user",
        content="Explain a concept for learning.",
        mission_id=mission.id,
    )
    first_database.dispose()

    reopened_database = Database(database_url)
    second_store = MissionStateStore(reopened_database)
    restored_mission = second_store.get(mission.id)
    restored_messages = second_store.conversation_messages(conversation.id)

    assert restored_mission is not None
    assert restored_mission.goal == mission.goal
    assert restored_mission.selected_agents == ["sage"]
    assert len(restored_messages) == 1
    assert restored_messages[0].content == "Explain a concept for learning."
    reopened_database.dispose()


def test_restart_marks_interrupted_execution_and_chat_as_failed(tmp_path) -> None:
    database_path = tmp_path / "nexora-recovery.sqlite3"
    database_url = f"sqlite:///{database_path.as_posix()}"
    first_database = Database(database_url)
    Base.metadata.create_all(first_database.engine)
    store = MissionStateStore(first_database)
    conversation = store.create_conversation("Interrupted")
    now = datetime.now(UTC)
    mission = Mission(
        id="interrupted-mission",
        goal="Explain a concept for learning.",
        conversation_id=conversation.id,
        status="executing",
        created_at=now,
        updated_at=now,
        intent=IntentAnalysis(
            category="learning",
            detected_categories=["learning"],
            extracted_requirements=["Learn a concept"],
            complexity="low",
            required_capabilities=["learning"],
        ),
        requirements=["Learn a concept"],
        selected_agents=["sage"],
        subtasks=[
            PlannedSubtask(
                id="task-1-sage",
                title="Sage: learning support",
                description="Teach the requested concept.",
                agent_id="sage",
                status="running",
            )
        ],
    )
    store.create(mission)
    store.add_conversation_message(
        conversation.id,
        role="assistant",
        mission_id=mission.id,
        content="",
        status="pending",
    )
    first_database.dispose()

    reopened_database = Database(database_url)
    recovered_store = MissionStateStore(reopened_database)
    assert recovered_store.recover_interrupted_missions() == 1
    recovered_mission = recovered_store.get(mission.id)
    recovered_messages = recovered_store.conversation_messages(conversation.id)

    assert recovered_mission is not None
    assert recovered_mission.status == "failed"
    assert recovered_mission.subtasks[0].status == "failed"
    assert recovered_messages[0].status == "failed"
    assert recovered_messages[0].error_code == "backend_restarted"
    reopened_database.dispose()
