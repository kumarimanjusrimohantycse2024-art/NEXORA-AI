from datetime import UTC, datetime
from uuid import uuid4

from app.schemas.mission import Mission
from app.schemas.orchestrator import OrchestratorStatusResponse
from app.services.execution.execution_engine import ExecutionEngine
from app.services.mission_state import MissionStateStore
from app.services.orchestrator.agent_selector import AgentSelector
from app.services.orchestrator.intent_classifier import IntentClassifier
from app.services.orchestrator.task_planner import TaskPlanner
from app.services.providers.registry import ProviderRegistry


class MissionOrchestrator:
    def __init__(
        self,
        store: MissionStateStore,
        classifier: IntentClassifier | None = None,
        selector: AgentSelector | None = None,
        planner: TaskPlanner | None = None,
        execution_engine: ExecutionEngine | None = None,
        providers: ProviderRegistry | None = None,
        max_steps: int = 16,
        max_concurrent_tasks: int = 4,
        timeout_seconds: float = 45,
    ) -> None:
        self._store = store
        self._classifier = classifier or IntentClassifier()
        self._selector = selector or AgentSelector()
        self._planner = planner or TaskPlanner()
        self._execution_engine = execution_engine
        self._providers = providers or ProviderRegistry()
        self._max_steps = max_steps
        self._max_concurrent_tasks = max_concurrent_tasks
        self._timeout_seconds = timeout_seconds

    def plan(self, goal: str) -> Mission:
        intent = self._classifier.classify(goal)
        selected_agents = self._selector.select(intent.required_capabilities)
        subtasks, dependencies = self._planner.plan(goal, intent, selected_agents)
        now = datetime.now(UTC)
        mission = Mission(
            id=uuid4().hex,
            goal=goal,
            status="pending",
            created_at=now,
            updated_at=now,
            intent=intent,
            requirements=intent.extracted_requirements,
            selected_agents=[agent.id for agent in selected_agents],
            subtasks=subtasks,
            dependencies=dependencies,
        )
        return self._store.create(mission)

    def execute(self, mission_id: str) -> Mission:
        if self._execution_engine is None:
            raise RuntimeError("The mission execution engine is unavailable.")
        return self._store.start_execution(mission_id, self._execution_engine.run)

    def cancel(self, mission_id: str) -> Mission:
        return self._store.cancel(mission_id)

    def get_status(self) -> OrchestratorStatusResponse:
        provider_status = self._providers.provider_status
        return OrchestratorStatusResponse(
            status="ready",
            execution_mode="provider" if provider_status == "configured" else "deterministic",
            provider_status=provider_status,
            provider_name=self._providers.provider_name,
            max_execution_steps=self._max_steps,
            max_concurrent_tasks=self._max_concurrent_tasks,
            mission_timeout_seconds=self._timeout_seconds,
        )
