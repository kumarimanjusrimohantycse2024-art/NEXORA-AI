from datetime import UTC, datetime

from app.schemas.agent import AgentProfile
from app.schemas.mission import AgentTaskResult, Mission, PlannedSubtask
from app.schemas.model import ModelMessage, ModelRequest
from app.services.agent_registry import AgentRegistry, agent_registry
from app.services.providers.base import ModelProvider
from app.services.providers.registry import ProviderRegistry


class AgentExecutionError(RuntimeError):
    pass


class AgentExecutor:
    def __init__(
        self,
        providers: ProviderRegistry,
        registry: AgentRegistry = agent_registry,
    ) -> None:
        self._providers = providers
        self._registry = registry

    async def execute(self, mission: Mission, subtask: PlannedSubtask) -> AgentTaskResult:
        agent = self._registry.get_agent(subtask.agent_id)
        if agent is None:
            raise AgentExecutionError(f"Selected agent '{subtask.agent_id}' is not registered.")
        provider: ModelProvider | None = self._providers.get_provider()
        if provider is None:
            return self._deterministic_result(mission, subtask, agent)

        model_name = self._providers.model_name
        if model_name is None:
            raise AgentExecutionError("The configured model name is missing.")
        response = await provider.generate(
            ModelRequest(
                model=model_name,
                messages=[
                    ModelMessage(
                        role="system",
                        content=(
                            f"You are {agent.name}, a specialist with the role {agent.role}. "
                            "Complete only the assigned task. Do not claim external actions "
                            "or tool use that did not occur."
                        ),
                    ),
                    ModelMessage(
                        role="user",
                        content=(
                            f"Mission goal: {mission.goal}\n"
                            f"Assigned subtask: {subtask.title}\n{subtask.description}"
                        ),
                    ),
                ],
            )
        )
        if response.content is None or response.status != "completed":
            raise AgentExecutionError("The configured provider did not return a usable result.")
        return AgentTaskResult(
            agent_id=agent.id,
            execution_mode="provider",
            content=response.content[:12000],
            created_at=datetime.now(UTC),
        )

    @staticmethod
    def _deterministic_result(
        mission: Mission,
        subtask: PlannedSubtask,
        agent: AgentProfile,
    ) -> AgentTaskResult:
        content = (
            f"DETERMINISTIC SCAFFOLD ONLY — {agent.name} ({agent.role}) was selected for "
            f"'{subtask.title}'. Registered capabilities: "
            f"{', '.join(agent.capabilities)}. Requested goal: {mission.goal[:500]}. "
            "No model inference, external research, code generation, or task deliverable "
            "was produced. Configure a model provider for substantive agent output."
        )
        return AgentTaskResult(
            agent_id=agent.id,
            execution_mode="deterministic",
            content=content,
            created_at=datetime.now(UTC),
        )
