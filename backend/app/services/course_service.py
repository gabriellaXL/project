from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import bad_request, conflict, not_found
from app.models.entities import Conversation, Course, KnowledgePoint, LearningMaterial
from app.schemas.course import CourseCreate, CourseOut, CourseUpdate
from app.schemas.knowledge_point import (
    KnowledgePointCreate,
    KnowledgePointOut,
    KnowledgePointTreeNode,
    KnowledgePointUpdate,
)
from app.services.profile_service import DEFAULT_USER_ID, get_or_create_default_user


def _course_counts_map(db: Session, course_ids: list[int]) -> tuple[dict[int, int], dict[int, int], dict[int, int]]:
    if not course_ids:
        return {}, {}, {}
    kp_rows = db.execute(
        select(KnowledgePoint.course_id, func.count(KnowledgePoint.id))
        .where(KnowledgePoint.course_id.in_(course_ids))
        .group_by(KnowledgePoint.course_id)
    ).all()
    mat_rows = db.execute(
        select(LearningMaterial.course_id, func.count(LearningMaterial.id))
        .where(LearningMaterial.course_id.in_(course_ids))
        .group_by(LearningMaterial.course_id)
    ).all()
    conv_rows = db.execute(
        select(Conversation.course_id, func.count(Conversation.id))
        .where(Conversation.course_id.in_(course_ids))
        .group_by(Conversation.course_id)
    ).all()
    return dict(kp_rows), dict(mat_rows), dict(conv_rows)


def _to_course_out(
    course: Course,
    kp_counts: dict[int, int],
    mat_counts: dict[int, int],
    conv_counts: dict[int, int],
) -> CourseOut:
    return CourseOut(
        id=course.id,
        name=course.name,
        code=course.code,
        semester=course.semester,
        instructor=course.instructor,
        description=course.description,
        knowledge_point_count=kp_counts.get(course.id, 0),
        material_count=mat_counts.get(course.id, 0),
        conversation_count=conv_counts.get(course.id, 0),
        created_at=course.created_at,
        updated_at=course.updated_at,
    )


