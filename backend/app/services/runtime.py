from app.core.config import get_settings
from app.services.auth_service import AuthService
from app.services.execution.agent_executor import AgentExecutor
from app.services.execution.execution_engine import ExecutionEngine
from app.services.conversation_service import ConversationService
from app.services.mission_state import MissionStateStore
from app.services.orchestrator.orchestrator import MissionOrchestrator
from app.services.orchestrator.result_synthesizer import ResultSynthesizer
from app.services.providers.gateway import ModelGateway
from app.services.providers.registry import ProviderRegistry

settings = get_settings()
mission_store = MissionStateStore()
auth_service = AuthService(settings=settings)
provider_registry = ProviderRegistry(settings)
model_gateway = ModelGateway(provider_registry, mission_store, settings)
agent_executor = AgentExecutor(provider_registry, model_gateway, mission_store)
result_synthesizer = ResultSynthesizer(
    model_gateway,
    provider_registry,
    max_output_tokens=settings.max_model_output_tokens,
)
execution_engine = ExecutionEngine(
    mission_store,
    agent_executor,
    provider_registry,
    result_synthesizer,
    max_steps=settings.max_execution_steps,
    max_concurrent_tasks=settings.max_concurrent_tasks,
    timeout_seconds=settings.mission_timeout_seconds,
)
nexus = MissionOrchestrator(
    mission_store,
    execution_engine=execution_engine,
    providers=provider_registry,
    gateway=model_gateway,
    settings=settings,
    max_steps=settings.max_execution_steps,
    max_concurrent_tasks=settings.max_concurrent_tasks,
    timeout_seconds=settings.mission_timeout_seconds,
)
conversation_service = ConversationService(
    mission_store,
    nexus,
    execution_engine,
)
