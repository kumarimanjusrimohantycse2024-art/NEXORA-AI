import json
from datetime import UTC, datetime

from app.schemas.mission import AgentTaskResult, Mission, MissionResult, PlannedSubtask
from app.schemas.model import ModelMessage, ModelRequest
from app.schemas.orchestrator import SynthesisResponse
from app.services.providers.gateway import ModelGateway, ModelGatewayError
from app.services.providers.registry import ProviderRegistry


class ResultSynthesizer:
    def __init__(
        self,
        gateway: ModelGateway,
        providers: ProviderRegistry,
        *,
        max_output_tokens: int = 1800,
    ) -> None:
        self._gateway = gateway
        self._providers = providers
        self._max_output_tokens = max_output_tokens

    async def synthesize(
        self,
        mission: Mission,
        results: list[AgentTaskResult],
        *,
        failed_tasks: list[PlannedSubtask],
    ) -> MissionResult:
        task_outcomes = [
            {
                "agent_id": result.agent_id,
                "content": result.content[:10000],
                "assumptions": result.assumptions,
                "caveats": result.caveats,
                "unsupported_claims": result.unsupported_claims,
            }
            for result in results
        ]
        input_data = {
            "mission_goal": mission.goal,
            "completed_agent_results": task_outcomes,
            "failed_tasks": [
                {
                    "agent_id": task.agent_id,
                    "title": task.title,
                    "error_code": task.error,
                }
                for task in failed_tasks
            ],
            "instructions": [
                "Synthesize only outputs supplied here.",
                "Do not claim independent verification, browsing, or tool use.",
                "Make partial completion and unresolved failures explicit.",
            ],
        }
        try:
            generated = await self._gateway.generate(
                ModelRequest(
                    model=self._providers.model_for_agent("nexus") or "unconfigured",
                    messages=[
                        ModelMessage(
                            role="system",
                            content=(
                                "You are Nexus. Synthesize the actual specialist outputs "
                                "into a useful response. Preserve uncertainty and explicitly "
                                "disclose failed or incomplete work. Never claim verification "
                                "or external actions that did not occur."
                            ),
                        ),
                        ModelMessage(
                            role="user",
                            content=json.dumps(input_data, ensure_ascii=True)[:12000],
                        ),
                    ],
                    max_tokens=self._max_output_tokens,
                ),
                mission_id=mission.id,
                conversation_id=mission.conversation_id,
                task_key=None,
                agent_id="nexus",
                call_type="synthesis",
                response_model=SynthesisResponse,
            )
        except ModelGatewayError:
            raise

        synthesis = generated.structured
        if not isinstance(synthesis, SynthesisResponse):
            raise ModelGatewayError(
                "invalid_model_response",
                "Nexus did not return valid structured synthesis output.",
            )
        partial = bool(failed_tasks)
        summary = synthesis.final_response
        if partial and "partial" not in summary.casefold():
            summary = f"Partial completion: {summary}"
        return MissionResult(
            execution_mode="provider",
            provider_status="configured",
            summary=summary,
            task_results=results,
            completed_work=synthesis.completed_work,
            partial_work=synthesis.partial_work,
            unresolved_issues=synthesis.unresolved_issues,
            created_at=datetime.now(UTC),
        )