def list_courses(db: Session, page: int = 1, page_size: int = 20) -> tuple[list[CourseOut], int]:
    total = db.scalar(select(func.count(Course.id)).where(Course.user_id == DEFAULT_USER_ID)) or 0
    courses = (
        db.scalars(
            select(Course)
            .where(Course.user_id == DEFAULT_USER_ID)
            .order_by(Course.created_at.desc(), Course.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .all()
    )
    ids = [c.id for c in courses]
    kp_c, mat_c, conv_c = _course_counts_map(db, ids)
    return [_to_course_out(c, kp_c, mat_c, conv_c) for c in courses], total


def create_course(db: Session, payload: CourseCreate) -> CourseOut:
    get_or_create_default_user(db)
    name = payload.name.strip()
    semester = payload.semester.strip()
    if not name:
        raise bad_request("课程名称不能为空")
    course = Course(
        user_id=DEFAULT_USER_ID,
        name=name,
        code=payload.code.strip() if payload.code else None,
        semester=semester or "默认学期",
        instructor=payload.instructor.strip() if payload.instructor else None,
        description=payload.description.strip(),
    )
    db.add(course)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict(f"同一学期下已存在同名课程《{name}》") from exc
    db.refresh(course)
    return _to_course_out(course, {}, {}, {})


def get_course(db: Session, course_id: int) -> CourseOut:
    course = db.get(Course, course_id)
    if course is None:
        raise not_found(f"课程 {course_id} 不存在")
    kp_c, mat_c, conv_c = _course_counts_map(db, [course.id])
    return _to_course_out(course, kp_c, mat_c, conv_c)


def update_course(db: Session, course_id: int, payload: CourseUpdate) -> CourseOut:
    course = db.get(Course, course_id)
    if course is None:
        raise not_found(f"课程 {course_id} 不存在")
    if payload.name is not None:
        name = payload.name.strip()
        if not name:
            raise bad_request("课程名称不能为空")
        course.name = name
    if payload.code is not None:
        course.code = payload.code.strip() or None
    if payload.semester is not None:
        course.semester = payload.semester.strip() or "默认学期"
    if payload.instructor is not None:
        course.instructor = payload.instructor.strip() or None
    if payload.description is not None:
        course.description = payload.description.strip()
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict(f"同一学期下已存在同名课程《{course.name}》") from exc
    db.refresh(course)
    kp_c, mat_c, conv_c = _course_counts_map(db, [course.id])
    return _to_course_out(course, kp_c, mat_c, conv_c)


def delete_course(db: Session, course_id: int) -> None:
    course = db.get(Course, course_id)
    if course is None:
        raise not_found(f"课程 {course_id} 不存在")
    db.delete(course)
    db.commit()


def _lock_course_for_tree_update(db: Session, course_id: int) -> None:
    locked = db.execute(
        text("SELECT id FROM courses WHERE id = :course_id FOR UPDATE"),
        {"course_id": course_id},
    ).scalar_one_or_none()
    if locked is None:
        raise not_found(f"课程 {course_id} 不存在")


def _get_subtree_ids(db: Session, course_id: int, root_kp_id: int) -> list[int]:
    rows = db.execute(
        text(
            """
            WITH RECURSIVE kp_subtree AS (
                SELECT id FROM knowledge_points WHERE id = :root_id AND course_id = :course_id
                UNION ALL
                SELECT kp.id
                FROM knowledge_points kp
                INNER JOIN kp_subtree s ON kp.parent_id = s.id
            )
            SELECT id FROM kp_subtree
            """
        ),
        {"root_id": root_kp_id, "course_id": course_id},
    ).scalars().all()
    return list(rows)


def list_knowledge_points_flat(db: Session, course_id: int) -> list[KnowledgePointOut]:
    if db.get(Course, course_id) is None:
        raise not_found(f"课程 {course_id} 不存在")
    kps = (
        db.scalars(
            select(KnowledgePoint)
            .where(KnowledgePoint.course_id == course_id)
            .order_by(KnowledgePoint.sort_order.asc(), KnowledgePoint.id.asc())
        )
        .all()
    )
    return [KnowledgePointOut.model_validate(kp) for kp in kps]


def list_knowledge_points_tree(db: Session, course_id: int) -> list[KnowledgePointTreeNode]:
    flat = list_knowledge_points_flat(db, course_id)
    node_map: dict[int, KnowledgePointTreeNode] = {
        kp.id: KnowledgePointTreeNode(**kp.model_dump(), children=[]) for kp in flat
    }
    roots: list[KnowledgePointTreeNode] = []
    for kp in flat:
        node = node_map[kp.id]
        if kp.parent_id is not None and kp.parent_id in node_map:
            node_map[kp.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots


def create_knowledge_point(db: Session, course_id: int, payload: KnowledgePointCreate) -> KnowledgePointOut:
    _lock_course_for_tree_update(db, course_id)
    if payload.parent_id is not None:
        parent = db.get(KnowledgePoint, payload.parent_id)
        if parent is None or parent.course_id != course_id:
            raise bad_request("父知识点不存在或不属于当前课程")

    name = payload.name.strip()
    if not name:
        raise bad_request("知识点名称不能为空")

    kp = KnowledgePoint(
        course_id=course_id,
        parent_id=payload.parent_id,
        name=name,
        chapter_code=payload.chapter_code.strip(),
        description=payload.description.strip(),
        importance_level=payload.importance_level,
        sort_order=payload.sort_order,
    )
    db.add(kp)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict(f"同一父节点下已存在同名知识点「{name}」") from exc
    db.refresh(kp)
    return KnowledgePointOut.model_validate(kp)


def update_knowledge_point(db: Session, kp_id: int, payload: KnowledgePointUpdate) -> KnowledgePointOut:
    kp = db.get(KnowledgePoint, kp_id)
    if kp is None:
        raise not_found(f"知识点 {kp_id} 不存在")

    _lock_course_for_tree_update(db, kp.course_id)

    fields_set = payload.model_fields_set
    should_update_parent = payload.update_parent or ("parent_id" in fields_set)
    if should_update_parent:
        new_parent_id = payload.parent_id
        if new_parent_id is not None:
            if new_parent_id == kp.id:
                raise bad_request("不能将知识点自身设为父节点")
            parent = db.get(KnowledgePoint, new_parent_id)
            if parent is None or parent.course_id != kp.course_id:
                raise bad_request("目标父知识点不存在或不属于当前课程")
            subtree_ids = set(_get_subtree_ids(db, kp.course_id, kp.id))
            if new_parent_id in subtree_ids:
                raise bad_request("不能将当前知识点的子孙节点设为父节点（会形成环路）")
        kp.parent_id = new_parent_id

    if payload.name is not None:
        name = payload.name.strip()
        if not name:
            raise bad_request("知识点名称不能为空")
        kp.name = name
    if payload.chapter_code is not None:
        kp.chapter_code = payload.chapter_code.strip()
    if payload.description is not None:
        kp.description = payload.description.strip()
    if payload.importance_level is not None:
        kp.importance_level = payload.importance_level
    if payload.sort_order is not None:
        kp.sort_order = payload.sort_order

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict(f"同一父节点下已存在同名知识点「{kp.name}」") from exc
    db.refresh(kp)
    return KnowledgePointOut.model_validate(kp)


def delete_knowledge_point(db: Session, kp_id: int, cascade_children: bool = False) -> None:
    kp = db.get(KnowledgePoint, kp_id)
    if kp is None:
        raise not_found(f"知识点 {kp_id} 不存在")

    _lock_course_for_tree_update(db, kp.course_id)

    if cascade_children:
        subtree_ids = _get_subtree_ids(db, kp.course_id, kp.id)
        if subtree_ids:
            db.execute(
                text("DELETE FROM knowledge_points WHERE id = ANY(:ids)"),
                {"ids": subtree_ids},
            )
    else:
        # Promote direct children to the deleted node's original parent_id
        db.execute(
            text(
                """
                UPDATE knowledge_points
                SET parent_id = :new_parent_id, updated_at = NOW()
                WHERE parent_id = :kp_id AND course_id = :course_id
                """
            ),
            {"new_parent_id": kp.parent_id, "kp_id": kp.id, "course_id": kp.course_id},
        )
        db.delete(kp)

    db.commit()
