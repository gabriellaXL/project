import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


def test_cross_course_kp_parent_rejected_by_composite_fk(db_session):
    c1 = db_session.execute(
        text("INSERT INTO courses (user_id, name, semester) VALUES (1, '数据库', '2026秋') RETURNING id")
    ).scalar_one()
    c2 = db_session.execute(
        text("INSERT INTO courses (user_id, name, semester) VALUES (1, '操作系统', '2026秋') RETURNING id")
    ).scalar_one()
    kp1 = db_session.execute(
        text("INSERT INTO knowledge_points (course_id, name) VALUES (:c1, '范式') RETURNING id"),
        {"c1": c1},
    ).scalar_one()
    db_session.commit()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text("INSERT INTO knowledge_points (course_id, parent_id, name) VALUES (:c2, :p, '进程')"),
            {"c2": c2, "p": kp1},
        )
        db_session.commit()
    db_session.rollback()


def test_kp_unique_nulls_not_distinct_semantics(db_session):
    c1 = db_session.execute(
        text("INSERT INTO courses (user_id, name, semester) VALUES (1, '数据库', '2026秋') RETURNING id")
    ).scalar_one()
    ch1 = db_session.execute(
        text("INSERT INTO knowledge_points (course_id, parent_id, name) VALUES (:c1, NULL, '第1章') RETURNING id"),
        {"c1": c1},
    ).scalar_one()
    ch2 = db_session.execute(
        text("INSERT INTO knowledge_points (course_id, parent_id, name) VALUES (:c1, NULL, '第2章') RETURNING id"),
        {"c1": c1},
    ).scalar_one()
    db_session.commit()

    # 1. Top-level duplicate (both parent_id IS NULL) MUST be rejected by UNIQUE NULLS NOT DISTINCT
    with pytest.raises(IntegrityError):
        db_session.execute(
            text("INSERT INTO knowledge_points (course_id, parent_id, name) VALUES (:c1, NULL, '第1章')"),
            {"c1": c1},
        )
        db_session.commit()
    db_session.rollback()

    # 2. Same name under DIFFERENT parents MUST be allowed
    db_session.execute(
        text("INSERT INTO knowledge_points (course_id, parent_id, name) VALUES (:c1, :p1, '概述')"),
        {"c1": c1, "p1": ch1},
    )
    db_session.execute(
        text("INSERT INTO knowledge_points (course_id, parent_id, name) VALUES (:c1, :p2, '概述')"),
        {"c1": c1, "p2": ch2},
    )
    db_session.commit()

    # 3. Duplicate name under SAME parent MUST be rejected
    with pytest.raises(IntegrityError):
        db_session.execute(
            text("INSERT INTO knowledge_points (course_id, parent_id, name) VALUES (:c1, :p1, '概述')"),
            {"c1": c1, "p1": ch1},
        )
        db_session.commit()
    db_session.rollback()


def test_message_reply_constraints_1_to_1_role_and_cascade(db_session):
    c1 = db_session.execute(
        text("INSERT INTO courses (user_id, name, semester) VALUES (1, '数据库', '2026秋') RETURNING id")
    ).scalar_one()
    conv1 = db_session.execute(
        text("INSERT INTO conversations (user_id, course_id, title) VALUES (1, :c1, '会话1') RETURNING id"),
        {"c1": c1},
    ).scalar_one()
    conv2 = db_session.execute(
        text("INSERT INTO conversations (user_id, course_id, title) VALUES (1, :c1, '会话2') RETURNING id"),
        {"c1": c1},
    ).scalar_one()
    u_msg = db_session.execute(
        text("INSERT INTO messages (conversation_id, role, content) VALUES (:conv, 'user', '什么是BCNF?') RETURNING id"),
        {"conv": conv1},
    ).scalar_one()
    db_session.commit()

    # 1. user message cannot have reply_to_message_id
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO messages (conversation_id, role, content, reply_to_message_id) "
                "VALUES (:conv, 'user', '非法回复', :r)"
            ),
            {"conv": conv1, "r": u_msg},
        )
        db_session.commit()
    db_session.rollback()

    # 2. assistant message without reply_to_message_id MUST be rejected by ck_msg_reply_role
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO messages (conversation_id, role, content, reply_to_message_id) "
                "VALUES (:conv, 'assistant', '无提问的孤立回答', NULL)"
            ),
            {"conv": conv1},
        )
        db_session.commit()
    db_session.rollback()

    # 3. cross-conversation reply rejected by composite FK
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO messages (conversation_id, role, content, reply_to_message_id) "
                "VALUES (:conv, 'assistant', '跨会话回复', :r)"
            ),
            {"conv": conv2, "r": u_msg},
        )
        db_session.commit()
    db_session.rollback()

    # 4. first assistant reply succeeds, second duplicate reply violates partial unique index (1:1)
    a_msg = db_session.execute(
        text(
            "INSERT INTO messages (conversation_id, role, content, reply_to_message_id) "
            "VALUES (:conv, 'assistant', '首次回答', :r) RETURNING id"
        ),
        {"conv": conv1, "r": u_msg},
    ).scalar_one()
    db_session.commit()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO messages (conversation_id, role, content, reply_to_message_id) "
                "VALUES (:conv, 'assistant', '重复回答', :r)"
            ),
            {"conv": conv1, "r": u_msg},
        )
        db_session.commit()
    db_session.rollback()

    # 5. deleting user message cascades to delete its paired assistant reply
    db_session.execute(text("DELETE FROM messages WHERE id = :uid"), {"uid": u_msg})
    db_session.commit()
    remaining = db_session.execute(
        text("SELECT COUNT(*) FROM messages WHERE id = :aid"), {"aid": a_msg}
    ).scalar_one()
    assert remaining == 0


def test_exercise_single_choice_options_check(db_session):
    c1 = db_session.execute(
        text("INSERT INTO courses (user_id, name, semester) VALUES (1, '数据库', '2026秋') RETURNING id")
    ).scalar_one()
    kp1 = db_session.execute(
        text("INSERT INTO knowledge_points (course_id, name) VALUES (:c1, 'BCNF') RETURNING id"),
        {"c1": c1},
    ).scalar_one()
    db_session.commit()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO exercises (knowledge_point_id, question_type, stem, options_json, standard_answer) "
                "VALUES (:kp, 'single_choice', '题干', NULL, 'A')"
            ),
            {"kp": kp1},
        )
        db_session.commit()
    db_session.rollback()
