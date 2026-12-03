from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from threading import RLock
from typing import Any, Awaitable, Callable, Literal
from uuid import uuid4

from sqlalchemy import case, func, select, update

from app.db.models import (
    AgentMessageRecord,
    ConversationMessageRecord,
    ConversationRecord,
    ExecutionEventRecord,
    MissionRecord,
    MissionTaskRecord,
    ModelUsageRecord,
    UserRecord,
)
from app.db.session import Database, database
from app.schemas.conversation import (
    Conversation,
    ConversationMessage,
    UsageSummary,
)
from app.schemas.mission import (
    AgentMessage,
    AgentTaskResult,
    MessageType,
    Mission,
    MissionDependency,
    PlannedSubtask,
    TaskStatus,
)

MissionRunner = Callable[[str], Awaitable[None]]


class MissionNotFoundError(LookupError):
    pass


class MissionStateConflict(RuntimeError):
    pass


class ModelBudgetExceeded(RuntimeError):
    pass


class ConversationNotFoundError(LookupError):
    pass


class MissionStateStore:
    """Durable mission and conversation state, with process-local task handles."""

    def __init__(self, db: Database | None = None) -> None:
        self._db = db or database
        self._lock = RLock()
        self._execution_tasks: dict[str, asyncio.Task[None]] = {}

    def create(self, mission: Mission, *, user_id: str | None = None) -> Mission:
        with self._db.session_factory.begin() as session:
            row = MissionRecord(
                id=mission.id,
                user_id=user_id,
                conversation_id=mission.conversation_id,
                goal=mission.goal,
                status=mission.status,
                intent_json=mission.intent.model_dump(mode="json"),
                requirements_json=mission.requirements,
                selected_agents_json=mission.selected_agents,
                dependencies_json=[
                    dependency.model_dump(mode="json")
                    for dependency in mission.dependencies
                ],
                progress=mission.progress,
                execution_mode=mission.execution_mode,
                planning_mode=mission.planning_mode,
                result_json=(
                    mission.result.model_dump(mode="json")
                    if mission.result is not None
                    else None
                ),
                errors_json=mission.errors,
                created_at=mission.created_at,
                updated_at=mission.updated_at,
            )
            session.add(row)
            session.flush()
            for index, task in enumerate(mission.subtasks):
                session.add(self._task_record(mission.id, task, index))
            self._add_event(
                session,
                mission_id=mission.id,
                actor="nexus",
                event_type="mission_created",
                metadata={"status": mission.status},
            )
        return mission.model_copy(deep=True)

    def update_plan(self, mission: Mission) -> Mission:
        with self._db.session_factory.begin() as session:
            row = session.get(MissionRecord, mission.id)
            if row is None:
                raise MissionNotFoundError(mission.id)
            if row.status != "planning":
                raise MissionStateConflict(
                    f"Mission cannot be planned from status '{row.status}'."
                )
            row.status = mission.status
            row.intent_json = mission.intent.model_dump(mode="json")
            row.requirements_json = mission.requirements
            row.selected_agents_json = mission.selected_agents
            row.dependencies_json = [
                dependency.model_dump(mode="json")
                for dependency in mission.dependencies
            ]
            row.planning_mode = mission.planning_mode
            row.updated_at = datetime.now(UTC)
            row.tasks.clear()
            for index, task in enumerate(mission.subtasks):
                row.tasks.append(self._task_record(mission.id, task, index))
            self._add_event(
                session,
                mission_id=mission.id,
                actor="nexus",
                event_type="mission_plan_created",
                metadata={
                    "planning_mode": mission.planning_mode,
                    "selected_agents": mission.selected_agents,
                    "subtask_count": len(mission.subtasks),
                },
            )
        return mission.model_copy(deep=True)

    def get(self, mission_id: str, *, user_id: str | None = None) -> Mission | None:
        with self._db.session_factory() as session:
            statement = select(MissionRecord).where(MissionRecord.id == mission_id)
            if user_id is not None:
                statement = statement.where(MissionRecord.user_id == user_id)
            row = session.scalar(statement)
            return self._to_mission(row) if row is not None else None

    def list(self, *, user_id: str | None = None) -> list[Mission]:
        with self._db.session_factory() as session:
            statement = select(MissionRecord)
            if user_id is not None:
                statement = statement.where(MissionRecord.user_id == user_id)
            rows = session.scalars(
                statement.order_by(MissionRecord.created_at.desc())
            ).all()
            return [self._to_mission(row) for row in rows]

    def messages(
        self,
        mission_id: str,
        *,
        user_id: str | None = None,
    ) -> list[AgentMessage]:
        with self._db.session_factory() as session:
            owner_query = select(MissionRecord.id).where(
                MissionRecord.id == mission_id
            )
            if user_id is not None:
                owner_query = owner_query.where(MissionRecord.user_id == user_id)
            if session.scalar(owner_query) is None:
                raise MissionNotFoundError(mission_id)
            rows = session.scalars(
                select(AgentMessageRecord)
                .where(AgentMessageRecord.mission_id == mission_id)
                .order_by(AgentMessageRecord.timestamp)
            ).all()
            return [self._to_agent_message(row) for row in rows]

    def add_message(
        self,
        mission_id: str,
        *,
        sender_agent: str,
        recipient_agent: str,
        message_type: MessageType,
        content: str,
    ) -> AgentMessage:
        message = AgentMessage(
            id=uuid4().hex,
            mission_id=mission_id,
            sender_agent=sender_agent,
            recipient_agent=recipient_agent,
            message_type=message_type,
            content=content[:4000],
            timestamp=datetime.now(UTC),
        )
        with self._db.session_factory.begin() as session:
            if session.get(MissionRecord, mission_id) is None:
                raise MissionNotFoundError(mission_id)
            session.add(
                AgentMessageRecord(
                    id=message.id,
                    mission_id=mission_id,
                    sender_agent=sender_agent,
                    recipient_agent=recipient_agent,
                    message_type=message_type,
                    content=message.content,
                    timestamp=message.timestamp,
                )
            )
            self._add_event(
                session,
                mission_id=mission_id,
                actor=sender_agent,
                event_type=f"agent_message_{message_type}",
                metadata={"recipient_agent": recipient_agent},
            )
        return message

    def add_event(
        self,
        *,
        mission_id: str | None,
        conversation_id: str | None = None,
        task_key: str | None = None,
        actor: str,
        event_type: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        with self._db.session_factory.begin() as session:
            self._add_event(
                session,
                mission_id=mission_id,
                conversation_id=conversation_id,
                task_key=task_key,
                actor=actor,
                event_type=event_type,
                metadata=metadata or {},
            )

    def start_execution(
        self,
        mission_id: str,
        runner: MissionRunner,
        *,
        user_id: str | None = None,
    ) -> Mission:
        with self._lock:
            with self._db.session_factory.begin() as session:
                statement = select(MissionRecord).where(
                    MissionRecord.id == mission_id
                )
                if user_id is not None:
                    statement = statement.where(MissionRecord.user_id == user_id)
                row = session.scalar(statement)
                if row is None:
                    raise MissionNotFoundError(mission_id)
                if row.status != "pending":
                    raise MissionStateConflict(
                        f"Mission cannot execute from status '{row.status}'."
                    )
                row.status = "executing"
                row.updated_at = datetime.now(UTC)
                self._add_event(
                    session,
                    mission_id=mission_id,
                    actor="nexus",
                    event_type="mission_execution_started",
                )
            task = asyncio.create_task(runner(mission_id), name=f"mission-{mission_id}")
            self._execution_tasks[mission_id] = task
            mission = self.get(mission_id)
            if mission is None:
                raise MissionNotFoundError(mission_id)
            return mission

    def cancel(self, mission_id: str, *, user_id: str | None = None) -> Mission:
        with self._lock:
            with self._db.session_factory.begin() as session:
                statement = select(MissionRecord).where(
                    MissionRecord.id == mission_id
                )
                if user_id is not None:
                    statement = statement.where(MissionRecord.user_id == user_id)
                row = session.scalar(statement)
                if row is None:
                    raise MissionNotFoundError(mission_id)
                if row.status not in {"pending", "planning", "executing"}:
                    raise MissionStateConflict(
                        f"Mission cannot be cancelled from status '{row.status}'."
                    )
                row.status = "cancelled"
                row.updated_at = datetime.now(UTC)
                for subtask in row.tasks:
                    if subtask.status in {"pending", "running"}:
                        subtask.status = "cancelled"
                        subtask.updated_at = datetime.now(UTC)
                terminal = sum(
                    subtask.status in {"completed", "failed", "cancelled"}
                    for subtask in row.tasks
                )
                row.progress = (
                    round(terminal / len(row.tasks) * 100, 1)
                    if row.tasks
                    else 100
                )
                self._add_event(
                    session,
                    mission_id=mission_id,
                    actor="nexus",
                    event_type="mission_cancelled",
                )
            task = self._execution_tasks.get(mission_id)
            if task and not task.done():
                task.cancel()
            mission = self.get(mission_id)
            if mission is None:
                raise MissionNotFoundError(mission_id)
            return mission

    def update_subtask(
        self,
        mission_id: str,
        task_id: str,
        *,
        status: TaskStatus,
        result: AgentTaskResult | None = None,
        error: str | None = None,
    ) -> Mission | None:
        with self._db.session_factory.begin() as session:
            row = session.get(MissionRecord, mission_id)
            if row is None or row.status != "executing":
                return self._to_mission(row) if row is not None else None
            task = next((item for item in row.tasks if item.task_key == task_id), None)
            if task is None:
                return None
            now = datetime.now(UTC)
            if status == "running":
                transition = session.execute(
                    update(MissionTaskRecord)
                    .where(
                        MissionTaskRecord.mission_id == mission_id,
                        MissionTaskRecord.task_key == task_id,
                        MissionTaskRecord.status == "pending",
                    )
                    .values(status="running", updated_at=now)
                )
                if transition.rowcount != 1:
                    return None
            task.status = status
            task.result_json = (
                result.model_dump(mode="json") if result is not None else None
            )
            task.error = error[:1000] if error else None
            task.updated_at = now
            if status == "completed" and result is not None:
                row.execution_mode = result.execution_mode
            terminal = sum(
                item.status in {"completed", "failed", "cancelled"}
                for item in row.tasks
            )
            row.progress = round(terminal / len(row.tasks) * 100, 1) if row.tasks else 100
            row.updated_at = now
            self._add_event(
                session,
                mission_id=mission_id,
                task_key=task_id,
                actor=task.agent_id,
                event_type=f"task_{status}",
                metadata={"error_code": error[:100] if error else None},
            )
            session.flush()
            return self._to_mission(row)

    def complete(self, mission_id: str, result: Any) -> Mission | None:
        with self._db.session_factory.begin() as session:
            row = session.get(MissionRecord, mission_id)
            if row is None or row.status != "executing":
                return self._to_mission(row) if row is not None else None
            row.result_json = result.model_dump(mode="json")
            row.execution_mode = result.execution_mode
            row.progress = 100
            row.status = "completed"
            row.updated_at = datetime.now(UTC)
            self._add_event(
                session,
                mission_id=mission_id,
                actor="nexus",
                event_type="mission_completed",
                metadata={"execution_mode": result.execution_mode},
            )
            session.flush()
            return self._to_mission(row)

    def fail(
        self,
        mission_id: str,
        error: str,
        *,
        result: Any | None = None,
    ) -> Mission | None:
        safe_error = error[:1000]
        with self._db.session_factory.begin() as session:
            row = session.get(MissionRecord, mission_id)
            if row is None or row.status not in {"planning", "executing"}:
                return self._to_mission(row) if row is not None else None
            row.status = "failed"
            row.updated_at = datetime.now(UTC)
            if result is not None:
                row.result_json = result.model_dump(mode="json")
                row.execution_mode = result.execution_mode
            if safe_error not in row.errors_json:
                row.errors_json = [*row.errors_json, safe_error]
            for subtask in row.tasks:
                if subtask.status in {"pending", "running"}:
                    subtask.status = "failed"
                    subtask.error = safe_error
                    subtask.updated_at = datetime.now(UTC)
            terminal = sum(
                item.status in {"completed", "failed", "cancelled"}
                for item in row.tasks
            )
            row.progress = round(terminal / len(row.tasks) * 100, 1) if row.tasks else 100
            self._add_event(
                session,
                mission_id=mission_id,
                actor="nexus",
                event_type="mission_failed",
                metadata={"error_code": safe_error[:100]},
            )
            session.flush()
            return self._to_mission(row)

    def recover_interrupted_missions(self) -> int:
        recovered = 0
        with self._db.session_factory.begin() as session:
            rows = session.scalars(
                select(MissionRecord).where(
                    MissionRecord.status.in_(("planning", "executing"))
                )
            ).all()
            for row in rows:
                row.status = "failed"
                row.updated_at = datetime.now(UTC)
                row.errors_json = [
                    *row.errors_json,
                    "backend_restarted_during_execution",
                ]
                for subtask in row.tasks:
                    if subtask.status in {"pending", "running"}:
                        subtask.status = "failed"
                        subtask.error = "backend_restarted_during_execution"
                for message in session.scalars(
                    select(ConversationMessageRecord).where(
                        ConversationMessageRecord.mission_id == row.id,
                        ConversationMessageRecord.status == "pending",
                    )
                ).all():
                    message.content = (
                        "The backend restarted during this mission; no final response was generated."
                    )
                    message.status = "failed"
                    message.error_code = "backend_restarted"
                    conversation = session.get(
                        ConversationRecord,
                        message.conversation_id,
                    )
                    if conversation:
                        conversation.status = "failed"
                        conversation.updated_at = datetime.now(UTC)
                terminal = sum(
                    task.status in {"completed", "failed", "cancelled"}
                    for task in row.tasks
                )
                row.progress = (
                    round(terminal / len(row.tasks) * 100, 1)
                    if row.tasks
                    else 100
                )
                self._add_event(
                    session,
                    mission_id=row.id,
                    actor="nexus",
                    event_type="mission_recovered_as_failed",
                    metadata={"reason": "backend_restarted"},
                )
                recovered += 1
        return recovered

    def create_conversation(
        self,
        title: str | None = None,
        *,
        user_id: str | None = None,
    ) -> Conversation:
        now = datetime.now(UTC)
        row = ConversationRecord(
            id=uuid4().hex,
            user_id=user_id,
            title=(title or "New conversation")[:240],
            status="active",
            created_at=now,
            updated_at=now,
        )
        with self._db.session_factory.begin() as session:
            session.add(row)
            self._add_event(
                session,
                mission_id=None,
                conversation_id=row.id,
                actor="nexus",
                event_type="conversation_created",
            )
        return Conversation(
            id=row.id,
            title=row.title,
            status="active",
            created_at=now,
            updated_at=now,
        )

    def list_conversations(
        self,
        *,
        user_id: str | None = None,
    ) -> list[Conversation]:
        with self._db.session_factory() as session:
            statement = select(ConversationRecord)
            if user_id is not None:
                statement = statement.where(ConversationRecord.user_id == user_id)
            rows = session.scalars(
                statement.order_by(ConversationRecord.updated_at.desc())
            ).all()
            message_counts_query = select(
                ConversationMessageRecord.conversation_id,
                func.count(ConversationMessageRecord.id),
            ).group_by(ConversationMessageRecord.conversation_id)
            if user_id is not None:
                message_counts_query = message_counts_query.join(
                    ConversationRecord,
                    ConversationRecord.id == ConversationMessageRecord.conversation_id,
                ).where(ConversationRecord.user_id == user_id)
            message_counts = dict(
                session.execute(message_counts_query).all()
            )
            return [
                self._to_conversation(row, message_counts.get(row.id, 0))
                for row in rows
            ]

    def get_conversation(
        self,
        conversation_id: str,
        *,
        user_id: str | None = None,
    ) -> Conversation | None:
        with self._db.session_factory() as session:
            statement = select(ConversationRecord).where(
                ConversationRecord.id == conversation_id
            )
            if user_id is not None:
                statement = statement.where(ConversationRecord.user_id == user_id)
            row = session.scalar(statement)
            if row is None:
                return None
            count = session.scalar(
                select(func.count(ConversationMessageRecord.id)).where(
                    ConversationMessageRecord.conversation_id == conversation_id
                )
            )
            return self._to_conversation(row, count or 0)

    def add_conversation_message(
        self,
        conversation_id: str,
        *,
        role: Literal["user", "assistant"],
        content: str,
        agent_id: str | None = None,
        mission_id: str | None = None,
        status: Literal["pending", "completed", "failed"] = "completed",
        error_code: str | None = None,
        user_id: str | None = None,
    ) -> ConversationMessage:
        message = ConversationMessage(
            id=uuid4().hex,
            conversation_id=conversation_id,
            mission_id=mission_id,
            role=role,
            agent_id=agent_id,
            content=content,
            status=status,
            error_code=error_code,
            created_at=datetime.now(UTC),
        )
        with self._db.session_factory.begin() as session:
            statement = select(ConversationRecord).where(
                ConversationRecord.id == conversation_id
            )
            if user_id is not None:
                statement = statement.where(ConversationRecord.user_id == user_id)
            conversation = session.scalar(statement)
            if conversation is None:
                raise ConversationNotFoundError(conversation_id)
            session.add(
                ConversationMessageRecord(
                    id=message.id,
                    conversation_id=conversation_id,
                    mission_id=mission_id,
                    role=role,
                    agent_id=agent_id,
                    content=content,
                    status=status,
                    error_code=error_code,
                    created_at=message.created_at,
                )
            )
            conversation.updated_at = datetime.now(UTC)
            if role == "user":
                conversation.status = "active"
                if conversation.title == "New conversation":
                    conversation.title = content[:80]
            self._add_event(
                session,
                mission_id=mission_id,
                conversation_id=conversation_id,
                actor=agent_id or role,
                event_type=f"conversation_message_{role}",
                metadata={"status": status},
            )
        return message

    def update_conversation_message(
        self,
        message_id: str,
        *,
        content: str,
        status: Literal["pending", "completed", "failed"],
        error_code: str | None = None,
    ) -> ConversationMessage | None:
        with self._db.session_factory.begin() as session:
            row = session.get(ConversationMessageRecord, message_id)
            if row is None:
                return None
            row.content = content
            row.status = status
            row.error_code = error_code
            result = self._to_conversation_message(row)
            conversation = session.get(ConversationRecord, row.conversation_id)
            if conversation:
                conversation.updated_at = datetime.now(UTC)
                if status == "failed":
                    conversation.status = "failed"
            return result

    def conversation_messages(
        self,
        conversation_id: str,
        *,
        limit: int | None = None,
        user_id: str | None = None,
    ) -> list[ConversationMessage]:
        with self._db.session_factory() as session:
            owner_query = select(ConversationRecord.id).where(
                ConversationRecord.id == conversation_id
            )
            if user_id is not None:
                owner_query = owner_query.where(ConversationRecord.user_id == user_id)
            if session.scalar(owner_query) is None:
                raise ConversationNotFoundError(conversation_id)
            if limit is not None:
                rows = session.scalars(
                    select(ConversationMessageRecord)
                    .where(ConversationMessageRecord.conversation_id == conversation_id)
                    .order_by(
                        ConversationMessageRecord.created_at.desc(),
                        ConversationMessageRecord.id.desc(),
                    )
                    .limit(limit)
                ).all()
                rows.reverse()
            else:
                rows = session.scalars(
                    select(ConversationMessageRecord)
                    .where(ConversationMessageRecord.conversation_id == conversation_id)
                    .order_by(
                        ConversationMessageRecord.created_at,
                        ConversationMessageRecord.id,
                    )
                ).all()
            return [self._to_conversation_message(row) for row in rows]

    def recent_conversation_context(
        self,
        conversation_id: str,
        *,
        limit: int,
        user_id: str | None = None,
    ) -> list[ConversationMessage]:
        return self.conversation_messages(
            conversation_id,
            limit=limit,
            user_id=user_id,
        )

    def reserve_usage(
        self,
        *,
        mission_id: str | None,
        conversation_id: str | None,
        task_key: str | None,
        agent_id: str,
        provider_name: str,
        model_name: str,
        call_type: str,
        estimated_input_tokens: int,
        reserved_output_tokens: int,
        max_calls: int,
        max_tokens: int,
        max_user_calls_per_day: int,
        max_user_tokens_per_day: int,
    ) -> str:
        with self._db.session_factory.begin() as session:
            owner_id = None
            if mission_id:
                mission = session.scalar(
                    select(MissionRecord)
                    .where(MissionRecord.id == mission_id)
                    .with_for_update()
                )
                if mission is None:
                    raise MissionNotFoundError(mission_id)
                owner_id = mission.user_id
                count, used = session.execute(
                    select(
                        func.count(ModelUsageRecord.id),
                        func.coalesce(
                            func.sum(
                                ModelUsageRecord.input_tokens
                                + ModelUsageRecord.output_tokens
                                + ModelUsageRecord.reserved_tokens
                            ),
                            0,
                        ),
                    ).where(ModelUsageRecord.mission_id == mission_id)
                ).one()
                needed = estimated_input_tokens + reserved_output_tokens
                if count >= max_calls:
                    raise ModelBudgetExceeded("model_call_limit_exceeded")
                if used + needed > max_tokens:
                    raise ModelBudgetExceeded("model_token_limit_exceeded")
            else:
                needed = estimated_input_tokens + reserved_output_tokens
                if conversation_id:
                    owner_id = session.scalar(
                        select(ConversationRecord.user_id).where(
                            ConversationRecord.id == conversation_id
                        )
                    )

            if owner_id is not None:
                session.scalar(
                    select(UserRecord.id)
                    .where(UserRecord.id == owner_id)
                    .with_for_update()
                )
                since = datetime.now(UTC) - timedelta(days=1)
                daily_calls, daily_tokens = session.execute(
                    select(
                        func.count(ModelUsageRecord.id),
                        func.coalesce(
                            func.sum(
                                ModelUsageRecord.input_tokens
                                + ModelUsageRecord.output_tokens
                                + ModelUsageRecord.reserved_tokens
                            ),
                            0,
                        ),
                    ).where(
                        ModelUsageRecord.user_id == owner_id,
                        ModelUsageRecord.created_at >= since,
                    )
                ).one()
                if daily_calls >= max_user_calls_per_day:
                    raise ModelBudgetExceeded("user_daily_model_call_limit_exceeded")
                if daily_tokens + needed > max_user_tokens_per_day:
                    raise ModelBudgetExceeded("user_daily_model_token_limit_exceeded")

            usage = ModelUsageRecord(
                id=uuid4().hex,
                user_id=owner_id,
                mission_id=mission_id,
                conversation_id=conversation_id,
                task_key=task_key,
                agent_id=agent_id,
                provider_name=provider_name,
                model_name=model_name,
                call_type=call_type,
                status="started",
                reserved_tokens=needed,
                created_at=datetime.now(UTC),
            )
            session.add(usage)
            return usage.id

    def finish_usage(
        self,
        usage_id: str,
        *,
        input_tokens: int,
        output_tokens: int,
        status: str,
        error_code: str | None = None,
    ) -> None:
        with self._db.session_factory.begin() as session:
            row = session.get(ModelUsageRecord, usage_id)
            if row is None:
                return
            row.input_tokens = max(0, input_tokens)
            row.output_tokens = max(0, output_tokens)
            row.total_tokens = row.input_tokens + row.output_tokens
            row.reserved_tokens = 0
            row.status = status
            row.error_code = error_code
            row.completed_at = datetime.now(UTC)
            self._add_event(
                session,
                mission_id=row.mission_id,
                conversation_id=row.conversation_id,
                task_key=row.task_key,
                actor=row.agent_id,
                event_type="model_call_finished",
                metadata={
                    "provider": row.provider_name,
                    "model": row.model_name,
                    "status": status,
                    "input_tokens": row.input_tokens,
                    "output_tokens": row.output_tokens,
                    "error_code": error_code,
                },
            )

    def usage_summary(
        self,
        *,
        max_calls: int,
        max_tokens: int,
        user_id: str | None = None,
    ) -> UsageSummary:
        with self._db.session_factory() as session:
            statement = select(
                func.count(ModelUsageRecord.id),
                func.coalesce(func.sum(case(
                    (ModelUsageRecord.status == "completed", 1),
                    else_=0,
                )), 0),
                func.coalesce(func.sum(case(
                    (
                        ModelUsageRecord.status.not_in(("completed", "started")),
                        1,
                    ),
                    else_=0,
                )), 0),
                func.coalesce(func.sum(ModelUsageRecord.input_tokens), 0),
                func.coalesce(func.sum(ModelUsageRecord.output_tokens), 0),
                func.coalesce(func.sum(ModelUsageRecord.reserved_tokens), 0),
            )
            if user_id is not None:
                statement = statement.where(ModelUsageRecord.user_id == user_id)
            total_calls, completed, failed, input_tokens, output_tokens, reserved = (
                session.execute(statement).one()
            )
        return UsageSummary(
            total_calls=total_calls,
            completed_calls=completed,
            failed_calls=failed,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            in_flight_reserved_tokens=reserved,
            max_calls_per_mission=max_calls,
            max_tokens_per_mission=max_tokens,
        )

    def _add_event(
        self,
        session,
        *,
        mission_id: str | None,
        actor: str,
        event_type: str,
        metadata: dict[str, Any] | None = None,
        conversation_id: str | None = None,
        task_key: str | None = None,
    ) -> None:
        user_id = None
        if mission_id:
            user_id = session.scalar(
                select(MissionRecord.user_id).where(MissionRecord.id == mission_id)
            )
        if user_id is None and conversation_id:
            user_id = session.scalar(
                select(ConversationRecord.user_id).where(
                    ConversationRecord.id == conversation_id
                )
            )
        session.add(
            ExecutionEventRecord(
                id=uuid4().hex,
                user_id=user_id,
                mission_id=mission_id,
                conversation_id=conversation_id,
                task_key=task_key,
                actor=actor,
                event_type=event_type,
                metadata_json=metadata or {},
                created_at=datetime.now(UTC),
            )
        )

    @staticmethod
    def _task_record(mission_id: str, task: PlannedSubtask, order: int) -> MissionTaskRecord:
        return MissionTaskRecord(
            id=uuid4().hex,
            mission_id=mission_id,
            task_key=task.id,
            title=task.title,
            description=task.description,
            agent_id=task.agent_id,
            dependencies_json=task.dependencies,
            status=task.status,
            result_json=(
                task.result.model_dump(mode="json") if task.result is not None else None
            ),
            error=task.error,
            order_index=order,
        )

    @classmethod
    def _to_mission(cls, row: MissionRecord) -> Mission:
        subtasks = [
            PlannedSubtask(
                id=task.task_key,
                title=task.title,
                description=task.description,
                agent_id=task.agent_id,
                dependencies=task.dependencies_json or [],
                status=task.status,
                result=(
                    AgentTaskResult.model_validate(task.result_json)
                    if task.result_json is not None
                    else None
                ),
                error=task.error,
            )
            for task in row.tasks
        ]
        return Mission(
            id=row.id,
            goal=row.goal,
            conversation_id=row.conversation_id,
            status=row.status,
            created_at=cls._aware(row.created_at),
            updated_at=cls._aware(row.updated_at),
            intent=row.intent_json,
            requirements=row.requirements_json or [],
            selected_agents=row.selected_agents_json or [],
            subtasks=subtasks,
            dependencies=[
                MissionDependency.model_validate(item)
                for item in (row.dependencies_json or [])
            ],
            progress=row.progress,
            execution_mode=row.execution_mode,
            planning_mode=row.planning_mode,
            result=row.result_json,
            errors=row.errors_json or [],
        )

    @classmethod
    def _to_agent_message(cls, row: AgentMessageRecord) -> AgentMessage:
        return AgentMessage(
            id=row.id,
            mission_id=row.mission_id,
            sender_agent=row.sender_agent,
            recipient_agent=row.recipient_agent,
            message_type=row.message_type,
            content=row.content,
            timestamp=cls._aware(row.timestamp),
        )

    @classmethod
    def _to_conversation(cls, row: ConversationRecord, message_count: int) -> Conversation:
        return Conversation(
            id=row.id,
            title=row.title,
            status=row.status,
            created_at=cls._aware(row.created_at),
            updated_at=cls._aware(row.updated_at),
            message_count=message_count,
        )

    @classmethod
    def _to_conversation_message(
        cls,
        row: ConversationMessageRecord,
    ) -> ConversationMessage:
        return ConversationMessage(
            id=row.id,
            conversation_id=row.conversation_id,
            mission_id=row.mission_id,
            role=row.role,
            agent_id=row.agent_id,
            content=row.content,
            status=row.status,
            error_code=row.error_code,
            created_at=cls._aware(row.created_at),
        )

    @staticmethod
    def _aware(value: datetime) -> datetime:
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value
