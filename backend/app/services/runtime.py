from app.core.config import get_settings
from app.services.execution.agent_executor import AgentExecutor
from app.services.execution.execution_engine import ExecutionEngine
from app.services.mission_state import MissionStateStore
from app.services.orchestrator.orchestrator import MissionOrchestrator
from app.services.orchestrator.result_synthesizer import ResultSynthesizer
from app.services.providers.registry import ProviderRegistry

settings = get_settings()
mission_store = MissionStateStore()
provider_registry = ProviderRegistry(settings)
agent_executor = AgentExecutor(provider_registry)
execution_engine = ExecutionEngine(
    mission_store,
    agent_executor,
    provider_registry,
    ResultSynthesizer(),
    max_steps=settings.max_execution_steps,
    max_concurrent_tasks=settings.max_concurrent_tasks,
    timeout_seconds=settings.mission_timeout_seconds,
)
nexus = MissionOrchestrator(
    mission_store,
    execution_engine=execution_engine,
    providers=provider_registry,
    max_steps=settings.max_execution_steps,
    max_concurrent_tasks=settings.max_concurrent_tasks,
    timeout_seconds=settings.mission_timeout_seconds,
)
