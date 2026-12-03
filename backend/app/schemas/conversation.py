from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ConversationStatus = Literal["active", "completed", "failed"]
ConversationMessageStatus = Literal["pending", "completed", "failed"]


class ConversationCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=240)


class Conversation(BaseModel):
    id: str
    title: str
    status: ConversationStatus
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ConversationMessage(BaseModel):
    id: str
    conversation_id: str
    mission_id: str | None = None
    role: Literal["user", "assistant"]
    agent_id: str | None = None
    content: str
    status: ConversationMessageStatus
    error_code: str | None = None
    created_at: datetime


class ConversationListResponse(BaseModel):
    conversations: list[Conversation]
    total: int


class ConversationMessagesResponse(BaseModel):
    conversation_id: str
    messages: list[ConversationMessage]
    total: int


class SendConversationMessageRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    content: str = Field(min_length=1, max_length=8000)
    requested_agent_id: str | None = Field(default=None, min_length=1, max_length=80)


class ConversationTurnResponse(BaseModel):
    conversation_id: str
    user_message: ConversationMessage
    mission_id: str | None
    status: Literal["accepted", "provider_not_configured"]


class UsageSummary(BaseModel):
    total_calls: int
    completed_calls: int
    failed_calls: int
    input_tokens: int
    output_tokens: int
    in_flight_reserved_tokens: int
    max_calls_per_mission: int
    max_tokens_per_mission: int
