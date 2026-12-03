from app.schemas.agent import AgentProfile
from app.schemas.mission import MissionDependency, PlannedSubtask
from app.schemas.orchestrator import IntentAnalysis


class TaskPlanner:
    def plan(
        self,
        goal: str,
        intent: IntentAnalysis,
        selected_agents: list[AgentProfile],
    ) -> tuple[list[PlannedSubtask], list[MissionDependency]]:
        subtasks = [
            PlannedSubtask(
                id=f"task-{index + 1}-{agent.id}",
                title=f"{agent.name}: {self._task_label(agent.id)}",
                description=(
                    f"Address the {agent.role.lower()} aspect of the user's goal. "
                    f"Requested goal: {goal}"
                ),
                agent_id=agent.id,
            )
            for index, agent in enumerate(selected_agents)
        ]

        dependency_pairs: list[tuple[str, str]] = []
        if "research" in intent.detected_categories and "writing" in intent.detected_categories:
            research_task = next(
                (task for task in subtasks if task.agent_id == "atlas"),
                None,
            )
            writing_task = next(
                (task for task in subtasks if task.agent_id == "nova"),
                None,
            )
            if research_task and writing_task:
                writing_task.dependencies.append(research_task.id)
                dependency_pairs.append((writing_task.id, research_task.id))

        dependencies = [
            MissionDependency(task_id=task_id, depends_on=dependency_id)
            for task_id, dependency_id in dependency_pairs
        ]
        return subtasks, dependencies

    @staticmethod
    def _task_label(agent_id: str) -> str:
        return {
            "atlas": "research",
            "nova": "writing and creative planning",
            "cipher": "implementation planning",
            "sage": "learning support",
            "echo": "communication support",
            "oracle": "analysis",
            "sentinel": "security and quality review",
        }.get(agent_id, "task support")
