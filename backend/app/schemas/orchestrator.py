from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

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
    model_config = ConfigDict(extra="forbid")

    category: IntentCategory
    detected_categories: list[IntentCategory] = Field(min_length=1, max_length=10)
    extracted_requirements: list[str] = Field(max_length=16)
    complexity: Complexity
    required_capabilities: list[
        Literal[
            "learning",
            "coding",
            "research",
            "writing",
            "creative",
            "communication",
            "analytics",
            "security",
            "clarification",
        ]
    ] = Field(max_length=9)


class AgentStructuredResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str = Field(min_length=1, max_length=12000)
    assumptions: list[str] = Field(default_factory=list, max_length=12)
    caveats: list[str] = Field(default_factory=list, max_length=12)
    unsupported_claims: list[str] = Field(default_factory=list, max_length=12)


class SynthesisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    final_response: str = Field(min_length=1, max_length=16000)
    completed_work: list[str] = Field(default_factory=list, max_length=16)
    partial_work: list[str] = Field(default_factory=list, max_length=16)
    unresolved_issues: list[str] = Field(default_factory=list, max_length=16)


class OrchestratorStatusResponse(BaseModel):
    status: Literal["ready"]
    execution_mode: Literal["rules", "provider"]
    provider_status: Literal[
        "configured", "provider_not_configured", "configuration_error"
    ]
    provider_name: str | None
    model_name: str | None
    provider_message: str
    max_execution_steps: int
    max_concurrent_tasks: int
    mission_timeout_seconds: float
    model_call_timeout_seconds: float
    max_model_calls_per_mission: int
    max_model_tokens_per_mission: int
    max_model_output_tokens: int
