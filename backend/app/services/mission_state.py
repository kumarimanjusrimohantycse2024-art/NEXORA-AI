from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from threading import RLock
from typing import Awaitable, Callable
from uuid import uuid4

from app.schemas.mission import AgentMessage, MessageType, Mission, TaskStatus

MissionRunner = Callable[[str], Awaitable[None]]


class MissionNotFoundError(LookupError):
    pass


class MissionStateConflict(RuntimeError):
    pass


class MissionStateStore:
    """Thread-safe, process-local mission state for the foundation milestone."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._missions: dict[str, Mission] = {}
        self._messages: dict[str, list[AgentMessage]] = {}
        self._execution_tasks: dict[str, asyncio.Task[None]] = {}

    def create(self, mission: Mission) -> Mission:
        with self._lock:
            self._missions[mission.id] = mission.model_copy(deep=True)
            self._messages[mission.id] = []
            return self._copy(mission)

    def get(self, mission_id: str) -> Mission | None:
        with self._lock:
            mission = self._missions.get(mission_id)
            return self._copy(mission) if mission else None

    def list(self) -> list[Mission]:
        with self._lock:
            missions = sorted(
                self._missions.values(),
                key=lambda mission: mission.created_at,
                reverse=True,
            )
            return [self._copy(mission) for mission in missions]

    def messages(self, mission_id: str) -> list[AgentMessage]:
        with self._lock:
            if mission_id not in self._missions:
                raise MissionNotFoundError(mission_id)
            return [message.model_copy(deep=True) for message in self._messages[mission_id]]

    def add_message(
        self,
        mission_id: str,
        *,
        sender_agent: str,
        recipient_agent: str,
        message_type: MessageType,
        content: str,
    ) -> AgentMessage:
        with self._lock:
            if mission_id not in self._missions:
                raise MissionNotFoundError(mission_id)
            message = AgentMessage(
                id=uuid4().hex,
                mission_id=mission_id,
                sender_agent=sender_agent,
                recipient_agent=recipient_agent,
                message_type=message_type,
                content=content[:4000],
                timestamp=datetime.now(UTC),
            )
            self._messages[mission_id].append(message)
            return message.model_copy(deep=True)

    def start_execution(self, mission_id: str, runner: MissionRunner) -> Mission:
        with self._lock:
            mission = self._require(mission_id)
            if mission.status != "pending":
                raise MissionStateConflict(
                    f"Mission cannot execute from status '{mission.status}'."
                )
            mission.status = "executing"
            mission.updated_at = datetime.now(UTC)
            task = asyncio.create_task(runner(mission_id), name=f"mission-{mission_id}")
            self._execution_tasks[mission_id] = task
            return self._copy(mission)

    def cancel(self, mission_id: str) -> Mission:
        with self._lock:
            mission = self._require(mission_id)
            if mission.status not in {"pending", "planning", "executing"}:
                raise MissionStateConflict(
                    f"Mission cannot be cancelled from status '{mission.status}'."
                )
            mission.status = "cancelled"
            mission.updated_at = datetime.now(UTC)
            for subtask in mission.subtasks:
                if subtask.status in {"pending", "running"}:
                    subtask.status = "cancelled"
            task = self._execution_tasks.get(mission_id)
            if task and not task.done():
                task.cancel()
            return self._copy(mission)

    def update_subtask(
        self,
        mission_id: str,
        task_id: str,
        *,
        status: TaskStatus,
        result=None,
        error: str | None = None,
    ) -> Mission | None:
        with self._lock:
            mission = self._missions.get(mission_id)
            if mission is None or mission.status != "executing":
                return self._copy(mission) if mission else None
            subtask = next((item for item in mission.subtasks if item.id == task_id), None)
            if subtask is None:
                return None
            subtask.status = status
            subtask.result = result
            subtask.error = error
            mission.updated_at = datetime.now(UTC)
            completed = sum(
                item.status in {"completed", "failed", "cancelled"}
                for item in mission.subtasks
            )
            mission.progress = round(completed / len(mission.subtasks) * 100, 1) if mission.subtasks else 100
            return self._copy(mission)

    def complete(self, mission_id: str, result) -> Mission | None:
        with self._lock:
            mission = self._missions.get(mission_id)
            if mission is None or mission.status != "executing":
                return self._copy(mission) if mission else None
            mission.result = result
            mission.execution_mode = result.execution_mode
            mission.progress = 100
            mission.status = "completed"
            mission.updated_at = datetime.now(UTC)
            return self._copy(mission)

    def fail(self, mission_id: str, error: str) -> Mission | None:
        with self._lock:
            mission = self._missions.get(mission_id)
            if mission is None or mission.status != "executing":
                return self._copy(mission) if mission else None
            mission.status = "failed"
            mission.updated_at = datetime.now(UTC)
            if error not in mission.errors:
                mission.errors.append(error[:1000])
            for subtask in mission.subtasks:
                if subtask.status in {"pending", "running"}:
                    subtask.status = "failed"
                    subtask.error = error[:1000]
            completed = sum(
                item.status in {"completed", "failed", "cancelled"}
                for item in mission.subtasks
            )
            mission.progress = round(completed / len(mission.subtasks) * 100, 1) if mission.subtasks else 100
            return self._copy(mission)

    @staticmethod
    def _copy(mission: Mission) -> Mission:
        return mission.model_copy(deep=True)

    def _require(self, mission_id: str) -> Mission:
        mission = self._missions.get(mission_id)
        if mission is None:
            raise MissionNotFoundError(mission_id)
        return mission
