from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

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
