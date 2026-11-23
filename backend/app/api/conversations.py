from collections.abc import Callable
from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db import SessionLocal, get_db
from app.llm.base import LLMProvider
from app.llm.factory import get_llm_provider
from app.schemas.chat import (
    ConversationCreate,
    ConversationDetailOut,
    ConversationOut,
    ConversationUpdate,
    MessageBookmarkUpdateIn,
    MessageOut,
    MessageSendIn,
    MessageSyncResponse,
    MessageTagsUpdateIn,
)
from app.schemas.common import PaginatedResponse
from app.services import chat_service

router = APIRouter(tags=["conversations"])


def get_session_factory() -> Callable[[], Session]:
    return SessionLocal


@router.get("/conversations", response_model=PaginatedResponse[ConversationOut])
def list_conversations(
    course_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ConversationOut]:
    items, total = chat_service.list_conversations(db, course_id=course_id, page=page, page_size=page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation(payload: ConversationCreate, db: Session = Depends(get_db)) -> ConversationOut:
    return chat_service.create_conversation(db, payload)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation_detail(conversation_id: int, db: Session = Depends(get_db)) -> ConversationDetailOut:
    return chat_service.get_conversation_detail(db, conversation_id)


@router.patch("/conversations/{conversation_id}", response_model=ConversationOut)
def rename_conversation(
    conversation_id: int,
    payload: ConversationUpdate,
    db: Session = Depends(get_db),
) -> ConversationOut:
    return chat_service.rename_conversation(db, conversation_id, payload)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: int, db: Session = Depends(get_db)) -> Response:
    chat_service.delete_conversation(db, conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/conversations/{conversation_id}/messages", response_model=None)
async def send_message(
    conversation_id: int,
    payload: MessageSendIn,
    provider: LLMProvider = Depends(get_llm_provider),
    session_factory: Callable[[], Session] = Depends(get_session_factory),
) -> StreamingResponse | MessageSyncResponse:
    if payload.stream:
        generator = chat_service.send_message_stream(
            conversation_id=conversation_id,
            content=payload.content,
            provider=provider,
            session_factory=session_factory,
        )
        return StreamingResponse(
            generator,
            media_type="text/event-stream; charset=utf-8",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
    return await chat_service.send_message_sync(
        conversation_id=conversation_id,
        content=payload.content,
        provider=provider,
        session_factory=session_factory,
    )


@router.put("/messages/{message_id}/knowledge-points", response_model=MessageOut)
def update_message_knowledge_points(
    message_id: int,
    payload: MessageTagsUpdateIn,
    db: Session = Depends(get_db),
) -> MessageOut:
    return chat_service.update_message_knowledge_points(db, message_id, payload)


@router.patch("/messages/{message_id}/bookmark", response_model=MessageOut)
def update_message_bookmark(
    message_id: int,
    payload: MessageBookmarkUpdateIn,
    db: Session = Depends(get_db),
) -> MessageOut:
    return chat_service.update_message_bookmark(db, message_id, payload)
