from app.schemas.agent import AgentProfile

_SYSTEM_INSTRUCTION_PLACEHOLDER = (
    "Placeholder only. Agent orchestration and model instructions are not "
    "configured in this milestone."
)

_AGENTS = (
    AgentProfile(
        id="nexus",
        name="Nexus",
        role="Central AI orchestrator",
        description="Coordinates future workflows across the configured agent profiles.",
        capabilities=("Workflow coordination", "Task routing", "Planning"),
        status="configured",
        icon="network",
        system_instruction=_SYSTEM_INSTRUCTION_PLACEHOLDER,
    ),
    AgentProfile(
        id="atlas",
        name="Atlas",
        role="Research specialist",
        description="A profile for structured research and source synthesis workflows.",
        capabilities=("Research", "Source synthesis", "Knowledge discovery"),
        status="configured",
        icon="compass",
        system_instruction=_SYSTEM_INSTRUCTION_PLACEHOLDER,
    ),
    AgentProfile(
        id="nova",
        name="Nova",
        role="Creative specialist",
        description="A profile for future ideation and creative production workflows.",
        capabilities=("Ideation", "Creative direction", "Content planning"),
        status="configured",
        icon="sparkles",
        system_instruction=_SYSTEM_INSTRUCTION_PLACEHOLDER,
    ),
    AgentProfile(
        id="cipher",
        name="Cipher",
        role="Coding specialist",
        description="A profile for future software development and code review workflows.",
        capabilities=("Code generation", "Code review", "Technical planning"),
        status="configured",
        icon="code",
        system_instruction=_SYSTEM_INSTRUCTION_PLACEHOLDER,
    ),
    AgentProfile(
        id="sage",
        name="Sage",
        role="Learning specialist",
        description="A profile for future learning, explanation, and study workflows.",
        capabilities=("Learning plans", "Explanations", "Knowledge organization"),
        status="configured",
        icon="book-open",
        system_instruction=_SYSTEM_INSTRUCTION_PLACEHOLDER,
    ),
    AgentProfile(
        id="echo",
        name="Echo",
        role="Communication specialist",
        description="A profile for future communication and collaboration workflows.",
        capabilities=("Communication", "Summarization", "Collaboration"),
        status="configured",
        icon="message-circle",
        system_instruction=_SYSTEM_INSTRUCTION_PLACEHOLDER,
    ),
    AgentProfile(
        id="oracle",
        name="Oracle",
        role="Analytics specialist",
        description="A profile for future analysis, reporting, and insight workflows.",
        capabilities=("Analytics", "Reporting", "Insight discovery"),
        status="configured",
        icon="chart-no-axes-combined",
        system_instruction=_SYSTEM_INSTRUCTION_PLACEHOLDER,
    ),
    AgentProfile(
        id="sentinel",
        name="Sentinel",
        role="Security and quality specialist",
        description="A profile for future security, reliability, and quality workflows.",
        capabilities=("Security review", "Quality checks", "Risk assessment"),
        status="configured",
        icon="shield-check",
        system_instruction=_SYSTEM_INSTRUCTION_PLACEHOLDER,
    ),
)


class AgentRegistry:
    def __init__(self, agents: tuple[AgentProfile, ...] = _AGENTS) -> None:
        self._agents = agents
        self._agents_by_id = {agent.id: agent for agent in agents}

    def list_agents(self) -> tuple[AgentProfile, ...]:
        return self._agents

    def get_agent(self, agent_id: str) -> AgentProfile | None:
        return self._agents_by_id.get(agent_id)


agent_registry = AgentRegistry()
