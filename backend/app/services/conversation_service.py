from __future__ import annotations

import asyncio

from app.schemas.conversation import (
    Conversation,
    ConversationMessage,
    ConversationTurnResponse,
)
from app.services.execution.execution_engine import ExecutionEngine
from app.services.mission_state import (
    ConversationNotFoundError,
    MissionStateStore,
)
from app.services.orchestrator.orchestrator import MissionOrchestrator


class ConversationService:
    def __init__(
        self,
        store: MissionStateStore,
        nexus: MissionOrchestrator,
        execution_engine: ExecutionEngine,
    ) -> None:
        self._store = store
        self._nexus = nexus
        self._execution_engine = execution_engine

    def create(
        self,
        title: str | None = None,
        *,
        user_id: str | None = None,
    ) -> Conversation:
        return self._store.create_conversation(title, user_id=user_id)

    def list(self, *, user_id: str | None = None) -> list[Conversation]:
        return self._store.list_conversations(user_id=user_id)

    def get(
        self,
        conversation_id: str,
        *,
        user_id: str | None = None,
    ) -> Conversation | None:
        return self._store.get_conversation(conversation_id, user_id=user_id)

    def messages(
        self,
        conversation_id: str,
        *,
        user_id: str | None = None,
    ) -> list[ConversationMessage]:
        return self._store.conversation_messages(
            conversation_id,
            user_id=user_id,
        )

    async def send(
        self,
        conversation_id: str,
        *,
        content: str,
        requested_agent_id: str | None,
        user_id: str | None = None,
    ) -> ConversationTurnResponse:
        if self._store.get_conversation(
            conversation_id,
            user_id=user_id,
        ) is None:
            raise ConversationNotFoundError(conversation_id)
        user_message = self._store.add_conversation_message(
            conversation_id,
            role="user",
            content=content,
            user_id=user_id,
        )
        mission = await self._nexus.plan(
            content,
            conversation_id=conversation_id,
            user_id=user_id,
            requested_agent_id=requested_agent_id,
        )
        if mission.status == "failed":
            error = mission.errors[-1] if mission.errors else "mission_planning_failed"
            self._store.add_conversation_message(
                conversation_id,
                role="assistant",
                agent_id="nexus",
                mission_id=mission.id,
                content=f"Mission planning failed: {error}",
                status="failed",
                error_code=error.split(":", maxsplit=1)[0],
                user_id=user_id,
            )
            return ConversationTurnResponse(
                conversation_id=conversation_id,
                user_message=user_message,
                mission_id=mission.id,
                status="accepted",
            )

        assistant_message = self._store.add_conversation_message(
            conversation_id,
            role="assistant",
            agent_id="nexus",
            mission_id=mission.id,
            content="",
            status="pending",
            user_id=user_id,
        )
        try:
            self._store.start_execution(
                mission.id,
                lambda mission_id: self._run_turn(
                    mission_id,
                    assistant_message.id,
                ),
            )
        except Exception as error:
            self._store.update_conversation_message(
                assistant_message.id,
                content="Mission execution could not be started.",
                status="failed",
                error_code=(
                    str(error)[:80]
                    if isinstance(error, RuntimeError)
                    else "mission_execution_start_failed"
                ),
            )
            raise

        return ConversationTurnResponse(
            conversation_id=conversation_id,
            user_message=user_message,
            mission_id=mission.id,
            status="accepted",
        )

    async def _run_turn(self, mission_id: str, assistant_message_id: str) -> None:
        try:
            await self._execution_engine.run(mission_id)
        except asyncio.CancelledError:
            self._store.update_conversation_message(
                assistant_message_id,
                content="Mission cancelled; no response was generated.",
                status="failed",
                error_code="mission_cancelled",
            )
            raise
        except Exception:
            self._store.update_conversation_message(
                assistant_message_id,
                content="Mission execution failed before a final response was generated.",
                status="failed",
                error_code="mission_execution_failed",
            )
            return

        mission = self._store.get(mission_id)
        if mission is None:
            self._store.update_conversation_message(
                assistant_message_id,
                content="Mission state could not be retrieved after execution.",
                status="failed",
                error_code="mission_not_found",
            )
            return
        if mission.status == "completed" and mission.result is not None:
            self._store.update_conversation_message(
                assistant_message_id,
                content=mission.result.summary,
                status="completed",
            )
            return
        if mission.status == "cancelled":
            content = "Mission cancelled; no response was generated."
            error_code = "mission_cancelled"
        else:
            detail = mission.errors[-1] if mission.errors else "mission_failed"
            content = f"Mission failed; no final response was generated. {detail}"
            error_code = detail.split(":", maxsplit=1)[0]
        self._store.update_conversation_message(
            assistant_message_id,
            content=content,
            status="failed",
            error_code=error_code,
        )
