from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


AgentStatus = Literal["configured"]
AgentIcon = Literal[
    "network",
    "compass",
    "sparkles",
    "code",
    "book-open",
    "message-circle",
    "chart-no-axes-combined",
    "shield-check",
]


class AgentProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    role: str = Field(min_length=1)
    description: str = Field(min_length=1)
    capabilities: tuple[str, ...]
    status: AgentStatus
    icon: AgentIcon
    system_instruction: str = Field(min_length=1)


class AgentListResponse(BaseModel):
    agents: tuple[AgentProfile, ...]
    total: int
