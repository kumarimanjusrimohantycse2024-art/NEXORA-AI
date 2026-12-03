from typing import Literal

from pydantic import BaseModel

IntentCategory = Literal[
    "learning",
    "coding",
    "research",
    "writing",
    "creative",
    "communication",
    "analytics",
    "security",
    "general",
    "multi_step",
]
Complexity = Literal["low", "medium", "high"]


class IntentAnalysis(BaseModel):
    category: IntentCategory
    detected_categories: list[str]
    extracted_requirements: list[str]
    complexity: Complexity
    required_capabilities: list[str]


class OrchestratorStatusResponse(BaseModel):
    status: Literal["ready"]
    execution_mode: Literal["deterministic", "provider"]
    provider_status: Literal["configured", "provider_not_configured"]
    provider_name: str | None
    max_execution_steps: int
    max_concurrent_tasks: int
    mission_timeout_seconds: float
