from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(64), nullable=False, server_default="学习者")
    major: Mapped[str] = mapped_column(String(128), nullable=False, server_default="计算机科学与技术")
    persona_prompt: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    courses: Mapped[list[Course]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        UniqueConstraint("user_id", "name", "semester", name="uq_courses_user_name_semester"),
        CheckConstraint("length(btrim(name)) > 0", name="ck_courses_name_not_blank"),
        Index("idx_courses_user_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    semester: Mapped[str] = mapped_column(String(64), nullable=False, server_default="默认学期")
    instructor: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    user: Mapped[User] = relationship(back_populates="courses")
    knowledge_points: Mapped[list[KnowledgePoint]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    materials: Mapped[list[LearningMaterial]] = relationship(back_populates="course", cascade="all, delete-orphan")
    conversations: Mapped[list[Conversation]] = relationship(back_populates="course", cascade="all, delete-orphan")


class KnowledgePoint(Base):
    __tablename__ = "knowledge_points"
    __table_args__ = (
        UniqueConstraint(
            "course_id",
            "parent_id",
            "name",
            name="uq_kp_course_parent_name",
            postgresql_nulls_not_distinct=True,
        ),
        UniqueConstraint("id", "course_id", name="uq_kp_id_course"),
        ForeignKeyConstraint(
            ["parent_id", "course_id"],
            ["knowledge_points.id", "knowledge_points.course_id"],
            name="fk_kp_parent_same_course",
        ),
        CheckConstraint("length(btrim(name)) > 0", name="ck_kp_name_not_blank"),
        CheckConstraint("importance_level BETWEEN 1 AND 5", name="ck_kp_importance"),
        CheckConstraint("parent_id IS NULL OR parent_id <> id", name="ck_kp_no_self_parent"),
        Index("idx_kp_course_parent", "course_id", "parent_id", "sort_order"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    chapter_code: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    importance_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="3")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    course: Mapped[Course] = relationship(back_populates="knowledge_points")


class LearningMaterial(Base):
    __tablename__ = "learning_materials"
    __table_args__ = (
        CheckConstraint("length(btrim(title)) > 0", name="ck_material_title_not_blank"),
        CheckConstraint(
            "material_type IN ('ppt', 'handout', 'exercise_set', 'textbook', 'link', 'note')",
            name="ck_material_type",
        ),
        Index("idx_materials_course_type", "course_id", "material_type"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    material_type: Mapped[str] = mapped_column(String(32), nullable=False)
    location_hint: Mapped[str] = mapped_column(String(512), nullable=False, server_default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    course: Mapped[Course] = relationship(back_populates="materials")


class MaterialKnowledgePoint(Base):
    __tablename__ = "material_knowledge_points"
    __table_args__ = (Index("idx_mkp_kp_id", "knowledge_point_id"),)

    material_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("learning_materials.id", ondelete="CASCADE"), primary_key=True
    )
    knowledge_point_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("knowledge_points.id", ondelete="CASCADE"), primary_key=True
    )
    section_note: Mapped[str] = mapped_column(String(128), nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        CheckConstraint("length(btrim(title)) > 0", name="ck_conv_title_not_blank"),
        Index("idx_conversations_course_last", "course_id", text("last_message_at DESC")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    course_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False, server_default="新答疑会话")
    last_message_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    course: Mapped[Course] = relationship(back_populates="conversations")
    messages: Mapped[list[Message]] = relationship(back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("id", "conversation_id", name="uq_messages_id_conv"),
        ForeignKeyConstraint(
            ["reply_to_message_id", "conversation_id"],
            ["messages.id", "messages.conversation_id"],
            name="fk_messages_reply_same_conv",
            ondelete="CASCADE",
        ),
        CheckConstraint("role IN ('user', 'assistant')", name="ck_msg_role"),
        CheckConstraint("length(btrim(content)) > 0", name="ck_msg_content_not_blank"),
        CheckConstraint("reply_to_message_id IS NULL OR reply_to_message_id <> id", name="ck_msg_no_self_reply"),
        CheckConstraint(
            "(role = 'user' AND reply_to_message_id IS NULL) "
            "OR (role = 'assistant' AND reply_to_message_id IS NOT NULL)",
            name="ck_msg_reply_role",
        ),
        Index("idx_messages_conv_created", "conversation_id", "created_at"),
        Index(
            "uq_messages_reply_to",
            "reply_to_message_id",
            unique=True,
            postgresql_where=text("reply_to_message_id IS NOT NULL"),
        ),
        Index(
            "idx_messages_assistant_created",
            text("created_at DESC"),
            "conversation_id",
            postgresql_where=text("role = 'assistant'"),
        ),
        Index(
            "idx_messages_bookmarked_created",
            text("created_at DESC"),
            postgresql_where=text("is_bookmarked = TRUE"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    reply_to_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_bookmarked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    model_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class MessageKnowledgePoint(Base):
    __tablename__ = "message_knowledge_points"
    __table_args__ = (
        CheckConstraint("tag_source IN ('agent', 'manual')", name="ck_mkp_tag_source"),
        Index("idx_msg_kp_kp_id", "knowledge_point_id"),
    )

    message_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("messages.id", ondelete="CASCADE"), primary_key=True
    )
    knowledge_point_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("knowledge_points.id", ondelete="CASCADE"), primary_key=True
    )
    tag_source: Mapped[str] = mapped_column(String(16), nullable=False, server_default="agent")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Exercise(Base):
    __tablename__ = "exercises"
    __table_args__ = (
        CheckConstraint("question_type IN ('single_choice', 'true_false', 'short_answer')", name="ck_ex_type"),
        CheckConstraint("difficulty BETWEEN 1 AND 3", name="ck_ex_difficulty"),
        CheckConstraint("length(btrim(stem)) > 0", name="ck_ex_stem_not_blank"),
        CheckConstraint("length(btrim(standard_answer)) > 0", name="ck_ex_answer_not_blank"),
        CheckConstraint(
            "question_type <> 'single_choice' OR ("
            "options_json IS NOT NULL AND jsonb_typeof(options_json) = 'array' "
            "AND jsonb_array_length(options_json) >= 2)",
            name="ck_ex_single_choice_options",
        ),
        Index("idx_exercises_kp_id", "knowledge_point_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    knowledge_point_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("knowledge_points.id", ondelete="CASCADE"), nullable=False
    )
    source_conversation_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True
    )
    question_type: Mapped[str] = mapped_column(String(20), nullable=False)
    difficulty: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="2")
    stem: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    standard_answer: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class AttemptRecord(Base):
    __tablename__ = "attempt_records"
    __table_args__ = (
        CheckConstraint("length(btrim(user_answer)) > 0", name="ck_att_answer_not_blank"),
        CheckConstraint("score >= 0 AND score <= 100", name="ck_att_score_range"),
        CheckConstraint("time_spent_sec IS NULL OR time_spent_sec >= 0", name="ck_att_time_non_negative"),
        Index("idx_attempts_exercise_time", "exercise_id", text("attempted_at DESC")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    exercise_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("exercises.id", ondelete="CASCADE"), nullable=False
    )
    user_answer: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    ai_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    time_spent_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
