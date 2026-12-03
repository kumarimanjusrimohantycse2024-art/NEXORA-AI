from app.schemas.agent import AgentProfile
from app.services.agent_registry import AgentRegistry, agent_registry

_CAPABILITY_MATCHES = {
    "learning": ("learning", "explanations"),
    "coding": ("code", "technical planning"),
    "research": ("research", "source synthesis", "knowledge discovery"),
    "writing": ("creative direction", "content planning"),
    "creative": ("ideation", "creative direction"),
    "communication": ("communication", "summarization", "collaboration"),
    "analytics": ("analytics", "reporting", "insight discovery"),
    "security": ("security", "quality", "risk assessment"),
    "clarification": ("communication", "summarization"),
    "clarification": "echo",
}


class AgentSelector:
    def __init__(self, registry: AgentRegistry = agent_registry) -> None:
        self._registry = registry

    def select(self, required_capabilities: list[str]) -> list[AgentProfile]:
        selected: list[AgentProfile] = []
        seen_ids: set[str] = set()
        for capability in required_capabilities:
            matches = _CAPABILITY_MATCHES.get(capability, ())
            agent = next(
                (
                    candidate
                    for candidate in self._registry.list_agents()
                    if candidate.id != "nexus"
                    and candidate.id not in seen_ids
                    and any(
                        term in registered_capability.casefold()
                        for term in matches
                        for registered_capability in candidate.capabilities
                    )
                ),
                None,
            )
            if agent:
                selected.append(agent)
                seen_ids.add(agent.id)
        return selected
