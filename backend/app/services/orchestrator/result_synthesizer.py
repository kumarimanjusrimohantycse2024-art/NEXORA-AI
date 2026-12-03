from datetime import UTC, datetime

from app.schemas.mission import AgentTaskResult, Mission, MissionResult


class ResultSynthesizer:
    def synthesize(
        self,
        results: list[AgentTaskResult],
        *,
        provider_configured: bool,
    ) -> MissionResult:
        deterministic = any(result.execution_mode == "deterministic" for result in results)
        if deterministic:
            summary = (
                "The planned workflow ran through deterministic capability handlers. "
                "These results are scaffolding, not AI-generated task deliverables."
            )
        else:
            summary = "The selected model provider returned results for the planned workflow."
        return MissionResult(
            execution_mode="deterministic" if deterministic else "provider",
            provider_status="configured" if provider_configured else "provider_not_configured",
            summary=summary,
            task_results=results,
            created_at=datetime.now(UTC),
        )

    def apply(self, mission: Mission, result: MissionResult) -> Mission:
        mission.result = result
        mission.execution_mode = result.execution_mode
        mission.updated_at = datetime.now(UTC)
        return mission
