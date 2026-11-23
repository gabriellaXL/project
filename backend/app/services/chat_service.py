import asyncio
import json
from collections.abc import AsyncIterator, Callable
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.errors import AppError, bad_request, not_found
from app.llm.base import LLMProvider
from app.models.entities import (
    Conversation,
    Course,
    KnowledgePoint,
    LearningMaterial,
    MaterialKnowledgePoint,
    Message,
    MessageKnowledgePoint,
)
from app.schemas.chat import (
    ConversationCreate,
    ConversationDetailOut,
    ConversationOut,
    ConversationUpdate,
    MessageBookmarkUpdateIn,
    MessageKnowledgePointTagOut,
    MessageOut,
    MessageSyncResponse,
    MessageTagsUpdateIn,
    RelatedMaterialOut,
)
from app.services.profile_service import DEFAULT_USER_ID, get_or_create_default_user


def _load_tags_and_materials_for_messages(
    db: Session, message_ids: list[int]
) -> tuple[dict[int, list[MessageKnowledgePointTagOut]], dict[int, list[RelatedMaterialOut]]]:
    if not message_ids:
        return {}, {}

    tag_rows = db.execute(
        select(
            MessageKnowledgePoint.message_id,
            KnowledgePoint.id,
            KnowledgePoint.name,
            KnowledgePoint.chapter_code,
            MessageKnowledgePoint.tag_source,
        )
        .join(KnowledgePoint, KnowledgePoint.id == MessageKnowledgePoint.knowledge_point_id)
        .where(MessageKnowledgePoint.message_id.in_(message_ids))
        .order_by(KnowledgePoint.sort_order.asc(), KnowledgePoint.id.asc())
    ).all()

    tags_by_msg: dict[int, list[MessageKnowledgePointTagOut]] = {}
    kp_ids: set[int] = set()
    for msg_id, kp_id, kp_name, chapter_code, tag_source in tag_rows:
        kp_ids.add(kp_id)
        tags_by_msg.setdefault(msg_id, []).append(
            MessageKnowledgePointTagOut(
                knowledge_point_id=kp_id,
                name=kp_name,
                chapter_code=chapter_code,
                tag_source=tag_source,
            )
        )

    materials_by_msg: dict[int, list[RelatedMaterialOut]] = {}
    if kp_ids:
        mat_rows = db.execute(
            select(
                MaterialKnowledgePoint.knowledge_point_id,
                LearningMaterial.id,
                LearningMaterial.title,
                LearningMaterial.material_type,
                LearningMaterial.location_hint,
                MaterialKnowledgePoint.section_note,
            )
            .join(LearningMaterial, LearningMaterial.id == MaterialKnowledgePoint.material_id)
            .where(MaterialKnowledgePoint.knowledge_point_id.in_(kp_ids))
            .order_by(LearningMaterial.id.asc())
        ).all()

        mats_by_kp: dict[int, list[RelatedMaterialOut]] = {}
        for kp_id, mat_id, title, mat_type, loc_hint, sec_note in mat_rows:
            mats_by_kp.setdefault(kp_id, []).append(
                RelatedMaterialOut(
                    material_id=mat_id,
                    title=title,
                    material_type=mat_type,
                    location_hint=loc_hint,
                    section_note=sec_note,
                )
            )

        for msg_id, tags in tags_by_msg.items():
            seen_mat_ids: set[int] = set()
            derived: list[RelatedMaterialOut] = []
            for tag in tags:
                for mat in mats_by_kp.get(tag.knowledge_point_id, []):
                    if mat.material_id not in seen_mat_ids:
                        seen_mat_ids.add(mat.material_id)
                        derived.append(mat)
            if derived:
                materials_by_msg[msg_id] = derived

    return tags_by_msg, materials_by_msg


def _to_message_out(
    msg: Message,
    tags_by_msg: dict[int, list[MessageKnowledgePointTagOut]],
    mats_by_msg: dict[int, list[RelatedMaterialOut]],
) -> MessageOut:
    return MessageOut(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=msg.role,
        content=msg.content,
        reply_to_message_id=msg.reply_to_message_id,
        is_bookmarked=msg.is_bookmarked,
        model_name=msg.model_name,
        knowledge_points=tags_by_msg.get(msg.id, []),
        related_materials=mats_by_msg.get(msg.id, []),
        created_at=msg.created_at,
    )


