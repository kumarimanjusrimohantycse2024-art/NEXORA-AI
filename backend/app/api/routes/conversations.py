from fastapi import APIRouter, HTTPException, status

from app.schemas.conversation import (
    Conversation,
    ConversationCreateRequest,
    ConversationListResponse,
    ConversationMessagesResponse,
    ConversationTurnResponse,
    SendConversationMessageRequest,
)
from app.services.agent_registry import agent_registry
from app.services.mission_state import ConversationNotFoundError
from app.services.runtime import conversation_service

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.post("", response_model=Conversation, status_code=status.HTTP_201_CREATED)
def create_conversation(request: ConversationCreateRequest) -> Conversation:
    return conversation_service.create(request.title)


@router.get("", response_model=ConversationListResponse)
def list_conversations() -> ConversationListResponse:
    conversations = conversation_service.list()
    return ConversationListResponse(
        conversations=conversations,
        total=len(conversations),
    )


@router.get("/{conversation_id}", response_model=Conversation)
def get_conversation(conversation_id: str) -> Conversation:
    conversation = conversation_service.get(conversation_id)
    if conversation is None:
        raise _not_found(conversation_id)
    return conversation


@router.get(
    "/{conversation_id}/messages",
    response_model=ConversationMessagesResponse,
)
def get_conversation_messages(conversation_id: str) -> ConversationMessagesResponse:
    try:
        messages = conversation_service.messages(conversation_id)
    except ConversationNotFoundError as error:
        raise _not_found(conversation_id) from error
    return ConversationMessagesResponse(
        conversation_id=conversation_id,
        messages=messages,
        total=len(messages),
    )


@router.post(
    "/{conversation_id}/messages",
    response_model=ConversationTurnResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def send_conversation_message(
    conversation_id: str,
    request: SendConversationMessageRequest,
) -> ConversationTurnResponse:
    if (
        request.requested_agent_id
        and request.requested_agent_id != "nexus"
        and agent_registry.get_agent(request.requested_agent_id) is None
    ):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "requested_agent_not_found",
                "message": "The requested specialist is not registered.",
            },
        )
    try:
        return await conversation_service.send(
            conversation_id,
            content=request.content,
            requested_agent_id=request.requested_agent_id,
        )
    except ConversationNotFoundError as error:
        raise _not_found(conversation_id) from error


def _not_found(conversation_id: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={
            "code": "conversation_not_found",
            "message": f"Conversation '{conversation_id}' was not found.",
        },
    )
