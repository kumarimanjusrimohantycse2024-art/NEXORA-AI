from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.orchestrator import IntentAnalysis

MissionStatus = Literal[
    "pending",
    "planning",
    "executing",
    "completed",
    "failed",
    "cancelled",
]
TaskStatus = Literal["pending", "running", "completed", "failed", "cancelled"]
MessageType = Literal[
    "task_assignment",
    "task_completion",
    "progress_update",
    "agent_question",
    "result_sharing",
    "error_report",
    "mission_planned",
    "synthesis",
]
ExecutionMode = Literal["not_started", "deterministic", "provider"]


class MissionPlanRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    goal: str = Field(min_length=8, max_length=4000)
    agent_ids: list[str] = Field(default_factory=list, max_length=4)

    @model_validator(mode="after")
    def validate_agent_ids(self) -> "MissionPlanRequest":
        if self.agent_ids and len(self.agent_ids) < 2:
            raise ValueError("Select between two and four specialists for a council.")
        if len(set(self.agent_ids)) != len(self.agent_ids):
            raise ValueError("Council specialist IDs must be unique.")
        return self


class AgentTaskResult(BaseModel):
    agent_id: str
    execution_mode: Literal["deterministic", "provider"]
    content: str
    assumptions: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    unsupported_claims: list[str] = Field(default_factory=list)
    created_at: datetime


class PlannedSubtask(BaseModel):
    id: str
    title: str
    description: str
    agent_id: str
    dependencies: list[str] = Field(default_factory=list)
    status: TaskStatus = "pending"
    result: AgentTaskResult | None = None
    error: str | None = None


class MissionResult(BaseModel):
    execution_mode: Literal["deterministic", "provider"]
    provider_status: Literal["configured", "provider_not_configured"]
    summary: str
    task_results: list[AgentTaskResult] = Field(default_factory=list)
    completed_work: list[str] = Field(default_factory=list)
    partial_work: list[str] = Field(default_factory=list)
    unresolved_issues: list[str] = Field(default_factory=list)
    created_at: datetime


class MissionDependency(BaseModel):
    task_id: str
    depends_on: str


class Mission(BaseModel):
    id: str
    goal: str
    conversation_id: str | None = None
    status: MissionStatus
    created_at: datetime
    updated_at: datetime
    intent: IntentAnalysis
    requirements: list[str]
    selected_agents: list[str]
    subtasks: list[PlannedSubtask]
    dependencies: list[MissionDependency] = Field(default_factory=list)
    progress: float = Field(default=0, ge=0, le=100)
    execution_mode: ExecutionMode = "not_started"
    planning_mode: Literal["rules", "provider"] = "rules"
    result: MissionResult | None = None
    errors: list[str] = Field(default_factory=list)


class AgentMessage(BaseModel):
    id: str
    mission_id: str
    sender_agent: str
    recipient_agent: str
    message_type: MessageType
    content: str = Field(min_length=1, max_length=4000)
    timestamp: datetime


class MissionListResponse(BaseModel):
    missions: list[Mission]
    total: int


class MissionMessagesResponse(BaseModel):
    mission_id: str
    messages: list[AgentMessage]
    total: int