def list_conversations(
    db: Session, course_id: int | None = None, page: int = 1, page_size: int = 20
) -> tuple[list[ConversationOut], int]:
    stmt = select(Conversation, Course.name).join(Course, Course.id == Conversation.course_id)
    count_stmt = select(func.count(Conversation.id))
    if course_id is not None:
        stmt = stmt.where(Conversation.course_id == course_id)
        count_stmt = count_stmt.where(Conversation.course_id == course_id)

    total = db.scalar(count_stmt) or 0
    rows = db.execute(
        stmt.order_by(Conversation.last_message_at.desc(), Conversation.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        ConversationOut(
            id=conv.id,
            course_id=conv.course_id,
            course_name=course_name,
            title=conv.title,
            last_message_at=conv.last_message_at,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )
        for conv, course_name in rows
    ]
    return items, total


def create_conversation(db: Session, payload: ConversationCreate) -> ConversationOut:
    get_or_create_default_user(db)
    course = db.get(Course, payload.course_id)
    if course is None:
        raise not_found(f"课程 {payload.course_id} 不存在")
    title = payload.title.strip() or "新答疑会话"
    now = datetime.now(timezone.utc)
    conv = Conversation(
        user_id=DEFAULT_USER_ID,
        course_id=course.id,
        title=title,
        last_message_at=now,
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return ConversationOut(
        id=conv.id,
        course_id=conv.course_id,
        course_name=course.name,
        title=conv.title,
        last_message_at=conv.last_message_at,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


def get_conversation_detail(db: Session, conversation_id: int) -> ConversationDetailOut:
    row = db.execute(
        select(Conversation, Course.name)
        .join(Course, Course.id == Conversation.course_id)
        .where(Conversation.id == conversation_id)
    ).one_or_none()
    if row is None:
        raise not_found(f"会话 {conversation_id} 不存在")
    conv, course_name = row

    msgs = (
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc(), Message.id.asc())
        )
        .all()
    )
    msg_ids = [m.id for m in msgs]
    tags_by_msg, mats_by_msg = _load_tags_and_materials_for_messages(db, msg_ids)

    return ConversationDetailOut(
        id=conv.id,
        course_id=conv.course_id,
        course_name=course_name,
        title=conv.title,
        last_message_at=conv.last_message_at,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[_to_message_out(m, tags_by_msg, mats_by_msg) for m in msgs],
    )


def rename_conversation(db: Session, conversation_id: int, payload: ConversationUpdate) -> ConversationOut:
    row = db.execute(
        select(Conversation, Course.name)
        .join(Course, Course.id == Conversation.course_id)
        .where(Conversation.id == conversation_id)
    ).one_or_none()
    if row is None:
        raise not_found(f"会话 {conversation_id} 不存在")
    conv, course_name = row
    title = payload.title.strip()
    if not title:
        raise bad_request("会话标题不能为空")
    conv.title = title
    db.commit()
    db.refresh(conv)
    return ConversationOut(
        id=conv.id,
        course_id=conv.course_id,
        course_name=course_name,
        title=conv.title,
        last_message_at=conv.last_message_at,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


def delete_conversation(db: Session, conversation_id: int) -> None:
    conv = db.get(Conversation, conversation_id)
    if conv is None:
        raise not_found(f"会话 {conversation_id} 不存在")
    db.delete(conv)
    db.commit()


def update_message_knowledge_points(
    db: Session, message_id: int, payload: MessageTagsUpdateIn
) -> MessageOut:
    row = db.execute(
        select(Message, Conversation.course_id)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Message.id == message_id)
    ).one_or_none()
    if row is None:
        raise not_found(f"消息 {message_id} 不存在")
    msg, course_id = row

    unique_kp_ids = list(dict.fromkeys(payload.knowledge_point_ids))
    if unique_kp_ids:
        valid_ids = set(
            db.scalars(
                select(KnowledgePoint.id).where(
                    KnowledgePoint.course_id == course_id,
                    KnowledgePoint.id.in_(unique_kp_ids),
                )
            ).all()
        )
        if len(valid_ids) != len(unique_kp_ids):
            raise bad_request("存在不属于当前课程或不存在的知识点 ID")

    db.execute(delete(MessageKnowledgePoint).where(MessageKnowledgePoint.message_id == message_id))
    for kp_id in unique_kp_ids:
        db.add(
            MessageKnowledgePoint(
                message_id=message_id,
                knowledge_point_id=kp_id,
                tag_source="manual",
            )
        )
    db.commit()

    tags_by_msg, mats_by_msg = _load_tags_and_materials_for_messages(db, [message_id])
    return _to_message_out(msg, tags_by_msg, mats_by_msg)


def update_message_bookmark(db: Session, message_id: int, payload: MessageBookmarkUpdateIn) -> MessageOut:
    msg = db.get(Message, message_id)
    if msg is None:
        raise not_found(f"消息 {message_id} 不存在")
    msg.is_bookmarked = payload.is_bookmarked
    db.commit()
    db.refresh(msg)
    tags_by_msg, mats_by_msg = _load_tags_and_materials_for_messages(db, [message_id])
    return _to_message_out(msg, tags_by_msg, mats_by_msg)


def _stage1_persist_user_message_and_context(
    session_factory: Callable[[], Session],
    conversation_id: int,
    content: str,
) -> tuple[MessageOut, str, list[dict[str, str]]]:
    cleaned = content.strip()
    if not cleaned:
        raise bad_request("提问内容不能为空")

    with session_factory() as db:
        row = db.execute(
            select(Conversation, Course)
            .join(Course, Course.id == Conversation.course_id)
            .where(Conversation.id == conversation_id)
        ).one_or_none()
        if row is None:
            raise not_found(f"会话 {conversation_id} 不存在")
        conv, course = row
        user = get_or_create_default_user(db)

        now = datetime.now(timezone.utc)
        user_msg = Message(
            conversation_id=conv.id,
            role="user",
            content=cleaned,
            created_at=now,
        )
        db.add(user_msg)
        conv.last_message_at = now

        if conv.title == "新答疑会话":
            auto_title = cleaned.replace("\n", " ")[:24]
            if len(cleaned) > 24:
                auto_title += "…"
            conv.title = auto_title

        db.commit()
        db.refresh(user_msg)
        db.refresh(conv)

        recent_msgs = (
            db.scalars(
                select(Message)
                .where(Message.conversation_id == conv.id)
                .order_by(Message.created_at.desc(), Message.id.desc())
                .limit(10)
            )
            .all()
        )
        recent_msgs.reverse()

        system_prompt = (
            f"你是一位严谨、耐心的高校专业课学习助手，正在辅导学生学习《{course.name}》。\n"
            f"学生专业：{user.major}。\n"
            f"课程简介：{course.description or '无'}\n"
            f"学生个性化偏好：{user.persona_prompt or '清晰分点解释，结合示例说明。'}\n"
            f"请使用结构化 Markdown 输出回答。"
        )
        llm_messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        for m in recent_msgs:
            llm_messages.append({"role": m.role, "content": m.content})

        user_msg_out = _to_message_out(user_msg, {}, {})
        return user_msg_out, conv.title, llm_messages


def _stage3_persist_assistant_message(
    session_factory: Callable[[], Session],
    conversation_id: int,
    reply_to_message_id: int,
    assistant_content: str,
    model_name: str,
) -> MessageOut:
    cleaned = assistant_content.strip()
    if not cleaned:
        raise bad_request("模型返回内容为空")

    with session_factory() as db:
        conv = db.get(Conversation, conversation_id)
        if conv is None:
            raise not_found(f"会话 {conversation_id} 不存在")
        target = db.get(Message, reply_to_message_id)
        if target is None or target.conversation_id != conversation_id or target.role != "user":
            raise bad_request("回复目标消息必须是同会话内的 user 消息")

        now = datetime.now(timezone.utc)
        assistant_msg = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=cleaned,
            reply_to_message_id=reply_to_message_id,
            model_name=model_name,
            created_at=now,
        )
        db.add(assistant_msg)
        conv.last_message_at = now
        db.commit()
        db.refresh(assistant_msg)

        return _to_message_out(assistant_msg, {}, {})


