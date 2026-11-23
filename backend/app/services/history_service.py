from datetime import datetime
from sqlalchemy import and_, exists, func, or_, select, text
from sqlalchemy.orm import Session, aliased

from app.models.entities import (
    Conversation,
    Course,
    KnowledgePoint,
    Message,
    MessageKnowledgePoint,
)
from app.schemas.chat import MessageKnowledgePointTagOut
from app.schemas.history import (
    HistoryFacetsOut,
    HistoryMessageBrief,
    HistoryQAPairOut,
    KnowledgePointFacetOut,
)


def _resolve_subtree_ids(db: Session, kp_id: int) -> list[int]:
    rows = db.execute(
        text(
            """
            WITH RECURSIVE kp_subtree AS (
                SELECT id FROM knowledge_points WHERE id = :kp_id
                UNION ALL
                SELECT kp.id
                FROM knowledge_points kp
                INNER JOIN kp_subtree s ON kp.parent_id = s.id
            )
            SELECT id FROM kp_subtree
            """
        ),
        {"kp_id": kp_id},
    ).scalars().all()
    return list(rows)


def search_qa_pairs(
    db: Session,
    course_id: int | None = None,
    knowledge_point_id: int | None = None,
    include_children: bool = True,
    keyword: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    bookmarked_only: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[HistoryQAPairOut], int]:
    a_msg = aliased(Message, name="a_msg")
    q_msg = aliased(Message, name="q_msg")

    filters = [a_msg.role == "assistant"]

    if course_id is not None:
        filters.append(Conversation.course_id == course_id)

    if start_time is not None:
        filters.append(a_msg.created_at >= start_time)
    if end_time is not None:
        filters.append(a_msg.created_at <= end_time)

    if bookmarked_only:
        filters.append(or_(a_msg.is_bookmarked.is_(True), q_msg.is_bookmarked.is_(True)))

    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        filters.append(or_(a_msg.content.ilike(kw), q_msg.content.ilike(kw)))

    if knowledge_point_id is not None:
        target_kp_ids = _resolve_subtree_ids(db, knowledge_point_id) if include_children else [knowledge_point_id]
        if not target_kp_ids:
            return [], 0
        kp_exists = exists(
            select(1).where(
                and_(
                    MessageKnowledgePoint.knowledge_point_id.in_(target_kp_ids),
                    or_(
                        MessageKnowledgePoint.message_id == a_msg.id,
                        MessageKnowledgePoint.message_id == q_msg.id,
                    ),
                )
            )
        )
        filters.append(kp_exists)

    base_from = (
        select(a_msg, q_msg, Conversation, Course.name)
        .outerjoin(q_msg, q_msg.id == a_msg.reply_to_message_id)
        .join(Conversation, Conversation.id == a_msg.conversation_id)
        .join(Course, Course.id == Conversation.course_id)
        .where(*filters)
    )

    count_stmt = (
        select(func.count(a_msg.id))
        .select_from(a_msg)
        .outerjoin(q_msg, q_msg.id == a_msg.reply_to_message_id)
        .join(Conversation, Conversation.id == a_msg.conversation_id)
        .where(*filters)
    )
    total = db.scalar(count_stmt) or 0
    if total == 0:
        return [], 0

    rows = db.execute(
        base_from.order_by(a_msg.created_at.desc(), a_msg.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    msg_ids: set[int] = set()
    for a_row, q_row, _conv, _course_name in rows:
        msg_ids.add(a_row.id)
        if q_row is not None:
            msg_ids.add(q_row.id)

    tag_rows = db.execute(
        select(
            MessageKnowledgePoint.message_id,
            KnowledgePoint.id,
            KnowledgePoint.name,
            KnowledgePoint.chapter_code,
            MessageKnowledgePoint.tag_source,
        )
        .join(KnowledgePoint, KnowledgePoint.id == MessageKnowledgePoint.knowledge_point_id)
        .where(MessageKnowledgePoint.message_id.in_(msg_ids))
        .order_by(KnowledgePoint.sort_order.asc(), KnowledgePoint.id.asc())
    ).all()

    tags_by_msg: dict[int, list[MessageKnowledgePointTagOut]] = {}
    for mid, kp_id, kp_name, ch_code, source in tag_rows:
        tags_by_msg.setdefault(mid, []).append(
            MessageKnowledgePointTagOut(
                knowledge_point_id=kp_id,
                name=kp_name,
                chapter_code=ch_code,
                tag_source=source,
            )
        )

    items: list[HistoryQAPairOut] = []
    for a_row, q_row, conv, course_name in rows:
        merged_tags: dict[int, MessageKnowledgePointTagOut] = {}
        for t in tags_by_msg.get(a_row.id, []):
            merged_tags[t.knowledge_point_id] = t
        if q_row is not None:
            for t in tags_by_msg.get(q_row.id, []):
                merged_tags.setdefault(t.knowledge_point_id, t)

        items.append(
            HistoryQAPairOut(
                conversation_id=conv.id,
                conversation_title=conv.title,
                course_id=conv.course_id,
                course_name=course_name,
                question_message=(
                    HistoryMessageBrief(
                        id=q_row.id,
                        content=q_row.content,
                        is_bookmarked=q_row.is_bookmarked,
                        created_at=q_row.created_at,
                    )
                    if q_row is not None
                    else None
                ),
                answer_message=HistoryMessageBrief(
                    id=a_row.id,
                    content=a_row.content,
                    is_bookmarked=a_row.is_bookmarked,
                    created_at=a_row.created_at,
                ),
                knowledge_points=list(merged_tags.values()),
            )
        )

    return items, total


def get_history_facets(db: Session, course_id: int | None = None) -> HistoryFacetsOut:
    kp_stmt = select(KnowledgePoint).order_by(KnowledgePoint.sort_order.asc(), KnowledgePoint.id.asc())
    if course_id is not None:
        kp_stmt = kp_stmt.where(KnowledgePoint.course_id == course_id)
    kps = db.scalars(kp_stmt).all()
    if not kps:
        return HistoryFacetsOut(knowledge_point_counts=[])

    kp_ids = [kp.id for kp in kps]
    # Collect distinct QA unit keys (reply_to_message_id or message id) per knowledge point
    rows = db.execute(
        select(
            MessageKnowledgePoint.knowledge_point_id,
            func.coalesce(Message.reply_to_message_id, Message.id).label("qa_key"),
        )
        .join(Message, Message.id == MessageKnowledgePoint.message_id)
        .where(MessageKnowledgePoint.knowledge_point_id.in_(kp_ids))
        .distinct()
    ).all()

    direct_sets: dict[int, set[int]] = {kp.id: set() for kp in kps}
    for kp_id, qa_key in rows:
        direct_sets[kp_id].add(qa_key)

    children_map: dict[int, list[int]] = {kp.id: [] for kp in kps}
    for kp in kps:
        if kp.parent_id is not None and kp.parent_id in children_map:
            children_map[kp.parent_id].append(kp.id)

    memo_subtree: dict[int, set[int]] = {}

    def collect_subtree_qa(node_id: int) -> set[int]:
        if node_id in memo_subtree:
            return memo_subtree[node_id]
        acc = set(direct_sets.get(node_id, set()))
        for child_id in children_map.get(node_id, []):
            acc |= collect_subtree_qa(child_id)
        memo_subtree[node_id] = acc
        return acc

    facets = [
        KnowledgePointFacetOut(
            knowledge_point_id=kp.id,
            parent_id=kp.parent_id,
            chapter_code=kp.chapter_code,
            name=kp.name,
            direct_qa_count=len(direct_sets[kp.id]),
            subtree_qa_count=len(collect_subtree_qa(kp.id)),
        )
        for kp in kps
    ]
    return HistoryFacetsOut(knowledge_point_counts=facets)
