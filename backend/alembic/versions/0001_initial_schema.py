"""Initial schema (10 normalized tables + stats view + indexes)

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-22 16:15:00
"""
from collections.abc import Sequence
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


INITIAL_DDL = """
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 1. 学习者表
CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    display_name VARCHAR(64) NOT NULL DEFAULT '学习者',
    major VARCHAR(128) NOT NULL DEFAULT '计算机科学与技术',
    persona_prompt TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. 课程表
CREATE TABLE courses (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(128) NOT NULL,
    code VARCHAR(64),
    semester VARCHAR(64) NOT NULL DEFAULT '默认学期',
    instructor VARCHAR(64),
    description TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_courses_user_name_semester UNIQUE (user_id, name, semester),
    CONSTRAINT ck_courses_name_not_blank CHECK (length(btrim(name)) > 0)
);

-- 3. 知识点表（支持树形自引用，复合外键强制同课程父子关系）
CREATE TABLE knowledge_points (
    id BIGSERIAL PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    parent_id BIGINT,
    name VARCHAR(128) NOT NULL,
    chapter_code VARCHAR(32) NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    importance_level SMALLINT NOT NULL DEFAULT 3,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_kp_course_parent_name UNIQUE NULLS NOT DISTINCT (course_id, parent_id, name),
    CONSTRAINT uq_kp_id_course UNIQUE (id, course_id),
    CONSTRAINT fk_kp_parent_same_course
        FOREIGN KEY (parent_id, course_id)
        REFERENCES knowledge_points (id, course_id)
        ON DELETE SET NULL (parent_id),
    CONSTRAINT ck_kp_name_not_blank CHECK (length(btrim(name)) > 0),
    CONSTRAINT ck_kp_importance CHECK (importance_level BETWEEN 1 AND 5),
    CONSTRAINT ck_kp_no_self_parent CHECK (parent_id IS NULL OR parent_id <> id)
);

-- 4. 教学资料元数据表
CREATE TABLE learning_materials (
    id BIGSERIAL PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    title VARCHAR(256) NOT NULL,
    material_type VARCHAR(32) NOT NULL,
    location_hint VARCHAR(512) NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_material_title_not_blank CHECK (length(btrim(title)) > 0),
    CONSTRAINT ck_material_type CHECK (
        material_type IN ('ppt', 'handout', 'exercise_set', 'textbook', 'link', 'note')
    )
);

-- 5. 资料-知识点多对多关联表
CREATE TABLE material_knowledge_points (
    material_id BIGINT NOT NULL REFERENCES learning_materials(id) ON DELETE CASCADE,
    knowledge_point_id BIGINT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
    section_note VARCHAR(128) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (material_id, knowledge_point_id)
);

-- 6. 答疑会话表
CREATE TABLE conversations (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    title VARCHAR(256) NOT NULL DEFAULT '新答疑会话',
    last_message_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_conv_title_not_blank CHECK (length(btrim(title)) > 0)
);

-- 7. 对话消息表（严格 1:1 同会话回复配对约束）
CREATE TABLE messages (
    id BIGSERIAL PRIMARY KEY,
    conversation_id BIGINT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(16) NOT NULL,
    content TEXT NOT NULL,
    reply_to_message_id BIGINT,
    is_bookmarked BOOLEAN NOT NULL DEFAULT FALSE,
    model_name VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_messages_id_conv UNIQUE (id, conversation_id),
    CONSTRAINT fk_messages_reply_same_conv
        FOREIGN KEY (reply_to_message_id, conversation_id)
        REFERENCES messages (id, conversation_id)
        ON DELETE CASCADE,
    CONSTRAINT ck_msg_role CHECK (role IN ('user', 'assistant')),
    CONSTRAINT ck_msg_content_not_blank CHECK (length(btrim(content)) > 0),
    CONSTRAINT ck_msg_no_self_reply CHECK (reply_to_message_id IS NULL OR reply_to_message_id <> id),
    CONSTRAINT ck_msg_reply_role CHECK (
        (role = 'user' AND reply_to_message_id IS NULL)
        OR (role = 'assistant' AND reply_to_message_id IS NOT NULL)
    )
);

-- 8. 消息-知识点多对多关联表
CREATE TABLE message_knowledge_points (
    message_id BIGINT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    knowledge_point_id BIGINT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
    tag_source VARCHAR(16) NOT NULL DEFAULT 'agent',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (message_id, knowledge_point_id),
    CONSTRAINT ck_mkp_tag_source CHECK (tag_source IN ('agent', 'manual'))
);

-- 9. 练习题表（消除冗余 course_id，经 knowledge_point_id 关联课程）
CREATE TABLE exercises (
    id BIGSERIAL PRIMARY KEY,
    knowledge_point_id BIGINT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
    source_conversation_id BIGINT REFERENCES conversations(id) ON DELETE SET NULL,
    question_type VARCHAR(20) NOT NULL,
    difficulty SMALLINT NOT NULL DEFAULT 2,
    stem TEXT NOT NULL,
    options_json JSONB,
    standard_answer TEXT NOT NULL,
    explanation TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_ex_type CHECK (question_type IN ('single_choice', 'true_false', 'short_answer')),
    CONSTRAINT ck_ex_difficulty CHECK (difficulty BETWEEN 1 AND 3),
    CONSTRAINT ck_ex_stem_not_blank CHECK (length(btrim(stem)) > 0),
    CONSTRAINT ck_ex_answer_not_blank CHECK (length(btrim(standard_answer)) > 0),
    CONSTRAINT ck_ex_single_choice_options CHECK (
        question_type <> 'single_choice'
        OR (
            options_json IS NOT NULL
            AND jsonb_typeof(options_json) = 'array'
            AND jsonb_array_length(options_json) >= 2
        )
    )
);

-- 10. 作答记录表
CREATE TABLE attempt_records (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    exercise_id BIGINT NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
    user_answer TEXT NOT NULL,
    is_correct BOOLEAN NOT NULL,
    score NUMERIC(5,2) NOT NULL,
    ai_feedback TEXT,
    time_spent_sec INTEGER,
    attempted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_att_answer_not_blank CHECK (length(btrim(user_answer)) > 0),
    CONSTRAINT ck_att_score_range CHECK (score >= 0 AND score <= 100),
    CONSTRAINT ck_att_time_non_negative CHECK (time_spent_sec IS NULL OR time_spent_sec >= 0)
);

-- 统计视图：知识点掌握度与薄弱度实时诊断视图
CREATE OR REPLACE VIEW v_knowledge_point_stats AS
WITH qa_agg AS (
    SELECT
        mkp.knowledge_point_id,
        COUNT(DISTINCT COALESCE(m.reply_to_message_id, m.id)) AS qa_count
    FROM message_knowledge_points mkp
    INNER JOIN messages m ON m.id = mkp.message_id
    GROUP BY mkp.knowledge_point_id
),
mat_agg AS (
    SELECT
        knowledge_point_id,
        COUNT(DISTINCT material_id) AS material_count
    FROM material_knowledge_points
    GROUP BY knowledge_point_id
),
ex_agg AS (
    SELECT
        knowledge_point_id,
        COUNT(*) AS exercise_count
    FROM exercises
    GROUP BY knowledge_point_id
),
latest_attempts AS (
    SELECT DISTINCT ON (ar.exercise_id)
        ar.exercise_id,
        ar.is_correct
    FROM attempt_records ar
    ORDER BY ar.exercise_id, ar.attempted_at DESC, ar.id DESC
),
att_agg AS (
    SELECT
        e.knowledge_point_id,
        COUNT(la.exercise_id) AS attempt_count,
        COUNT(*) FILTER (WHERE la.is_correct) AS correct_count
    FROM exercises e
    INNER JOIN latest_attempts la ON la.exercise_id = e.id
    GROUP BY e.knowledge_point_id
)
SELECT
    kp.id AS knowledge_point_id,
    kp.course_id,
    kp.parent_id,
    kp.chapter_code,
    kp.name AS knowledge_point_name,
    kp.importance_level,
    COALESCE(qa.qa_count, 0)::INTEGER AS qa_count,
    COALESCE(mat.material_count, 0)::INTEGER AS material_count,
    COALESCE(ex.exercise_count, 0)::INTEGER AS exercise_count,
    COALESCE(att.attempt_count, 0)::INTEGER AS attempt_count,
    COALESCE(att.correct_count, 0)::INTEGER AS correct_count,
    CASE
        WHEN COALESCE(att.attempt_count, 0) = 0 THEN NULL
        ELSE ROUND((att.correct_count::NUMERIC / att.attempt_count) * 100, 2)
    END AS accuracy_rate,
    ROUND(
        LEAST(
            100.0,
            COALESCE(
                (1.0 - (att.correct_count::NUMERIC / NULLIF(att.attempt_count, 0))) * 70.0,
                CASE WHEN COALESCE(qa.qa_count, 0) > 0 THEN 35.0 ELSE 0.0 END
            )
            + LEAST(COALESCE(qa.qa_count, 0) * 6.0, 30.0)
        ),
        2
    ) AS weakness_score
FROM knowledge_points kp
LEFT JOIN qa_agg qa ON qa.knowledge_point_id = kp.id
LEFT JOIN mat_agg mat ON mat.knowledge_point_id = kp.id
LEFT JOIN ex_agg ex ON ex.knowledge_point_id = kp.id
LEFT JOIN att_agg att ON att.knowledge_point_id = kp.id;

-- 索引清单（按明确查询支撑克制建立）
CREATE INDEX idx_courses_user_id ON courses (user_id);
CREATE INDEX idx_kp_course_parent ON knowledge_points (course_id, parent_id, sort_order);
CREATE INDEX idx_materials_course_type ON learning_materials (course_id, material_type);
CREATE INDEX idx_mkp_kp_id ON material_knowledge_points (knowledge_point_id);
CREATE INDEX idx_conversations_course_last ON conversations (course_id, last_message_at DESC);
CREATE INDEX idx_exercises_kp_id ON exercises (knowledge_point_id);
CREATE INDEX idx_attempts_exercise_time ON attempt_records (exercise_id, attempted_at DESC);

CREATE INDEX idx_messages_conv_created ON messages (conversation_id, created_at ASC);
CREATE UNIQUE INDEX uq_messages_reply_to ON messages (reply_to_message_id) WHERE reply_to_message_id IS NOT NULL;
CREATE INDEX idx_messages_assistant_created ON messages (created_at DESC, conversation_id) WHERE role = 'assistant';
CREATE INDEX idx_messages_bookmarked_created ON messages (created_at DESC) WHERE is_bookmarked = TRUE;
CREATE INDEX idx_msg_kp_kp_id ON message_knowledge_points (knowledge_point_id);

-- 三元组 GIN 索引（加速 >=3 字符术语与短语的模糊检索）
CREATE INDEX idx_messages_content_trgm ON messages USING GIN (content gin_trgm_ops);
CREATE INDEX idx_materials_title_trgm ON learning_materials USING GIN (title gin_trgm_ops);
CREATE INDEX idx_materials_summary_trgm ON learning_materials USING GIN (summary gin_trgm_ops);

-- 预置单用户默认学习者 (id = 1)
INSERT INTO users (id, username, display_name, major, persona_prompt)
VALUES (1, 'local_learner', '学习者', '计算机科学与技术', '请结合课程概念和经典示例清晰解答，必要时给出对比表格或 SQL 示例。')
ON CONFLICT (username) DO NOTHING;

SELECT setval(pg_get_serial_sequence('users', 'id'), COALESCE((SELECT MAX(id) FROM users), 1), true);
"""


def upgrade() -> None:
    op.execute(INITIAL_DDL)


def downgrade() -> None:
    op.execute(
        """
        DROP VIEW IF EXISTS v_knowledge_point_stats;
        DROP TABLE IF EXISTS attempt_records CASCADE;
        DROP TABLE IF EXISTS exercises CASCADE;
        DROP TABLE IF EXISTS message_knowledge_points CASCADE;
        DROP TABLE IF EXISTS messages CASCADE;
        DROP TABLE IF EXISTS conversations CASCADE;
        DROP TABLE IF EXISTS material_knowledge_points CASCADE;
        DROP TABLE IF EXISTS learning_materials CASCADE;
        DROP TABLE IF EXISTS knowledge_points CASCADE;
        DROP TABLE IF EXISTS courses CASCADE;
        DROP TABLE IF EXISTS users CASCADE;
        """
    )
