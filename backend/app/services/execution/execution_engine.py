import asyncio

from app.schemas.mission import PlannedSubtask
from app.services.execution.agent_executor import AgentExecutor
from app.services.mission_state import MissionStateStore
from app.services.orchestrator.result_synthesizer import ResultSynthesizer
from app.services.providers.registry import ProviderRegistry


class ExecutionEngine:
    def __init__(
        self,
        store: MissionStateStore,
        executor: AgentExecutor,
        providers: ProviderRegistry,
        synthesizer: ResultSynthesizer,
        *,
        max_steps: int,
        max_concurrent_tasks: int,
        timeout_seconds: float,
    ) -> None:
        self._store = store
        self._executor = executor
        self._providers = providers
        self._synthesizer = synthesizer
        self._max_steps = max_steps
        self._semaphore = asyncio.Semaphore(max_concurrent_tasks)
        self._timeout_seconds = timeout_seconds

    async def run(self, mission_id: str) -> None:
        mission = self._store.get(mission_id)
        if mission is None:
            return
        try:
            if len(mission.subtasks) > self._max_steps:
                raise RuntimeError("execution_step_limit_exceeded")
            await asyncio.wait_for(
                self._execute_dependency_graph(mission_id),
                timeout=self._timeout_seconds,
            )
        except asyncio.TimeoutError:
            self._store.add_message(
                mission_id,
                sender_agent="nexus",
                recipient_agent="nexus",
                message_type="error_report",
                content="Mission execution exceeded the configured time limit.",
            )
            self._store.fail(mission_id, "mission_timeout")
            return
        except asyncio.CancelledError:
            raise
        except Exception as error:
            self._store.add_message(
                mission_id,
                sender_agent="nexus",
                recipient_agent="nexus",
                message_type="error_report",
                content=f"Mission execution failed: {self._safe_error(error)}",
            )
            self._store.fail(mission_id, self._safe_error(error))
            return

        latest = self._store.get(mission_id)
        if latest is None or latest.status != "executing":
            return
        failed_tasks = [task for task in latest.subtasks if task.status == "failed"]
        results = [
            task.result
            for task in latest.subtasks
            if task.status == "completed" and task.result is not None
        ]
        if not results:
            self._store.fail(
                mission_id,
                "No specialist model task completed; no final response was synthesized.",
            )
            return
        result = await self._synthesizer.synthesize(
            latest,
            results,
            failed_tasks=failed_tasks,
        )
        if failed_tasks:
            self._store.add_message(
                mission_id,
                sender_agent="nexus",
                recipient_agent="nexus",
                message_type="synthesis",
                content=result.summary,
            )
            self._store.fail(
                mission_id,
                f"{len(failed_tasks)} subtask(s) failed; partial results are shown.",
                result=result,
            )
            return
        self._store.add_message(
            mission_id,
            sender_agent="nexus",
            recipient_agent="nexus",
            message_type="synthesis",
            content=result.summary,
        )
        self._store.complete(mission_id, result)

    async def _execute_dependency_graph(self, mission_id: str) -> None:
        mission = self._store.get(mission_id)
        if mission is None:
            return
        tasks = {task.id: task for task in mission.subtasks}
        pending = set(tasks)

        while pending:
            latest = self._store.get(mission_id)
            if latest is None or latest.status != "executing":
                return
            status_by_id = {task.id: task.status for task in latest.subtasks}

            dependency_failed = [
                task_id
                for task_id in pending
                if any(
                    status_by_id.get(dependency) in {"failed", "cancelled"}
                    for dependency in tasks[task_id].dependencies
                )
            ]
            for task_id in dependency_failed:
                task = tasks[task_id]
                message = "A prerequisite subtask failed or was cancelled."
                self._store.update_subtask(
                    mission_id,
                    task_id,
                    status="failed",
                    error=message,
                )
                self._store.add_message(
                    mission_id,
                    sender_agent="nexus",
                    recipient_agent=task.agent_id,
                    message_type="error_report",
                    content=message,
                )
                pending.remove(task_id)

            ready = [
                tasks[task_id]
                for task_id in pending
                if all(status_by_id.get(dependency) == "completed" for dependency in tasks[task_id].dependencies)
            ]
            if not ready:
                if pending:
                    raise RuntimeError("invalid_dependency_graph")
                break

            results_by_task = {task.id: task.result for task in latest.subtasks}
            await asyncio.gather(
                *(
                    self._execute_subtask(
                        mission_id,
                        tasks[task.id],
                        [
                            results_by_task[dependency_id]
                            for dependency_id in tasks[task.id].dependencies
                            if results_by_task.get(dependency_id) is not None
                        ],
                    )
                    for task in ready
                )
            )
            pending.difference_update(task.id for task in ready)

    async def _execute_subtask(
        self,
        mission_id: str,
        subtask: PlannedSubtask,
        upstream_results,
    ) -> None:
        started = self._store.update_subtask(mission_id, subtask.id, status="running")
        if started is None or next(
            (task.status for task in started.subtasks if task.id == subtask.id),
            None,
        ) != "running":
            return
        self._store.add_message(
            mission_id,
            sender_agent="nexus",
            recipient_agent=subtask.agent_id,
            message_type="task_assignment",
            content=f"Assigned {subtask.title}: {subtask.description}",
        )
        self._store.add_message(
            mission_id,
            sender_agent=subtask.agent_id,
            recipient_agent="nexus",
            message_type="progress_update",
            content=f"{subtask.title} started through the configured execution service.",
        )
        try:
            async with self._semaphore:
                mission = self._store.get(mission_id)
                if mission is None or mission.status != "executing":
                    return
                result = await self._executor.execute(mission, subtask, upstream_results)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            message = self._safe_error(error)
            self._store.update_subtask(
                mission_id,
                subtask.id,
                status="failed",
                error=message,
            )
            self._store.add_message(
                mission_id,
                sender_agent=subtask.agent_id,
                recipient_agent="nexus",
                message_type="error_report",
                content=message,
            )
            return

        updated = self._store.update_subtask(
            mission_id,
            subtask.id,
            status="completed",
            result=result,
        )
        if updated is None or updated.status == "cancelled":
            return
        self._store.add_message(
            mission_id,
            sender_agent=subtask.agent_id,
            recipient_agent="nexus",
            message_type="task_completion",
            content=f"{subtask.title} finished in {result.execution_mode} mode.",
        )
        self._store.add_message(
            mission_id,
            sender_agent=subtask.agent_id,
            recipient_agent="nexus",
            message_type="result_sharing",
            content=result.content,
        )
        latest = self._store.get(mission_id)
        if latest is not None and latest.status == "executing":
            for dependent in latest.subtasks:
                if (
                    subtask.id in dependent.dependencies
                    and dependent.status == "pending"
                    and dependent.agent_id != subtask.agent_id
                ):
                    self._store.add_message(
                        mission_id,
                        sender_agent=subtask.agent_id,
                        recipient_agent=dependent.agent_id,
                        message_type="result_sharing",
                        content=result.content,
                    )

    @staticmethod
    def _safe_error(error: Exception) -> str:
        if isinstance(error, RuntimeError) and str(error):
            return str(error)[:1000]
        return f"{type(error).__name__} during agent execution."
