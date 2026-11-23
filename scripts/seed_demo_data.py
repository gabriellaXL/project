"""Idempotent demo seed script for 《数据库系统概论》."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models.entities import (  # noqa: E402
    Conversation,
    Course,
    KnowledgePoint,
    Message,
    MessageKnowledgePoint,
)
from app.services.profile_service import DEFAULT_USER_ID, get_or_create_default_user  # noqa: E402


def main() -> None:
    with SessionLocal() as db:
        get_or_create_default_user(db)

        course = db.scalar(
            select(Course).where(
                Course.user_id == DEFAULT_USER_ID,
                Course.name == "数据库系统概论",
                Course.semester == "2026秋",
            )
        )
        if course is None:
            course = Course(
                user_id=DEFAULT_USER_ID,
                name="数据库系统概论",
                code="CS302",
                semester="2026秋",
                instructor="王教授",
                description="关系模型、SQL 查询、关系数据理论（范式与模式分解）、数据库设计与事务并发控制。",
            )
            db.add(course)
            db.commit()
            db.refresh(course)

        def ensure_kp(name: str, chapter_code: str, parent_id: int | None, importance: int, sort_order: int, desc: str) -> KnowledgePoint:
            kp = db.scalar(
                select(KnowledgePoint).where(
                    KnowledgePoint.course_id == course.id,
                    KnowledgePoint.name == name,
                )
            )
            if kp is None:
                kp = KnowledgePoint(
                    course_id=course.id,
                    parent_id=parent_id,
                    name=name,
                    chapter_code=chapter_code,
                    importance_level=importance,
                    sort_order=sort_order,
                    description=desc,
                )
                db.add(kp)
                db.commit()
                db.refresh(kp)
            return kp

        ch6 = ensure_kp("第6章 关系数据理论", "Ch6", None, 5, 1, "函数依赖公理、范式判定与模式分解。")
        kp_fd = ensure_kp("函数依赖与闭包", "Ch6.1", ch6.id, 4, 1, "Armstrong 公理系统与属性集闭包计算。")
        kp_3nf = ensure_kp("第三范式 (3NF)", "Ch6.2", ch6.id, 5, 2, "消除非主属性对码的部分与传递依赖。")
        kp_bcnf = ensure_kp("BCNF 范式", "Ch6.3", ch6.id, 5, 3, "每一个非平凡函数依赖的决定因素都包含候选码。")

        ch10 = ensure_kp("第10章 并发控制与事务", "Ch10", None, 5, 2, "ACID 特性、封锁协议与可串行化调度。")
        kp_2pl = ensure_kp("两段锁协议 (2PL)", "Ch10.2", ch10.id, 5, 1, "扩展阶段与收缩阶段，保证冲突可串行化。")

        existing_conv = db.scalar(
            select(Conversation).where(
                Conversation.course_id == course.id,
                Conversation.title == "3NF 与 BCNF 冗余对比",
            )
        )
        if existing_conv is None:
            now = datetime.now(timezone.utc)
            conv = Conversation(
                user_id=DEFAULT_USER_ID,
                course_id=course.id,
                title="3NF 与 BCNF 冗余对比",
                last_message_at=now - timedelta(hours=2),
            )
            db.add(conv)
            db.commit()
            db.refresh(conv)

            q1 = Message(
                conversation_id=conv.id,
                role="user",
                content="为什么满足 3NF 的关系模式仍可能存在冗余和更新异常？请举 BCNF 的经典例子说明。",
                created_at=now - timedelta(hours=2, minutes=1),
            )
            db.add(q1)
            db.commit()
            db.refresh(q1)

            a1 = Message(
                conversation_id=conv.id,
                role="assistant",
                reply_to_message_id=q1.id,
                is_bookmarked=True,
                model_name="seed-demo",
                content=(
                    "### 核心原因\n\n"
                    "3NF 仅消除了**非主属性**对码的部分与传递依赖，但未限制**主属性**对非超码决定因素的函数依赖。\n\n"
                    "### 经典反例：`STJ(S, T, J)`\n"
                    "- 候选码为 `(S, J)` 和 `(S, T)`，所有属性均为主属性，因此满足 **3NF**；\n"
                    "- 但存在 `T -> J`，决定因素 `T` 不是超码，因此**不满足 BCNF**，会导致导师未带学生时无法记录其授课信息（插入异常）。"
                ),
                created_at=now - timedelta(hours=2),
            )
            db.add(a1)
            db.commit()
            db.refresh(a1)

            for kp in (kp_3nf, kp_bcnf):
                db.add(MessageKnowledgePoint(message_id=a1.id, knowledge_point_id=kp.id, tag_source="manual"))
            db.commit()

        existing_conv2 = db.scalar(
            select(Conversation).where(
                Conversation.course_id == course.id,
                Conversation.title == "两段锁协议与死锁关系",
            )
        )
        if existing_conv2 is None:
            now = datetime.now(timezone.utc)
            conv2 = Conversation(
                user_id=DEFAULT_USER_ID,
                course_id=course.id,
                title="两段锁协议与死锁关系",
                last_message_at=now - timedelta(days=1),
            )
            db.add(conv2)
            db.commit()
            db.refresh(conv2)

            q2 = Message(
                conversation_id=conv2.id,
                role="user",
                content="遵守两段锁协议 (2PL) 的调度一定不会发生死锁吗？",
                created_at=now - timedelta(days=1, minutes=1),
            )
            db.add(q2)
            db.commit()
            db.refresh(q2)

            a2 = Message(
                conversation_id=conv2.id,
                role="assistant",
                reply_to_message_id=q2.id,
                is_bookmarked=False,
                model_name="seed-demo",
                content="不一定。**两段锁协议（2PL）是冲突可串行化的充分条件，但不能预防死锁**。两个事务分别持有对方的排他锁并互相等待时仍会产生死锁。",
                created_at=now - timedelta(days=1),
            )
            db.add(a2)
            db.commit()
            db.refresh(a2)
            db.add(MessageKnowledgePoint(message_id=a2.id, knowledge_point_id=kp_2pl.id, tag_source="manual"))
            db.commit()

        print(f"Seeded demo data successfully (course_id={course.id}, kp_fd={kp_fd.id}).")


if __name__ == "__main__":
    main()