async def send_message_sync(
    conversation_id: int,
    content: str,
    provider: LLMProvider,
    session_factory: Callable[[], Session] = SessionLocal,
) -> MessageSyncResponse:
    user_msg_out, conv_title, llm_messages = _stage1_persist_user_message_and_context(
        session_factory, conversation_id, content
    )

    chunks: list[str] = []
    async for chunk in provider.chat_stream(llm_messages):
        chunks.append(chunk)
    full_text = "".join(chunks)

    assistant_msg_out = _stage3_persist_assistant_message(
        session_factory=session_factory,
        conversation_id=conversation_id,
        reply_to_message_id=user_msg_out.id,
        assistant_content=full_text,
        model_name=provider.model_name,
    )
    return MessageSyncResponse(
        conversation_title=conv_title,
        user_message=user_msg_out,
        assistant_message=assistant_msg_out,
    )


def _format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def send_message_stream(
    conversation_id: int,
    content: str,
    provider: LLMProvider,
    session_factory: Callable[[], Session] = SessionLocal,
) -> AsyncIterator[str]:
    # Stage 1: short TX to persist user message and close DB session immediately
    user_msg_out, conv_title, llm_messages = _stage1_persist_user_message_and_context(
        session_factory, conversation_id, content
    )

    user_payload = user_msg_out.model_dump(mode="json")
    user_payload["conversation_title"] = conv_title
    yield _format_sse("user_message", user_payload)

    # Stage 2: pure streaming with ZERO DB session held
    chunks: list[str] = []
    try:
        async for chunk in provider.chat_stream(llm_messages):
            chunks.append(chunk)
            yield _format_sse("delta", {"text": chunk})
    except asyncio.CancelledError:
        # Client disconnected mid-stream: discard incomplete assistant text, keep user message
        return
    except AppError as exc:
        yield _format_sse("error", {"code": exc.code, "message": exc.message})
        return
    except Exception as exc:
        yield _format_sse("error", {"code": "LLM_UPSTREAM_ERROR", "message": f"模型生成失败: {exc}"})
        return

    full_text = "".join(chunks).strip()
    if not full_text:
        yield _format_sse("error", {"code": "LLM_UPSTREAM_ERROR", "message": "模型返回内容为空"})
        return

    # Stage 3: short TX to persist complete assistant message
    assistant_msg_out = _stage3_persist_assistant_message(
        session_factory=session_factory,
        conversation_id=conversation_id,
        reply_to_message_id=user_msg_out.id,
        assistant_content=full_text,
        model_name=provider.model_name,
    )
    yield _format_sse(
        "done",
        {
            "conversation_title": conv_title,
            "assistant_message": assistant_msg_out.model_dump(mode="json"),
        },
    )
